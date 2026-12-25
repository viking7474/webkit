"""Inspect the actual sparse checkouts used by Xcode, without invoking a compiler."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree as ET

import hosted_build as ci
from verify_sources import check_playground, require


def validate_projects(src, raw, jsc_only):
    scheme, targets = ci.make_scheme(raw, jsc_only)
    entries = ET.fromstring(scheme).findall("./BuildAction/BuildActionEntries/BuildActionEntry/BuildableReference")
    for entry in entries:
        project = entry.attrib["ReferencedContainer"].removeprefix("container:")
        pbx = src / project / "project.pbxproj"
        identifier = entry.attrib["BlueprintIdentifier"]
        require(pbx.is_file(), f"Missing {project}")
        pattern = rb"(?m)^\s*" + identifier.encode() + rb"(?: /\*[^\n]*?\*/)? = \{"
        require(re.search(pattern, pbx.read_bytes()), f"Missing target {identifier} in {project}")
    return targets


def index(src):
    # Tree objects are local with blob:none. No additional history or file contents needed.
    result = {}
    listing = subprocess.check_output(["git", "ls-tree", "-r", "-z", "HEAD", "--", "Source"], cwd=src)
    for entry in listing.rstrip(b"\0").split(b"\0"):
        metadata, path = entry.split(b"\t", 1)
        result[path.decode("utf-8", errors="replace")] = metadata
    return result


def difference(old, new):
    changes = {}
    for path in sorted(old.keys() | new.keys()):
        if old.get(path) == new.get(path):
            continue
        module = "/".join(path.split("/")[:2])
        status = "added" if path not in old else "removed" if path not in new else "changed"
        changes.setdefault(module, Counter())[status] += 1
    return changes


def inspect(parent, name, pin, patch):
    with tempfile.TemporaryDirectory(dir=parent) as d:
        src = Path(d) / "WebKit"
        start = time.monotonic()
        ci.checkout(src, pin)
        elapsed = round(time.monotonic() - start, 2)
        xml = (src / ci.ORIGINAL).read_bytes()
        size = int(ci.output("du", "-sk", str(src)).split()[0]) / 1024
        check = subprocess.run(["git", "apply", "--check", "-"], cwd=src,
                               input=patch, stderr=subprocess.PIPE)
        diagnostic = check.stderr.decode(errors="replace")
        conflicts = re.findall(r"(?m)^error: (.+?): patch does not apply$", diagnostic)
        require(check.returncode == 0 or (name == "target" and conflicts), diagnostic)
        projects = {label: validate_projects(src, xml, only) for label, only in
                    [("jsc", True), ("engine", False)]}
        info = {"commit": pin["commit"], "elapsed_checkout_s": elapsed,
                "sparse_with_git_mib": round(size, 1), "projects": projects,
                "patch_check": "applies" if not check.returncode else "conflicts",
                "patch_conflicts": conflicts, "scheme_sha256": hashlib.sha256(xml).hexdigest()}
        print(name, json.dumps(info), flush=True)
        return info, index(src)


def main(destination):
    report = {"platform": "linux", "xcode": "NOT_RUN", "device": "NOT_RUN"}
    patch = check_playground(json.loads(ci.LOCK.read_text())["playground"])
    report["baseline"], old = inspect(destination.parent, "baseline", ci.PINS["baseline"], patch)
    report["target"], new = inspect(destination.parent, "target", ci.PINS["target"], patch)
    report["source_delta"] = difference(old, new)
    print(json.dumps(report["source_delta"], indent=2))
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
