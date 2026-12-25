"""Compile the pinned Apple WebKit releases on disposable GitHub macOS runners."""
from collections import deque
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from urllib.parse import quote
from xml.etree import ElementTree as ET

from verify_sources import LOCK, WEBKIT, fetch, require

PINS = json.loads(LOCK.read_text(encoding="utf-8"))["webkit"]
PRESETS = {
    "hosted-smoke": (None, "16.5"),
    "jsc17": ("target", "16.5"),
    "upstream16": ("baseline", "16.5"),
    "upstream17": ("target", "17.0"),
    "probe17": ("target", "16.5"),
}
# Xcode release, iPhoneOS SDK, parallel compile jobs.
RUNNERS = {
    "macos-15-intel": ("16.4", "18.5", 4),
    "macos-15": ("16.4", "18.5", 2),
    "macos-15-large": ("16.4", "18.5", 8),
    "macos-26": ("26.6", "26.5", 2),
    "macos-26-intel": ("26.6", "26.5", 4),
}
SCHEMES = "WebKit.xcworkspace/xcshareddata/xcschemes"
ORIGINAL = SCHEMES + "/Everything up to WebKit + Tools.xcscheme"
SCHEME = "HostedWebKit"
JSC = ["bmalloc", "WTF", "JavaScriptCore"]
ENGINE = JSC + ["WebGPU", "ANGLE", "WebCore", "WebKit"]
SPARSE = ["Configurations", "Source", "Tools", "WebKit.xcworkspace",
          "WebKitLibraries", "metadata", "resources"]
MIB = 1024 * 1024


def make_scheme(data, jsc_only):
    tree = ET.fromstring(data)
    entries = tree.find("BuildAction/BuildActionEntries")
    require(entries is not None, "Upstream scheme missing build entries")
    wanted = JSC if jsc_only else ENGINE
    selected = {}
    for entry in list(entries):
        ref = entry.find("BuildableReference")
        project = Path(ref.attrib["ReferencedContainer"]).stem
        if project not in wanted:
            entries.remove(entry)
            continue
        require(entry.get("buildForRunning") == "YES", "Non-buildable target " + project)
        selected[project] = ref.attrib["BlueprintName"]
    require(list(selected) == wanted and len(entries) == len(wanted), "Unexpected project list")
    require(jsc_only or selected["WebKit"] == "Framework, XPC Services, and daemons",
            "Missing WebKit aggregate target")
    return ET.tostring(tree, encoding="utf-8", xml_declaration=True), selected


def check_schemes():
    report = {}
    for name, item in PINS.items():
        raw = fetch(WEBKIT, item["commit"], quote(ORIGINAL))
        report[name] = {"commit": item["commit"], "sha256": hashlib.sha256(raw).hexdigest(),
                        "jsc": make_scheme(raw, True)[1], "engine": make_scheme(raw, False)[1]}
    print(json.dumps(report, indent=2))


def output(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True, timeout=120).strip()


def checkout(src, pin):
    src.mkdir()
    def git(*args):
        subprocess.run(["git", *args], cwd=src, check=True, timeout=900)

    git("init", "-q")
    git("remote", "add", "origin", "https://github.com/WebKit/WebKit.git")
    git("config", "remote.origin.promisor", "true")
    git("config", "remote.origin.partialclonefilter", "blob:none")
    git("sparse-checkout", "set", "--cone", *SPARSE)
    git("fetch", "--depth=1", "--filter=blob:none", "--no-tags",
        "origin", "refs/tags/" + pin["tag"])
    for ref, expected in [("FETCH_HEAD", pin["tag_object"]), ("FETCH_HEAD^{commit}", pin["commit"])]:
        require(output("git", "rev-parse", ref, cwd=src) == expected, "Source drift: " + ref)
    git("checkout", "-q", "--detach", pin["commit"])
    require(output("git", "rev-parse", "HEAD", cwd=src) == pin["commit"], "Wrong checkout")


