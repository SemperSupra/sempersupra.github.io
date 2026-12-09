"""R19: bounded Guacamole mode-specific browser evidence, public synthetic lab only.

Not a remote-access implementation. All browser requests are limited to the
exact Docker-inspected Guacamole container. No real identities/hosts.
"""
import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import time
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

OUT = pathlib.Path("artifacts/guac-r17")
OUT.mkdir(parents=True, exist_ok=True)
BASE = os.environ.get("GUAC_BROWSER_BASE", "")
parsed = urlsplit(BASE)
assert parsed.scheme == "http" and parsed.path == "/guacamole/" and parsed.port == 8080
def docker_output(*args):
    return subprocess.check_output(["docker", *args], text=True, stderr=subprocess.STDOUT, timeout=12)
TARGET = os.environ.get("GUAC_BROWSER_TARGET", "")
assert TARGET in ("r17-guacamole", "r17-http-only-proxy"), "Unexpected synthetic container target"
container_ip = docker_output("inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
                             TARGET).strip()
assert container_ip and parsed.hostname == container_ip, "Guacamole origin must match exact Docker container"
ALLOWED_NETLOC = parsed.netloc
CREDS = pathlib.Path(".r17-guac-secret/auth.json")

def stage(mode, phase, data=None):
    item = {
        "schema": "browserparity.guacamole-r19/v1",
        "classification": "PUBLIC_SYNTHETIC_REAL_BROWSER_GUACAMOLE",
        "mode": mode,
        "phase": phase,
        "evidence": data or {},
        "menloHIL": "NOT_RUN",
        "sovereignNetwork": "NOT_CONTACTED",
        "authorization": "SYNTHETIC_FILE_MAPPING_ONLY",
    }
    destination = OUT / f"receipt-{mode}.json"
    temporary = destination.with_suffix(".partial")
    temporary.write_text(json.dumps(item, indent=2, sort_keys=True) + "\n")
    os.replace(temporary, destination)
    print("GUAC_R19_STAGE", json.dumps({"mode": mode, "phase": phase}), flush=True)

def rfb_updates():
    return docker_output("logs", "r17-vnc").count("RFB_UPDATE_SENT")

def guac_http_fallback_logged():
    return "Using HTTP tunnel (not WebSocket)" in docker_output("logs", "r17-guacamole")

