"""Loopback-only HTTP service for the CARD-006 release exercise."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys
from threading import Lock, Thread
from time import perf_counter_ns

# Define the executable's on-disk identity without importing unrelated application code.
from replay import canonical, digest, stamp

LISTEN = "127.0.0.1"
PATH = "/checkout"
SERVICE = "test-checkout"
REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,96}")


def artifact_identity(code, config):
    return "sha256:" + digest(canonical({"test_service.py": digest(code), "deployment.json": digest(config)}))


class TestServer(ThreadingHTTPServer):
    daemon_threads = True


def serve(config_path, target):
    config_data = config_path.read_bytes()
    config = json.loads(config_data)
    assert set(config) == {"case_id", "deployment_id", "version", "tax_trust_root"}
    assert config["tax_trust_root"] in ("configured", "missing")
    code = Path(__file__).read_bytes()
    artifact = artifact_identity(code, config_data)
    lock = Lock()
    with target.open("xb", buffering=0) as log:
        def record(value):
            with lock:
                log.write(canonical(value))

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                seen_at = stamp()
                start = perf_counter_ns()
                request_id = self.headers.get("X-Request-ID", "")
                valid = REQUEST_ID.fullmatch(request_id) and self.path == PATH
                fault = config["tax_trust_root"] == "missing"
                status = (503 if fault else 200) if valid else 400
                result = "controlled tax-client trust root missing from deployed configuration" if fault else "checkout completed with configured test tax trust root"
                if not valid:
                    result = "unexpected loopback request"
                body = canonical({"status": status, "artifact": artifact, "message": result})
                response_sent = True
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("X-RolloutTrace-Artifact", artifact)
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError, TimeoutError):
                    response_sent = False
                record({"type": "request", "event_time": seen_at, "request_id": request_id if valid else None,
                        "path": PATH if valid else None, "status": status, "artifact_id": artifact,
                        "deployment_id": config["deployment_id"], "response_written": response_sent,
                        "handler_ns": perf_counter_ns() - start, "message": result})

        with TestServer((LISTEN, 0), Handler) as server:
            import os
            started = {"type": "deployment_start", "event_time": stamp(), "pid": os.getpid(),
                       "port": server.server_port, "bind": LISTEN, "service": SERVICE, "artifact_id": artifact,
                       "deployment": config, "code_sha256": digest(code), "config_sha256": digest(config_data)}
            record(started)
            print(json.dumps(started), flush=True)

            def stop_when_requested():
                sys.stdin.buffer.read()
                server.shutdown()

            Thread(target=stop_when_requested, daemon=True).start()
            server.serve_forever(poll_interval=0.05)
            record({"type": "deployment_stop", "event_time": stamp(), "pid": os.getpid(),
                    "artifact_id": artifact, "deployment_id": config["deployment_id"]})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--config", required=True, type=Path)
    cli.add_argument("--raw-log", required=True, type=Path)
    args = cli.parse_args()
    serve(args.config, args.raw_log)