def xcode_command(root, minimum, jobs):
    products = root / "products"
    return [
        "xcodebuild", "-workspace", "WebKit.xcworkspace", "-scheme", SCHEME,
        "-configuration", "Release", "-sdk", "iphoneos", "-destination", "generic/platform=iOS",
        "-derivedDataPath", str(root / "derived"), "-jobs", str(jobs),
        "-UseSanitizedBuildSystemEnvironment=YES", "-showBuildTimingSummary", "-quiet",
        "SYMROOT=" + str(products), "OBJROOT=" + str(root / "intermediates"),
        # The unified source generators may run before WTF has installed its private headers.
        "BUILD_SCRIPTS_DIR=" + str(root / "WebKit/Source/WTF/Scripts"),
        "ARCHS=arm64", "ONLY_ACTIVE_ARCH=NO", "IPHONEOS_DEPLOYMENT_TARGET=" + minimum,
        "CODE_SIGNING_ALLOWED=NO", "CODE_SIGNING_REQUIRED=NO", "CODE_SIGN_IDENTITY=",
        "COMPILER_INDEX_STORE_ENABLE=NO", "GCC_GENERATE_DEBUGGING_SYMBOLS=NO",
        "DEBUG_INFORMATION_FORMAT=", "CLANG_ENABLE_MODULE_DEBUGGING=NO",
        "WK_LTO_MODE=none", "LLVM_LTO=NO", "GCC_TREAT_WARNINGS_AS_ERRORS=NO", "build",
    ]


def compile_webkit(cmd, root, report, start):
    """Keep the end of the log, the first errors and time for artifact upload."""
    (report / "args.json").write_text(json.dumps(cmd, indent=2))
    tail = deque(maxlen=350)
    errors = []
    def consume(stream):
        for raw in stream:
            line = raw.rstrip()[:2000]
            tail.append(line)
            if len(errors) < 60 and re.search(r"error:|undefined symbols|failed to|fatal:|no such file|LoadError|command .+ failed|error [0-9]+$|Traceback", line, re.I):
                errors.append(line)
                if len(errors) < 6:
                    print("xcodebuild |", line, flush=True)

    with subprocess.Popen(cmd, cwd=root / "WebKit", stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, start_new_session=True,
                          text=True, errors="replace") as proc:
        reader = threading.Thread(target=consume, args=(proc.stdout,), daemon=True)
        reader.start()
        reason = None
        with (report / "resources.csv").open("w") as f:
            print("elapsed_s,free_mib", file=f)
            while proc.poll() is None:
                elapsed = int(time.monotonic() - start)
                free = shutil.disk_usage(root).free // MIB
                print(f"{elapsed},{free}", file=f, flush=True)
                if elapsed >= 315 * 60 or free < 1536:
                    reason = "TIME_BUDGET" if elapsed >= 315 * 60 else "DISK_BUDGET"
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()
                    break
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    if elapsed % 300 < 30:
                        print(f"Compiling | {elapsed}s | {free} MiB free", flush=True)
        reader.join(timeout=10)
        (report / "first-errors.txt").write_text("\n".join(errors))
        (report / "build-tail.txt").write_text("\n".join(tail))
        require(reason is None, reason)
        if proc.returncode:
            print("\n".join(list(tail)[-24:]))
            raise RuntimeError(f"Xcode exit {proc.returncode}, see first-errors.txt and build-tail.txt")


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(MIB), b""):
            sha.update(block)
    return sha.hexdigest()


def version(text):
    return tuple(map(int, (text.split(".") + ["0", "0"])[:3]))