def visit(browser, mode, creds):
    started = time.monotonic()
    initial_updates = rfb_updates()
    context = browser.new_context(accept_downloads=False, permissions=[],
                                  service_workers="block", locale="en-US")
    events = {"websockets": [], "requests": [], "errors": [], "blocked": 0, "downloads": 0}
    def only_allowed(route):
        parts = urlsplit(route.request.url)
        if ((parts.scheme == "http" and parts.netloc == ALLOWED_NETLOC)
                or parts.scheme in ("blob", "data")):
            route.continue_()
        else:
            events["blocked"] += 1
            route.abort()
    context.route("**/*", only_allowed)
    # HTTP fallback is forced by a *real* HTTP-only server boundary in the
    # isolated Docker bridge, not by synthetic Playwright WebSocket mocking.
    page = context.new_page()
    page.on("websocket", lambda ws: events["websockets"].append(ws.url))
    page.on("request", lambda r: events["requests"].append(r.url)
            if "/tunnel" in urlsplit(r.url).path else None)
    page.on("pageerror", lambda exc: events["errors"].append(type(exc).__name__))
    page.on("download", lambda _: events.__setitem__("downloads", events["downloads"] + 1))
    try:
        stage(mode, "NAVIGATING")
        response = page.goto(BASE, wait_until="domcontentloaded", timeout=20000)
        assert response is not None and response.status == 200, "Guacamole web origin unavailable"
        username = page.locator('input[name="username"], input[type="text"]').first
        password = page.locator('input[type="password"]').first
        username.wait_for(state="visible", timeout=15000)
        username.fill(creds["username"])
        password.fill(creds["password"])
        password.press("Enter")
        page.wait_for_function(
            "() => Boolean(document.querySelector('a.home-connection') || document.querySelector('.client-view'))",
            timeout=20000,
        )
        home = page.locator("a.home-connection").filter(has_text="Synthetic RFB")
        if home.count():
            home.first.wait_for(state="visible", timeout=10000)
            home.first.click()
            nav_route = "VISIBLE_HOME_CONNECTION"
        else:
            assert page.locator(".client-view").count(), "No source-qualified client view"
            nav_route = "AUTO_ENTERED_SINGLE_CONNECTION"
        print("GUAC_R19_NAVIGATION", json.dumps({"mode": mode, "route": nav_route}), flush=True)
        page.locator("canvas:visible").first.wait_for(state="visible", timeout=20000)
        page.wait_for_timeout(1200)
        canvas_count = page.locator("canvas:visible").count()
        assert canvas_count > 0
        screenshot = OUT / f"guacamole-{mode}.png"
        page.screenshot(path=str(screenshot), full_page=False)
        # Actual read-only effect negative: no synthetic keyboard/pointer
        # input should reach the RFB target, even when Chromium sends it.
        # Log categories only, never key contents or clipboard data.
        input_before = docker_output("logs", "r17-vnc").count("RFB_INPUT_RECEIVED")
        page.mouse.click(220, 320)
        page.keyboard.press("A")
        page.wait_for_timeout(220)
        input_after = docker_output("logs", "r17-vnc").count("RFB_INPUT_RECEIVED")
        after_updates = rfb_updates()
        ws_urls = [urlsplit(x) for x in events["websockets"]]
        ws_tunnels = [x for x in ws_urls if "websocket-tunnel" in x.path]
        http_tunnels = [urlsplit(x) for x in events["requests"]
                        if "/tunnel" in urlsplit(x).path and "websocket" not in urlsplit(x).path]
        bad_websockets = sum(x.scheme != "ws" or x.netloc != ALLOWED_NETLOC for x in ws_urls)
        fallback_log = guac_http_fallback_logged()
        evidence = {
            "navigation": nav_route,
            "canvas_count": canvas_count,
            "screenshot_sha256": hashlib.sha256(screenshot.read_bytes()).hexdigest(),
            "screenshot_bytes": screenshot.stat().st_size,
            "rfb_update_before": initial_updates,
            "rfb_update_after": after_updates,
            "rfb_update_delta": after_updates - initial_updates,
            "read_only_input_delta": input_after - input_before,
            "websocket_tunnel_observed": bool(ws_tunnels),
            "http_tunnel_observed": bool(http_tunnels),
            "http_tunnel_backend_log": fallback_log,
            "unexpected_ws": bad_websockets,
            "blocked_requests": events["blocked"],
            "page_error_count": len(events["errors"]),
            "download_count": events["downloads"],
            "elapsed_ms_before_teardown": round((time.monotonic() - started) * 1000),
        }
        stage(mode, "FRAME_EVIDENCE", evidence)
        assert evidence["rfb_update_delta"] >= 1, "No new RFB frame for this mode"
        assert evidence["read_only_input_delta"] == 0, "Read-only Guacamole forwarded synthetic input"
        assert not bad_websockets and not events["blocked"], "Unadmitted browser destination"
        assert not events["errors"] and not events["downloads"], "Browser runtime error or download"
        if mode == "websocket":
            assert ws_tunnels, "No native Guacamole WebSocket tunnel observed"
        else:
            assert http_tunnels and fallback_log, "Actual Guacamole HTTP tunnel not independently observed"
        stage(mode, "TRANSPORT_EVIDENCE", evidence)
        return evidence
    finally:
        print("GUAC_R19_CONTEXT_CLOSE_BEGIN", mode, flush=True)
        context.close()
        print("GUAC_R19_CONTEXT_CLOSE_DONE", mode, flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("websocket", "http-fallback"), required=True)
    mode = parser.parse_args().mode
    creds = json.loads(CREDS.read_text())
    stage(mode, "STARTED")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                evidence = visit(browser, mode, creds)
            finally:
                print("GUAC_R19_BROWSER_CLOSE_BEGIN", mode, flush=True)
                browser.close()
                print("GUAC_R19_BROWSER_CLOSE_DONE", mode, flush=True)
        stage(mode, "COMPLETE", evidence)
    except Exception as exc:
        previous = json.loads((OUT / f"receipt-{mode}.json").read_text())
        stage(mode, "ERROR", {
            "previous_phase": previous["phase"],
            "previous_evidence": previous.get("evidence", {}),
            "exception_type": type(exc).__name__,
        })
        raise

if __name__ == "__main__":
    main()
