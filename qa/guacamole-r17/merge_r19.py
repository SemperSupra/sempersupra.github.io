"""R19 fail-closed synthetic Guacamole mode receipt aggregation.

Source-only logic: a screenshot, WebSocket occurrence, or one green mode cannot
promote the two-mode qualification without terminal teardown and RFB evidence.
"""
import argparse
import json
import pathlib
import tempfile

MODES = ("websocket", "http-fallback")

def summarize(folder):
    folder = pathlib.Path(folder)
    exit_file = folder / "mode-exits.txt"
    exits = {}
    if exit_file.exists():
        for line in exit_file.read_text().splitlines():
            parts = line.split(":")
            if len(parts) == 2 and parts[0] in MODES and parts[1].isdigit():
                exits[parts[0]] = int(parts[1])
    modes = []
    for mode in MODES:
        path = folder / f"receipt-{mode}.json"
        try:
            item = json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            item = {}
        evidence = item.get("evidence") or {}
        checks = (
            item.get("mode") == mode
            and item.get("phase") == "COMPLETE"
            and exits.get(mode) == 0
            and evidence.get("rfb_update_delta", 0) >= 1
            and evidence.get("screenshot_bytes", 0) > 1024
            and "read_only_input_delta" in evidence
            and evidence["read_only_input_delta"] == 0
            and evidence.get("page_error_count") == 0
            and evidence.get("download_count") == 0
            and evidence.get("blocked_requests") == 0
            and evidence.get("unexpected_ws") == 0
        )
        if mode == "websocket":
            checks = checks and evidence.get("websocket_tunnel_observed") is True
        else:
            checks = (checks
                      and evidence.get("http_tunnel_observed") is True
                      and evidence.get("http_tunnel_backend_log") is True)
        modes.append({
            "mode": mode, "exit_code": exits.get(mode),
            "phase": item.get("phase", "MISSING"), "accepted": bool(checks),
            "rfb_update_delta": evidence.get("rfb_update_delta", 0),
            "websocket_tunnel_observed": bool(evidence.get("websocket_tunnel_observed")),
            "http_tunnel_observed": bool(evidence.get("http_tunnel_observed")),
            "http_tunnel_backend_log": bool(evidence.get("http_tunnel_backend_log")),
        })
    return {
        "schema": "browserparity.guacamole-r19-summary/v1",
        "classification": "PUBLIC_SYNTHETIC_REAL_BROWSER_GUACAMOLE",
        "modes": modes,
        "accepted": all(x["accepted"] for x in modes),
        "menloHIL": "NOT_RUN", "sovereignNetwork": "NOT_CONTACTED",
        "productionEffect": "NOT_RUN",
    }

def selftest():
    with tempfile.TemporaryDirectory() as root:
        path = pathlib.Path(root)
        example = {
            "rfb_update_delta": 1, "screenshot_bytes": 4096,
            "page_error_count": 0, "download_count": 0,
            "read_only_input_delta": 0,
            "blocked_requests": 0, "unexpected_ws": 0,
            "websocket_tunnel_observed": True,
            "http_tunnel_observed": True, "http_tunnel_backend_log": True,
        }
        (path / "mode-exits.txt").write_text("websocket:0\nhttp-fallback:0\n")
        for mode in MODES:
            (path / f"receipt-{mode}.json").write_text(
                json.dumps({"mode": mode, "phase": "COMPLETE", "evidence": example}))
        assert summarize(path)["accepted"]
        (path / "receipt-http-fallback.json").unlink()
        assert not summarize(path)["accepted"], "missing second mode must fail"
        (path / "receipt-http-fallback.json").write_text(
            json.dumps({"mode": "http-fallback", "phase": "FRAME_EVIDENCE", "evidence": example}))
        assert not summarize(path)["accepted"], "screenshot before teardown must fail"
        (path / "receipt-http-fallback.json").write_text(
            json.dumps({"mode": "http-fallback", "phase": "COMPLETE", "evidence": {**example, "http_tunnel_backend_log": False}}))
        assert not summarize(path)["accepted"], "unverified fallback must fail"
        (path / "receipt-http-fallback.json").write_text(
            json.dumps({"mode": "http-fallback", "phase": "COMPLETE",
                        "evidence": {**example, "read_only_input_delta": 1}}))
        assert not summarize(path)["accepted"], "forwarded user input must fail"
    print("GUAC_R19_RECEIPT_SELFTEST PASS", flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--out", default="artifacts/guac-r17")
    opts = parser.parse_args()
    if opts.selftest:
        selftest()
        return
    root = pathlib.Path(opts.out)
    root.mkdir(parents=True, exist_ok=True)
    result = summarize(root)
    (root / "summary-r19.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print("GUAC_R19_SUMMARY", json.dumps(result, sort_keys=True), flush=True)
    if not result["accepted"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