def inspect_image(path, minimum, products):
    require(path.is_file() and path.resolve().is_relative_to(products.resolve()),
            f"Missing or external product: {path}")
    arch = output("xcrun", "lipo", "-archs", str(path))
    require(arch == "arm64", f"Expected only arm64, got {arch}")
    build = output("xcrun", "vtool", "-show-build", str(path))
    require(re.search(r"(?m)^\s*platform\s+IOS\s*$", build), "Expected iOS device: " + build)
    found = re.search(r"(?m)^\s*minos\s+([\d.]+)", build)
    require(found and version(found[1]) <= version(minimum), "Unexpected minimum OS: " + build)
    uuid = output("xcrun", "dwarfdump", "--uuid", str(path))
    require("UUID:" in uuid, "Missing image UUID")
    return {"path": str(path.relative_to(products)), "arch": arch, "minos": found[1],
            "build": build, "sha256": digest(path), "uuid": uuid.split()[1],
            "links": output("xcrun", "otool", "-L", str(path)).splitlines()[1:]}


def collect(root, report, minimum, jsc_only, save):
    products = root / "products/Release-iphoneos"
    names = ["JavaScriptCore"] if jsc_only else ["JavaScriptCore", "WebCore", "WebKit"]
    require(products.is_dir(), "Missing Release-iphoneos. Inspect SYMROOT and Xcode product paths.")
    entries = [products / (name + ".framework") for name in names]
    if not jsc_only:
        entries += [path for path in sorted(products.iterdir()) if path.suffix in
                    (".framework", ".xpc", ".dylib") and path not in entries and not path.is_symlink()]
    images, services = [], []
    for bundle in entries:
        if bundle.suffix == ".framework":
            images.append(inspect_image(bundle / bundle.stem, minimum, products))
        elif bundle.suffix == ".dylib":
            images.append(inspect_image(bundle, minimum, products))
        helpers = [bundle] if bundle.suffix == ".xpc" else list(bundle.rglob("*.xpc"))
        for helper in helpers:
            with (helper / "Info.plist").open("rb") as plist:
                exe = plistlib.load(plist)["CFBundleExecutable"]
            services.append(helper.name)
            images.append(inspect_image(helper / exe, minimum, products))
    (report / "images.json").write_text(json.dumps(images, indent=2))
    if not jsc_only:
        missing = sorted({"com.apple.WebKit.WebContent.xpc",
                          "com.apple.WebKit.Networking.xpc"} - set(services))
        (report / "helpers.json").write_text(json.dumps({"found": services, "missing": missing}, indent=2))
        require(not missing, "Missing required XPC products: " + str(missing))
    if save:
        out = root / "package"
        out.mkdir()
        archive = out / "ios-arm64-unsigned.tar.gz"
        subprocess.run(["tar", "-czf", str(archive), *[path.name for path in entries]],
                       cwd=products, check=True, timeout=900)
        checksum = digest(archive)
        (out / "SHA256SUMS").write_text(f"{checksum}  {archive.name}\n")
        return checksum
    return None


def smoke(root, report, minimum):
    source = root / "smoke.m"
    source.write_text("""#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>
int main(void) {
    @autoreleasepool {
        WKWebViewConfiguration *config = [WKWebViewConfiguration new];
        config.websiteDataStore = [WKWebsiteDataStore nonPersistentDataStore];
        return [[WKWebView alloc] initWithFrame:CGRectZero configuration:config] ? 0 : 1;
    }
}
""")
    sdkroot = output("xcrun", "--sdk", "iphoneos", "--show-sdk-path")
    binary = root / "smoke"
    subprocess.run(["xcrun", "--sdk", "iphoneos", "clang", "-isysroot", sdkroot,
                    "-target", "arm64-apple-ios" + minimum, "-fobjc-arc", str(source),
                    "-framework", "CoreGraphics", "-framework", "Foundation", "-framework", "UIKit",
                    "-framework", "WebKit", "-o", str(binary)], check=True, timeout=240)
    (report / "smoke.json").write_text(json.dumps(inspect_image(binary, minimum, root), indent=2))


