#!/usr/bin/env python3
"""Public-only live-browser QA for anonymous BrowserParity census SPA.
No work-domain navigation, authentication, user data or automated site probing.
"""
import json
import os
import pathlib
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

URL = "https://sempersupra.github.io/experiments/runtime-census/reachability.html"
OUT = pathlib.Path("artifacts/reachability-live")
OUT.mkdir(parents=True, exist_ok=True)
receipt = {"classification": "PUBLIC_ANONYMOUS_BROWSER", "url": URL,
           "source_sha": os.environ.get("GITHUB_SHA","UNKNOWN"),
           "run_id": os.environ.get("GITHUB_RUN_ID","UNKNOWN"),
           "checks": [], "requests": [], "page_errors": [], "blocked_requests": []}

def check(name, run):
    try:
        detail = run()
        receipt["checks"].append({"name": name, "status": "PASS", "detail": detail})
        print("PASS", name, flush=True)
        return True
    except Exception as e:
        receipt["checks"].append({"name": name, "status": "FAIL", "reason": str(e)[:320]})
        print("FAIL", name, str(e)[:200], flush=True)
        return False

def report(page):
    return json.loads(page.locator("#report-json").inner_text())

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    receipt["chromium_version"] = browser.version
    context = browser.new_context(viewport={"width": 1280, "height": 800},
                                  accept_downloads=False)
    page = context.new_page()
    page.on("pageerror", lambda e: receipt["page_errors"].append(str(e)[:200]))
    page.on("request", lambda r: receipt["requests"].append(
        {"method": r.method, "url": r.url[:180]}))
    def route_guard(route):
        u = urlsplit(route.request.url)
        allowed = (u.scheme == "https" and u.hostname == "sempersupra.github.io"
                   and u.port in (None, 443)
                   and u.path.startswith("/experiments/runtime-census/")
                   and route.request.method == "GET")
        if not allowed:
            receipt["blocked_requests"].append(route.request.url[:180])
            route.abort()
        else:
            route.continue_()
    page.route("**/*", route_guard)

    def visit():
        response = page.goto(URL, wait_until="domcontentloaded", timeout=25000)
        if response is None or response.status != 200:
            raise AssertionError("Live HTTP response not 200")
        page.locator("#work-sites article.site").first.wait_for(timeout=10000)
        assert page.title().startswith("BrowserParity")
        return {"http": response.status, "title": page.title()}
    ready = check("Live HTTPS page loads and client JS renders", visit)
    if ready:
        def inventory():
            a = page.locator("#sites article.site").count()
            b = page.locator("#work-sites article.site").count()
            assert (a, b) == (11, 25), (a, b)
            return {"public": a, "work": b}
        check("Exactly 36 rendered site entries", inventory)

        def initial():
            r = report(page)
            assert r["handling"] == "LOCAL_ONLY_NO_AUTOMATIC_EXPORT"
            assert r["directProbes"]["sameOrigin"]["status"] == "NOT_RUN"
            assert r["directProbes"]["corsGithub"]["status"] == "NOT_RUN"
            assert all(s["navigation"] == "UNKNOWN" for s in r["sites"])
            return {"no_automatic_probes": True, "no_claims": True}
        check("No automatic probes or reachability claims", initial)

        def links():
            for href in ("https://safe.apps.mil/",
                         "https://dots.dodiis.mil/webtransfer/#/"):
                link = page.locator(f'#work-sites a[href="{href}"]')
                assert link.count() == 1, href
                assert link.get_attribute("rel") == "noopener noreferrer"
                assert link.get_attribute("referrerpolicy") == "no-referrer"
            return {"work_site_links": "present, not followed"}
        check("SAFE/DOTS links are manual only", links)

        check("Desktop Chromium screenshot", lambda: (
            page.screenshot(path=str(OUT / "desktop.png")), "desktop.png")[1])

        def same_origin():
            page.locator("#same-origin-button").click()
            page.wait_for_function("""() =>
              JSON.parse(document.querySelector('#report-json').textContent)
              .directProbes.sameOrigin.status !== 'NOT_RUN'""", timeout=7000)
            r = report(page)
            assert r["directProbes"]["sameOrigin"]["status"] == "PASS", r["directProbes"]["sameOrigin"]
            return r["directProbes"]["sameOrigin"]
        check("Explicit-click same-origin fixture GET", same_origin)

        def memory():
            page.locator("#access-context").select_option("MENLO_WORKSTATION")
            page.locator("#nav-dod-safe").select_option("REACHABLE")
            page.locator("#interaction-dod-safe").select_option("WORKS")
            page.locator("#access-context").select_option("OPEN_INTERNET")
            assert page.locator("#nav-dod-safe").input_value() == "UNKNOWN"
            page.locator("#access-context").select_option("MENLO_WORKSTATION")
            assert page.locator("#nav-dod-safe").input_value() == "REACHABLE"
            s = next(x for x in report(page)["sites"] if x["id"] == "dod-safe")
            assert s["evidence"] == "OPERATOR_REPORTED"
            return {"synthetic_manual_state": "isolated, not native reachability"}
        check("Network-context UI isolation, no site navigation", memory)

        def locales():
            for language in ("de", "th", "en"):
                page.locator("#language").select_option(language)
                assert page.locator("html").get_attribute("lang") == language
            return {"locales": ["en", "de", "th"]}
        check("English/German/Thai UI switching", locales)

        def mobile():
            page.set_viewport_size({"width": 390, "height": 844})
            context_selector = page.locator("#access-context")
            box = context_selector.bounding_box()
            assert box is not None, "context selector missing"
            assert 0 <= box["y"] and box["y"] + box["height"] <= 844, (
                "context selector not in first mobile viewport", box)
            assert page.locator(".caution-brief").is_visible(), "visible safety caution missing"
            assert page.locator('.quick-jumps a[href="#work-sites-heading"]').is_visible()
            assert page.locator("details.guidance").first.evaluate("(e) => e.open") is False
            assert page.locator("#work-sites article.site").count() == 25
            page.screenshot(path=str(OUT / "mobile.png"))
            return {"viewport": "390x844", "selector_bottom": round(box["y"]+box["height"],1)}
        check("Mobile first-fold context selector and safety layout", mobile)

        def no_work_requests():
            unexpected = [x for x in receipt["requests"]
                          if x["method"] != "GET" or
                          urlsplit(x["url"]).scheme != "https" or
                          urlsplit(x["url"]).hostname != "sempersupra.github.io" or
                          not urlsplit(x["url"]).path.startswith("/experiments/runtime-census/")]
            assert not receipt["blocked_requests"], receipt["blocked_requests"]
            assert not unexpected, unexpected
            return {"total_requests": len(receipt["requests"]), "work_site_requests": 0}
        check("No outgoing requests to work/third-party sites", no_work_requests)
        check("No uncaught JavaScript exceptions",
              lambda: (len(receipt["page_errors"]) == 0 or
                       (_ for _ in ()).throw(AssertionError(receipt["page_errors"]))))
    context.close()
    browser.close()

receipt["summary"] = {
    "passed": sum(x["status"] == "PASS" for x in receipt["checks"]),
    "failed": sum(x["status"] == "FAIL" for x in receipt["checks"]),
    "scope": "public anonymous Chromium only, NOT Menlo/NIPRnet"
}
(OUT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print("RESULT", json.dumps(receipt["summary"]), flush=True)
sys.exit(1 if receipt["summary"]["failed"] else 0)
