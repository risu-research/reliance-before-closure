#!/usr/bin/env python3
"""Windows portable distribution wrapper for frozen Reliance Inspector v0.4.0.

Distribution-only code. It does not replace or modify the frozen semantic consumer,
offline evidence verifier, canonical browser assets, or archived v0.4.0 ZIP.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import socket
import sys
import tempfile
import threading
import webbrowser
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

VERSION = "0.4.0"
SOURCE_ARCHIVE_SHA256 = "1fdcb8edb34b13cc263eca3b633de243a7c0a1bd4306ceba5259c30ce9aa567d"
EXPECTED = {
    "frozen/rely.py": "81eaee3b12f3b2963c26d5844e494f8a39efc7ca38e3889cfe9bbb51b307c9f2",
    "frozen/verify_evidence.py": "2e18bfb26295abcf0ed29fe7dcb77afeb442af1eeec10492fa11892076eabcd6",
    "records.py": "80a93e113832ea9561f53b1077f95c5c18dc54480403f4e10bf95e9392ac9a4d",
    "public/app.js": "5ced25a47111d39f49a09ac1202660468cbeb856425bfc278728fdab8d8b08b6",
    "public/cases.json": "29ba243580ac7f96cf34b05031963d10417cd610142d55ddc594ba581e2bb252",
    "public/index.html": "6bd9dcf6bef59c406c71ac4231370b89f582e6caa25956140ea20949144c5eed",
    "public/styles.css": "f06cd69a148fb34298d011280e1bdab52e2d469f88ad71984a77185de8089872",
}
MAX_UPLOAD = 100 * 1024 * 1024
MAX_ZIP_ENTRIES = 2000
MAX_UNCOMPRESSED_TOTAL = 256 * 1024 * 1024
MAX_UNCOMPRESSED_MEMBER = 96 * 1024 * 1024


def root_dir() -> Path:
    bundle = getattr(sys, "_MEIPASS", None)
    return Path(bundle) if bundle else Path(__file__).resolve().parent


ROOT = root_dir()
PUBLIC = ROOT / "public"


def digest_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_embedded_assets() -> None:
    for rel, expected in EXPECTED.items():
        path = ROOT / rel
        if not path.is_file():
            raise RuntimeError(f"missing embedded frozen asset: {rel}")
        actual = digest_file(path)
        if actual != expected:
            raise RuntimeError(f"embedded frozen asset hash mismatch: {rel}: {actual}")


verify_embedded_assets()
semantic = load_module("reliance_semantic_frozen", ROOT / "frozen" / "rely.py")
verifier = load_module("reliance_evidence_verifier_frozen", ROOT / "frozen" / "verify_evidence.py")
records = load_module("reliance_records", ROOT / "records.py")
CORE_SHA = EXPECTED["frozen/rely.py"]
VERIFIER_SHA = EXPECTED["frozen/verify_evidence.py"]


def safe_zip_preflight(data: bytes):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                return False, "too_many_zip_entries"
            total = sum(item.file_size for item in infos)
            if total > MAX_UNCOMPRESSED_TOTAL:
                return False, "zip_uncompressed_total_too_large"
            if any(item.file_size > MAX_UNCOMPRESSED_MEMBER for item in infos):
                return False, "zip_member_too_large"
    except zipfile.BadZipFile:
        return False, "invalid_zip"
    return True, None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def end_headers(self):
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        return

    def _json(self, status, obj):
        data = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        route = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            return self._json(400, {"ok": False, "error": "invalid_content_length"})
        if length <= 0 or length > MAX_UPLOAD:
            return self._json(413, {"ok": False, "error": "invalid_or_oversize_body"})
        body = self.rfile.read(length)

        if route == "/api/evaluate":
            try:
                payload = json.loads(body)
                cert = payload["certificate"]
                action = payload["actionBound"]
                context = payload["relyingContext"]
                result = semantic.rely(cert, action, context)
                record = records.evaluation_record(
                    certificate=cert,
                    action=action,
                    context=context,
                    result=result,
                    semantic_core_sha256=CORE_SHA,
                )
                return self._json(200, {"ok": True, "record": record, "semanticEngine": "frozen/rely.py"})
            except Exception as exc:
                return self._json(400, {"ok": False, "error": type(exc).__name__, "detail": str(exc)})

        if route == "/api/verify-evidence":
            ok, reason = safe_zip_preflight(body)
            if not ok:
                return self._json(400, {"ok": False, "error": reason})
            temp = None
            try:
                with tempfile.NamedTemporaryFile(prefix="reliance-inspector-", suffix=".zip", delete=False) as handle:
                    handle.write(body)
                    temp = Path(handle.name)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    verifier.main(temp)
                output = stdout.getvalue()
                record = records.verification_record(
                    evidence_path=temp,
                    verifier_stdout=output,
                    verifier_sha256=VERIFIER_SHA,
                    semantic_core_sha256=CORE_SHA,
                )
                return self._json(200, {"ok": True, "record": record, "verifier": "frozen/verify_evidence.py"})
            except Exception as exc:
                return self._json(422, {"ok": False, "error": type(exc).__name__, "detail": str(exc)})
            finally:
                if temp and temp.exists():
                    temp.unlink()

        return self._json(404, {"ok": False, "error": "not_found"})


def choose_server():
    host = "127.0.0.1"
    env_port = os.environ.get("RELIANCE_INSPECTOR_PORT")
    candidates = [int(env_port)] if env_port else list(range(8765, 8786))
    last_error = None
    for port in candidates:
        try:
            return ThreadingHTTPServer((host, port), Handler), f"http://{host}:{port}/"
        except OSError as exc:
            last_error = exc
    raise RuntimeError(f"could not bind a loopback port: {last_error}")


def self_test() -> int:
    verify_embedded_assets()
    sample = {
        "certificate": {
            "claimIdentity": "urn:example:claim",
            "semanticProfile": "THRESHOLD_SLACK_V0",
            "unit": "UNIT",
            "snapshotVerdict": "SATISFIED",
            "boundaryStatus": "PROVEN",
            "stability": "STABLE",
            "stabilityMargin": "1",
            "boundaryIdentity": "urn:example:boundary",
            "trustProfileIdentity": "urn:example:trust",
        },
        "actionBound": {
            "claimIdentity": "urn:example:claim",
            "semanticProfile": "THRESHOLD_SLACK_V0",
            "unit": "UNIT",
            "qualification": "PROVEN",
            "scope": "POST_ACTION_ADMISSIBLE_FUTURES",
            "adverseConsumption": {"kind": "FINITE", "value": "1"},
            "boundaryIdentity": "urn:example:boundary",
            "trustProfileIdentity": "urn:example:trust",
        },
        "relyingContext": {
            "claimIdentity": "urn:example:claim",
            "semanticProfile": "THRESHOLD_SLACK_V0",
            "unit": "UNIT",
            "boundaryIdentity": "urn:example:boundary",
            "trustProfileIdentity": "urn:example:trust",
        },
    }
    result = semantic.rely(sample["certificate"], sample["actionBound"], sample["relyingContext"])
    if not isinstance(result, dict) or result.get("applicability") != "SUPPORTED":
        raise RuntimeError(f"frozen semantic self-test failed: {result}")
    if result.get("authorizationInferred") is not False or result.get("reservationInferred") is not False:
        raise RuntimeError(f"frozen non-inference self-test failed: {result}")
    if sys.stdout is not None:
        print("Reliance Inspector Windows portable self-test: PASS")
    return 0


def run_gui() -> int:
    import tkinter as tk
    from tkinter import messagebox

    try:
        server, url = choose_server()
    except Exception as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Reliance Inspector", str(exc))
        root.destroy()
        return 1

    thread = threading.Thread(target=server.serve_forever, name="reliance-inspector-loopback", daemon=True)
    thread.start()

    root = tk.Tk()
    root.title(f"Reliance Inspector v{VERSION}")
    root.geometry("470x235")
    root.resizable(False, False)

    frame = tk.Frame(root, padx=28, pady=24)
    frame.pack(fill="both", expand=True)
    tk.Label(frame, text="Reliance Inspector", font=("Segoe UI", 18, "bold"), anchor="w").pack(fill="x")
    tk.Label(frame, text=f"v{VERSION} · local-only research instrument", font=("Segoe UI", 10), anchor="w").pack(fill="x", pady=(3, 14))
    tk.Label(frame, text="The full Inspector is running only on this computer.\nPrivate evidence is not uploaded to RISU or a cloud service.", justify="left", anchor="w").pack(fill="x")
    tk.Label(frame, text=url, font=("Consolas", 9), anchor="w").pack(fill="x", pady=(14, 12))

    buttons = tk.Frame(frame)
    buttons.pack(fill="x")
    tk.Button(buttons, text="Open Inspector", command=lambda: webbrowser.open(url), width=18).pack(side="left")

    stopped = False

    def stop():
        nonlocal stopped
        if stopped:
            return
        stopped = True
        server.shutdown()
        server.server_close()
        root.destroy()

    tk.Button(buttons, text="Stop Inspector", command=stop, width=18).pack(side="left", padx=(10, 0))
    root.protocol("WM_DELETE_WINDOW", stop)
    root.after(350, lambda: webbrowser.open(url))
    root.mainloop()
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