def main(mode):
    if mode == "check":
        check_schemes()
        return
    name, minimum = PRESETS[mode]
    start = time.monotonic()
    env = os.environ
    require(env.get("RUNNER_ENVIRONMENT") == "github-hosted" and sys.platform == "darwin",
            "This build expects a GitHub-hosted macOS job")
    root = Path(env["RUNNER_TEMP"]) / "wk-ci"
    root.mkdir()
    report = root / "report"
    report.mkdir()
    image = env["IMAGE"]
    xcode, sdk, jobs = RUNNERS[image]
    env["DEVELOPER_DIR"] = f"/Applications/Xcode_{xcode}.app/Contents/Developer"
    meta = {"preset": mode, "runner": image, "image_version": env.get("ImageVersion"),
            "recipe": env.get("GITHUB_SHA"), "run": env.get("GITHUB_RUN_ID"),
            "attempt": env.get("GITHUB_RUN_ATTEMPT"), "device": "NOT_RUN",
            "minos": minimum, "platform": "iphoneos", "arch": "arm64", "status": "RUNNING",
            "phase": "preflight", "expected_xcode": xcode, "expected_sdk": sdk}
    try:
        meta.update(host=output("uname", "-m"), macOS=output("sw_vers", "-productVersion"),
                    xcode=output("xcodebuild", "-version"),
                    sdk=output("xcrun", "--sdk", "iphoneos", "--show-sdk-version"),
                    sdk_build=output("xcrun", "--sdk", "iphoneos", "--show-sdk-build-version"),
                    free_mib=shutil.disk_usage(root).free // MIB)
        print(json.dumps(meta, indent=2))
        require(meta["xcode"].splitlines()[0] == "Xcode " + xcode and meta["sdk"] == sdk,
                "Recheck the selected GitHub image, Xcode and SDK")
        # Check the selected VM and SDK before spending time on the WebKit clone.
        meta["phase"] = "sdk-smoke"
        smoke(root, report, minimum)
        meta["sdk_smoke"] = "SYSTEM_SDK_LINKED"
        print(f"SDK smoke passed on {image} for arm64 iOS {minimum}", flush=True)
        if mode == "hosted-smoke":
            meta.update(status="SYSTEM_SDK_LINKED", phase="done")
            return
        jsc_only = mode == "jsc17"
        pin = PINS[name]
        src = root / "WebKit"
        meta.update(source=pin, jobs=jobs, phase="checkout")
        print("Sparse checkout", pin["tag"], pin["commit"])
        checkout(src, pin)
        meta["after_checkout_mib"] = shutil.disk_usage(root).free // MIB
        generator = src / "Source/WTF/Scripts/generate-unified-source-bundles.rb"
        require(generator.is_file(), "WTF unified source generator missing from checkout")
        meta["generator_sha256"] = digest(generator)
        scheme, selected = make_scheme((src / ORIGINAL).read_bytes(), jsc_only)
        (src / SCHEMES / (SCHEME + ".xcscheme")).write_bytes(scheme)
        meta.update(targets=selected, phase="xcodebuild")
        os.environ["WEBKIT_OUTPUTDIR"] = str(root / "products")
        compile_webkit(xcode_command(root, minimum, jobs), root, report, start)
        meta["phase"] = "products"
        meta["archive_sha256"] = collect(root, report, minimum, jsc_only, env.get("BINARIES") == "true")
        meta.update(status="JSC_BUILT" if jsc_only else "FRAMEWORKS_AND_XPC_BUILT", phase="done")
    except Exception as err:
        meta.update(status="FAILED", error=str(err)[:3000])
        raise
    finally:
        meta.update(elapsed_s=int(time.monotonic() - start), free_end_mib=shutil.disk_usage(root).free // MIB)
        (report / "manifest.json").write_text(json.dumps(meta, indent=2))
        with open(env["GITHUB_STEP_SUMMARY"], "a") as summary:
            print(f"**{mode}** — {meta['status']} · {image} · {meta['elapsed_s']} s", file=summary)
            print(f"\nLast phase: {meta['phase']} · SDK check: {meta.get('sdk_smoke', 'not passed')}", file=summary)
            print("\nDevice execution and engine provenance on iOS remain unverified.", file=summary)
        print(meta["status"])


if __name__ == "__main__":
    main(sys.argv[1])
