"""Read public upstream files and check patch context. Never execute downloaded code."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

LOCK = Path(__file__).with_name("sources.lock.json")
WEBKIT = "WebKit/WebKit"
PLAYGROUND = "Lessica/WebKitPlayground"


def fetch(repo, rev, path):
    url = f"https://raw.githubusercontent.com/{repo}/{rev}/{path}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=35) as response:
                return response.read()
        except urllib.error.URLError as exc:
            if attempt == 2 or getattr(exc, "code", None) == 404:
                raise
            time.sleep(2 ** attempt)


def require(ok, what):
    if not ok:
        raise ValueError(what)


def refs(engines):
    tags = ["refs/tags/" + obj["tag"] for obj in engines.values()]
    output = subprocess.check_output(
        ["git", "ls-remote", "--tags", "https://github.com/WebKit/WebKit.git",
         *(t + "*" for t in tags)], text=True, timeout=120)
    actual = {name: sha for sha, name in (line.split() for line in output.splitlines())}
    for obj in engines.values():
        tag = "refs/tags/" + obj["tag"]
        require(actual.get(tag) == obj["tag_object"], "Tag object changed: " + tag)
        require(actual.get(tag + "^{}") == obj["commit"], "Commit changed: " + tag)
        raw = fetch(WEBKIT, obj["commit"], "Configurations/Version.xcconfig").decode()
        keys = ("MAJOR", "MINOR", "TINY", "MICRO", "NANO")
        version = ".".join(re.search(rf"(?m)^{key}_VERSION\s*=\s*(\d+)", raw)[1] for key in keys)
        require(version == obj["version"], "Unexpected version: " + version)


def check_playground(pg):
    files = {}
    for name, expected in pg["sha256"].items():
        data = fetch(PLAYGROUND, pg["commit"], name)
        require(hashlib.sha256(data).hexdigest() == expected, "Digest mismatch: " + name)
        files[name] = data
    patch, = (v for k, v in files.items() if k.endswith(".patch"))
    shims = [k for k in files if k.startswith("scripts/abi-shims/")]
    require(len(shims) == 2 and all(k.encode() in patch for k in shims), "Check shim references")
    return patch


def dry_run(patch, commit):
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", patch.decode())
    require(len(set(paths)) == 17, "Check paths in the pinned Playground patch")
    for name in paths:
        require(re.fullmatch(r"Source/[\w./-]+", name) and ".." not in name.split("/"), name)
    # Check only the files touched by the patch, in an isolated temporary tree.
    with tempfile.TemporaryDirectory(prefix="wk-check-", dir=Path.cwd()) as folder:
        root = Path(folder)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for path, data in zip(paths, pool.map(lambda p: fetch(WEBKIT, commit, p), paths)):
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(root.parent), LC_ALL="C")
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            env.pop(key, None)
        check = subprocess.run(["git", "apply", "--check", "--verbose", "-"],
                               cwd=root, input=patch, stderr=subprocess.PIPE, env=env, timeout=60)
        log = check.stderr.decode(errors="replace")
        require(check.returncode == 0, log)
        require(all(("Checking patch " + p + "...") in log for p in paths), "Incomplete check: " + log)
        return len(paths)


def main():
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    refs(lock["webkit"])
    patch = check_playground(lock["playground"])
    count = dry_run(patch, lock["webkit"]["baseline"]["commit"])
    print(json.dumps({"sources": lock, "patch_context_16_files": count,
                      "build": "NOT_RUN", "device": "NOT_RUN"}, indent=2))


if __name__ == "__main__":
    main()
