"""Exercise the local WKProbe page using Ubuntu's ChromeDriver. No iOS verdict."""
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError, HTTPError
from urllib.request import urlopen, Request

PAGE = Path(__file__).resolve().with_name("engine.html")
ELEMENT = "element-6066-11e4-a52e-4f735466cecf"


def wait(read, wanted, timeout=10):
    stop = time.monotonic() + timeout
    value = None
    while time.monotonic() < stop:
        try:
            value = read()
            if wanted(value):
                return value
        except HTTPError:
            raise
        except URLError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Timed out. Last observation: {value}")


def test_page(base):
    def call(method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = Request(base + path, data=body, method=method, headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=30) as response:
                return json.load(response)["value"]
        except HTTPError as exc:
            raise RuntimeError(exc.read().decode(errors="replace")[:1400]) from exc

    wait(lambda: call("GET", "/status"), lambda s: s["ready"])
    options = {"args": ["--headless", "--window-size=480,920", "--disable-background-networking"]}
    session = call("POST", "/session", {"capabilities": {"alwaysMatch": {
        "browserName": "chrome", "goog:chromeOptions": options}}})
    prefix = "/session/" + session["sessionId"]

    def element(selector):
        return call("POST", prefix + "/element", {"using": "css selector", "value": selector})[ELEMENT]

    def click(selector):
        call("POST", prefix + "/element/" + element(selector) + "/click", {})

    def read():
        return json.loads(call("GET", prefix + "/element/" + element("#report") + "/text"))

    try:
        call("POST", prefix + "/url", {"url": PAGE.as_uri()})
        initial = read()
        if initial["set"] != "PASS" or initial["popover"] != "PENDING":
            raise RuntimeError(initial)
        # A click on the page heading exercises native light dismissal.
        for i, selector in enumerate(("#open", "header", "#open", "#close"), 1):
            click(selector)
            result = wait(read, lambda row: len(row["events"]) == i)
            if result["popover"] == "FAIL":
                raise RuntimeError(result)
        if (result["events"] != ["open", "dismiss", "open", "button"]
                or result["popover"] != "PASS" or result["engine"] != "UNVERIFIED"):
            raise RuntimeError(result)
        click("#reset")
        wait(read, lambda row: row == initial)
        click("#open")
        wait(read, lambda row: row["events"] == ["open"])
        click("#close")
        wait(read, lambda row: row["popover"] == "FAIL")
        return {"platform": "Linux", "browser": "Chrome",
                "version": session["capabilities"]["browserVersion"],
                "fixture_sha256": hashlib.sha256(PAGE.read_bytes()).hexdigest(),
                "correct_sequence": result, "wrong_sequence_rejected": True,
                "ios_device": "NOT_RUN"}
    finally:
        call("DELETE", prefix)


def main(destination):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with subprocess.Popen(["chromedriver", f"--port={port}", "--log-level=WARNING"]) as driver:
        try:
            data = test_page(f"http://127.0.0.1:{port}")
            destination.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(data, indent=2))
        finally:
            driver.terminate()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
