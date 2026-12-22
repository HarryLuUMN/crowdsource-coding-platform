"""Small local web server for the CrowdCode MVP."""

from __future__ import annotations

import json
import hashlib
import hmac
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from urllib.request import urlopen
from urllib.error import URLError

from answer_checker import TASK_ID, check_stockinette_answer
from vega_task import TASK_ID as VEGA_TASK_ID, SALES_DATA, evaluate_vega, evaluate_vega_runtime
from dsl_runtime import RUNTIME_TASKS, evaluate_runtime
from study_tasks import DSL_TASK_CATALOG, TASK_DSL, LEGACY_TASK_DSL, validate_task_dsl
from study_progress import task_progress, assert_task_unlocked
from programming_checkers import check_task
from documentation import render_documentation
from trace_admin import TraceAdminRepository
from trace_store import SessionConflict, TraceStore, utc_now

ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
ANNOTATION_DATA_DIR = ROOT / "annotation_data"
ANNOTATION_DATASET_NAMES = {"s4", "5f427", "691de", "67aa5", "65fda", "67658", "5e219", "5f67b"}
WORKER = ROOT / "compiler_worker.py"
MAX_REQUEST_BYTES = 1024 * 1024
MAX_SOURCE_CHARS = 100_000
COMPILE_TIMEOUT_SECONDS = 25
MAX_CONCURRENT_COMPILES = 2
MAX_WAITING_COMPILES = 16
COMPILE_QUEUE_TIMEOUT_SECONDS = 30
ADMIN_COOKIE_NAME = "knitscript_admin"
ADMIN_SESSION_SECONDS = 12 * 60 * 60
TRACE_STORAGE_DIR = Path(os.environ.get("TRACE_STORAGE_DIR", ROOT / "data" / "traces"))
_compile_slots = threading.BoundedSemaphore(MAX_CONCURRENT_COMPILES)
_waiting_slots = threading.BoundedSemaphore(MAX_WAITING_COMPILES)
_trace_store: TraceStore | None = None
_trace_store_lock = threading.Lock()


def get_trace_store() -> TraceStore:
    global _trace_store
    with _trace_store_lock:
        if _trace_store is None:
            _trace_store = TraceStore(TRACE_STORAGE_DIR)
        return _trace_store


def get_admin_repository() -> TraceAdminRepository:
    return TraceAdminRepository(get_trace_store())


def _admin_token() -> str | None:
    token = os.environ.get("TRACE_ADMIN_TOKEN", "").strip()
    return token if len(token) >= 20 else None


def _admin_cookie_value(token: str, issued_at: int | None = None) -> str:
    timestamp = issued_at if issued_at is not None else int(time.time())
    message = f"admin:{timestamp}".encode("utf-8")
    signature = hmac.new(token.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return f"{timestamp}.{signature}"


def _valid_admin_cookie(cookie_value: str | None, token: str) -> bool:
    if not cookie_value or "." not in cookie_value:
        return False
    timestamp_text, signature = cookie_value.split(".", 1)
    try:
        timestamp = int(timestamp_text)
    except ValueError:
        return False
    age = int(time.time()) - timestamp
    if age < -60 or age > ADMIN_SESSION_SECONDS:
        return False
    expected = _admin_cookie_value(token, timestamp).split(".", 1)[1]
    return hmac.compare_digest(signature, expected)


def _acquire_compile_slot() -> bool:
    if not _waiting_slots.acquire(blocking=False):
        return False
    try:
        return _compile_slots.acquire(timeout=COMPILE_QUEUE_TIMEOUT_SECONDS)
    finally:
        _waiting_slots.release()


def _queue_busy() -> tuple[int, dict[str, Any]]:
    return HTTPStatus.TOO_MANY_REQUESTS, {
        "ok": False,
        "error": {"type": "QueueBusy", "message": "The server is busy. Your code was not checked. Please try again."},
    }


def compile_source(source: str) -> tuple[int, dict[str, Any]]:
    if not isinstance(source, str):
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "source must be a string"}}
    if not source.strip():
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "Write some KnitScript before running."}}
    if len(source) > MAX_SOURCE_CHARS:
        return HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {
            "ok": False,
            "error": {"message": f"Source is limited to {MAX_SOURCE_CHARS:,} characters."},
        }
    if not _acquire_compile_slot():
        return _queue_busy()

    try:
        with tempfile.TemporaryDirectory(prefix="knitscript-run-") as work_dir:
            completed = subprocess.run(
                [sys.executable, str(WORKER)],
                input=source,
                text=True,
                cwd=work_dir,
                capture_output=True,
                timeout=COMPILE_TIMEOUT_SECONDS,
                env={
                    "PATH": os.environ.get("PATH", ""),
                    "PYTHONIOENCODING": "utf-8",
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
                check=False,
            )
    except subprocess.TimeoutExpired:
        return HTTPStatus.REQUEST_TIMEOUT, {
            "ok": False,
            "error": {"type": "Timeout", "message": f"Execution exceeded {COMPILE_TIMEOUT_SECONDS} seconds."},
        }
    finally:
        _compile_slots.release()

    if completed.returncode != 0:
        return HTTPStatus.INTERNAL_SERVER_ERROR, {
            "ok": False,
            "error": {"type": "RunnerError", "message": "The compiler worker stopped unexpectedly."},
            "details": completed.stderr[-4000:],
        }

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return HTTPStatus.INTERNAL_SERVER_ERROR, {
            "ok": False,
            "error": {"type": "RunnerError", "message": "The compiler returned an unreadable response."},
        }
    payload["exit_code"] = completed.returncode
    return HTTPStatus.OK, payload


def evaluate_source(source: str, task_id: str = TASK_ID) -> tuple[int, dict[str, Any]]:
    if task_id in TASK_DSL or task_id in RUNTIME_TASKS:
        if not isinstance(source, str) or not source.strip() or len(source) > MAX_SOURCE_CHARS:
            return HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "Provide nonempty source within the 100,000 character limit."}}
        if not _acquire_compile_slot():
            return _queue_busy()
        try:
            if task_id in RUNTIME_TASKS:
                return evaluate_runtime(source, task_id)
            dsl = TASK_DSL[task_id]
            if dsl == "vega-lite":
                status, result = HTTPStatus.OK, evaluate_vega_runtime(source)
            else:
                status, result = evaluate_runtime(source, f"{dsl}-playground-v1")
            result["check"] = check_task(task_id, result, source=source)
            return status, result
        finally:
            _compile_slots.release()
    if task_id == VEGA_TASK_ID:
        if not isinstance(source, str) or len(source) > MAX_SOURCE_CHARS:
            return HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "Invalid source or source too large."}, "check": {"passed": False}}
        if not _acquire_compile_slot():
            return _queue_busy()
        try:
            return HTTPStatus.OK, evaluate_vega(source)
        finally:
            _compile_slots.release()
    if task_id != TASK_ID:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "Unknown task."}, "check": {"passed": False}}
    status, result = compile_source(source)
    if status != HTTPStatus.TOO_MANY_REQUESTS:
        result["check"] = check_stockinette_answer(result)
    return status, result


def build_study_config(completion_url: str | None = None) -> dict[str, Any]:
    candidate = (completion_url if completion_url is not None else os.environ.get("PROLIFIC_COMPLETION_URL", "")).strip()
    parsed = urlparse(candidate)
    completion_codes = parse_qs(parsed.query).get("cc", [])
    valid_completion_url = (
        candidate
        if parsed.scheme == "https"
        and parsed.hostname == "app.prolific.com"
        and parsed.path.rstrip("/") == "/submissions/complete"
        and any(completion_codes)
        else None
    )
    return {
        "task_id": DSL_TASK_CATALOG["vega-lite"]["tasks"][0]["id"],
        "prolific": {
            "configured": valid_completion_url is not None,
            "completion_url": valid_completion_url,
        },
    }


class KnitScriptHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def end_headers(self) -> None:
        path = urlparse(self.path).path
        if path == "/idyll-preview.html":
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'; form-action 'none'; sandbox allow-scripts")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.send_header("Referrer-Policy", "no-referrer")
            return super().end_headers()
        is_embeddable_guide = path.startswith("/documentation/") or path in {"/tutorial.html", "/python-guide.html", "/python-tutorial.html", "/idyll-guide.html", "/idyll-tutorial.html", "/penrose-tutorial.html", "/vega-guide.html", "/vega-preview.html", "/dsl-guide.html"}
        self.send_header(
            "Content-Security-Policy",
            ("default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; " if path == "/vega-preview.html" else "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; ")
            + ("style-src-attr 'unsafe-inline'; " if path in {"/", "/index.html"} or path.strip("/") in DSL_TASK_CATALOG else "")
            + "connect-src 'self'; object-src 'none'; base-uri 'none'; "
            + ("frame-ancestors 'self'; form-action 'none'; sandbox allow-same-origin allow-scripts" if path == "/vega-preview.html" else "frame-ancestors 'self'; form-action 'none'; sandbox allow-same-origin" if is_embeddable_guide else "frame-ancestors 'none'; form-action 'self'"),
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN" if is_embeddable_guide else "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def _send_json(
        self,
        status: int,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _cookie_value(self) -> str | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        morsel = cookie.get(ADMIN_COOKIE_NAME)
        return morsel.value if morsel else None

    def _require_admin(self) -> bool:
        token = _admin_token()
        if token is None:
            self._send_json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"ok": False, "error": {"message": "Admin dashboard is not configured."}},
            )
            return False
        if not _valid_admin_cookie(self._cookie_value(), token):
            self._send_json(
                HTTPStatus.UNAUTHORIZED,
                {"ok": False, "error": {"message": "Admin login required."}},
            )
            return False
        return True

    def _annotation_local(self) -> bool:
        return self.server.server_address[0] in {"127.0.0.1", "::1"} and self.client_address[0] in {"127.0.0.1", "::1"} and not self.headers.get("X-Forwarded-For")

    def _annotation_read_path(self, path: str, query: str) -> bool:
        if path in {f"/api/admin/annotation-dataset/{name}" for name in ANNOTATION_DATASET_NAMES}:
            return True
        names = {"s4", "5f427", "691de", "67aa5", "65fda", "67658"}
        if path in {f"/api/admin/annotation-{kind}/{name}" for kind in ("dataset", "review") for name in names}:
            return True
        for name in names - {"s4"}:
            review = json.loads((ANNOTATION_DATA_DIR / f"{name}-review.json").read_text())
            prefix = f"/api/admin/sessions/{review['session']}"
            if path in {prefix, prefix + "/events"}:
                return True
            if path == prefix + "/file" and parse_qs(query).get("path") == ["code/source-initial.ks"]:
                return True
        return False

    def _admin_cookie_header(self, value: str, max_age: int) -> str:
        host = self.headers.get("Host", "").split(":", 1)[0].lower()
        forwarded_https = self.headers.get("X-Forwarded-Proto", "").split(",", 1)[0].strip() == "https"
        secure = bool(os.environ.get("RAILWAY_ENVIRONMENT")) or forwarded_https or host not in {
            "127.0.0.1",
            "localhost",
            "::1",
        }
        attributes = [
            f"{ADMIN_COOKIE_NAME}={value}",
            "Path=/",
            f"Max-Age={max_age}",
            "HttpOnly",
            "SameSite=Strict",
        ]
        if secure:
            attributes.append("Secure")
        return "; ".join(attributes)

    def _read_json_request(self) -> dict[str, Any] | None:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error": {"message": "Invalid request size."}})
            return None
        try:
            request = json.loads(self.rfile.read(content_length))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "Invalid JSON request."}})
            return None
        if not isinstance(request, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "JSON body must be an object."}})
            return None
        return request

    def translate_path(self, path: str) -> str:
        if urlparse(path).path.strip("/") in DSL_TASK_CATALOG:
            return str(STATIC_DIR / "index.html")
        return super().translate_path(path)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/task-catalog":
            self._send_json(HTTPStatus.OK, {"ok": True, "catalog": DSL_TASK_CATALOG})
            return
        if path == "/task-catalog.js":
            body = ("window.DSL_TASK_CATALOG = " + json.dumps(DSL_TASK_CATALOG) + ";\n").encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/sales-data.json":
            self._send_json(HTTPStatus.OK, SALES_DATA)
            return
        if path.startswith("/documentation/"):
            try:
                body = render_documentation(path.removeprefix("/documentation/"))
                status = HTTPStatus.OK
            except Exception:
                home = "/documentation/vega-lite/docs/" if path.startswith("/documentation/vega-lite/") else "/documentation/"
                body = (f'<html><head><link rel="stylesheet" href="/documentation.css"></head>'
                        f'<body><p>This page could not be loaded.</p><a href="">Retry</a> · '
                        f'<a href="{home}">Documentation home</a></body></html>').encode()
                status = HTTPStatus.BAD_GATEWAY
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "compiler": "knit-script", "version": "0.5.0"})
            return
        if path == "/api/study-config":
            self._send_json(HTTPStatus.OK, {"ok": True, **build_study_config()})
            return
        if path == "/admin" or path == "/admin/":
            self.path = "/admin.html"
            super().do_GET()
            return
        if path == "/reading-dashboard" or path == "/reading-dashboard/":
            self.path = "/reading-dashboard.html"
            super().do_GET()
            return
        if path == "/annotation" or path == "/annotation/":
            self.path = "/annotation.html"
            super().do_GET()
            return
        if path.startswith("/api/admin/"):
            if path == "/api/admin/annotation-config":
                self._send_json(HTTPStatus.OK, {"ok": True, "readOnly": not self._annotation_local()})
                return
            if not self._annotation_read_path(path, parsed.query) and not self._require_admin():
                return
            try:
                repository = get_admin_repository()
                if path in {f"/api/admin/annotation-dataset/{name}" for name in ANNOTATION_DATASET_NAMES}:
                    name = path.rsplit("/", 1)[1]
                    dataset = json.loads((ANNOTATION_DATA_DIR / f"{name}-units.json").read_text())
                    dataset["annotationRevision"] = hashlib.sha256(json.dumps({key: dataset.get(key, {}) for key in ("annotations", "ruleDecisions", "rawEventAnnotations")}, sort_keys=True).encode()).hexdigest()
                    self._send_json(HTTPStatus.OK, {"ok": True, "dataset": dataset})
                    return
                if path in {f"/api/admin/annotation-dataset/{name}" for name in ("5f427", "691de")}:
                    name = path.rsplit("/", 1)[1]
                    dataset = json.loads((ANNOTATION_DATA_DIR / f"{name}.json").read_text())
                    review = json.loads((ANNOTATION_DATA_DIR / f"{name}-review.json").read_text())
                    dataset.update(annotations=review["annotations"], ruleDecisions=review["ruleDecisions"], ruleReviewNotes=review["ruleReviewNotes"])
                    dataset["trace"]["dataNote"] += " " + review["limitations"]
                    for step in dataset["steps"]:
                        reason = review["reasons"].get(str(step["index"]))
                        if reason:
                            step["note"] += " Annotation evidence: " + reason
                    self._send_json(HTTPStatus.OK, {"ok": True, "dataset": dataset})
                    return
                if path in {f"/api/admin/annotation-review/{name}" for name in ("67aa5", "65fda", "5f427", "691de", "67658")}:
                    review_name = path.rsplit("/", 1)[1]
                    self._send_json(HTTPStatus.OK, json.loads((ANNOTATION_DATA_DIR / f"{review_name}-review.json").read_text()))
                    return
                if path == "/api/admin/annotation-dataset/s4":
                    dataset_path = ANNOTATION_DATA_DIR / "s4.json"
                    dataset = json.loads(dataset_path.read_text())
                    dataset["annotations"] = json.loads((ANNOTATION_DATA_DIR / "s4-review.json").read_text())
                    dataset.update(json.loads((ANNOTATION_DATA_DIR / "s4-rule-review.json").read_text()))
                    self._send_json(HTTPStatus.OK, {"ok": True, "dataset": dataset})
                    return
                if path == "/api/admin/sessions":
                    self._send_json(HTTPStatus.OK, {"ok": True, **repository.list_sessions()})
                    return
                prefix = "/api/admin/sessions/"
                if not path.startswith(prefix):
                    raise KeyError("Unknown admin endpoint")
                parts = path[len(prefix) :].split("/")
                session_id = parts[0]
                if self._annotation_local() and self._annotation_read_path(path, parsed.query) and not (repository.root / session_id / "manifest.json").is_file():
                    cache_dir = repository.root / ".annotation-cache"
                    request_path = path + ("?" + parsed.query if parsed.query else "")
                    cache_file = cache_dir / (hashlib.sha256(request_path.encode()).hexdigest() + ".json")
                    if cache_file.is_file():
                        payload = json.loads(cache_file.read_text())
                    else:
                        try:
                            with urlopen("https://crowdsource-code-platform-production.up.railway.app" + request_path, timeout=30) as response:
                                payload = json.load(response)
                        except (URLError, TimeoutError) as error:
                            raise ValueError("Deployment trace unavailable; retry when the connection recovers") from error
                        if not payload.get("ok"):
                            raise ValueError("Deployment trace data is unavailable")
                        cache_dir.mkdir(parents=True, exist_ok=True)
                        cache_file.write_text(json.dumps(payload), encoding="utf-8")
                    self._send_json(HTTPStatus.OK, payload)
                    return
                if len(parts) == 1:
                    self._send_json(HTTPStatus.OK, {"ok": True, **repository.get_session(session_id)})
                    return
                if len(parts) == 2 and parts[1] == "events":
                    query = parse_qs(parsed.query)
                    limit_text = query.get("limit", ["2000"])[0]
                    try:
                        limit = int(limit_text)
                    except ValueError as error:
                        raise ValueError("limit must be an integer") from error
                    events = repository.get_events(session_id, limit)
                    self._send_json(HTTPStatus.OK, {"ok": True, "events": events, "returned": len(events)})
                    return
                if len(parts) == 2 and parts[1] == "files":
                    query = parse_qs(parsed.query)
                    try:
                        limit = int(query.get("limit", ["500"])[0])
                        offset = int(query.get("offset", ["0"])[0])
                    except ValueError as error:
                        raise ValueError("limit and offset must be integers") from error
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, **repository.list_files(session_id, limit=limit, offset=offset)},
                    )
                    return
                if len(parts) == 2 and parts[1] == "file":
                    relative_paths = parse_qs(parsed.query).get("path", [])
                    if len(relative_paths) != 1:
                        raise ValueError("A file path is required")
                    self._send_json(HTTPStatus.OK, {"ok": True, **repository.read_file(session_id, relative_paths[0])})
                    return
                raise KeyError("Unknown admin endpoint")
            except ValueError as error:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": str(error)}})
            except KeyError as error:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": {"message": str(error)}})
            except OSError as error:
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": {"type": "StorageError", "message": str(error)}},
                )
            return
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        supported_paths = {
            "/api/progress",
            "/api/run",
            "/api/submit",
            "/api/sessions",
            "/api/events",
            "/api/sessions/end",
            "/api/admin/login",
            "/api/admin/logout",
            "/api/admin/annotation-save",
        }
        if path not in supported_paths:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": {"message": "Not found"}})
            return
        if path == "/api/admin/logout":
            self._send_json(
                HTTPStatus.OK,
                {"ok": True},
                {"Set-Cookie": self._admin_cookie_header("", 0)},
            )
            return
        request = self._read_json_request()
        if request is None:
            return

        try:
            if path == "/api/admin/annotation-save":
                origin = self.headers.get("Origin")
                host = self.headers.get("Host", "")
                if not self._annotation_local() or urlparse(f"http://{host}").hostname not in {"localhost", "127.0.0.1", "::1"} or (origin and origin != f"http://{host}") or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": {"message": "Dataset saving is only available locally."}})
                    return
                name = request.get("trace")
                if not isinstance(name, str) or name not in ANNOTATION_DATASET_NAMES:
                    raise ValueError("Unknown annotation trace")
                target = ANNOTATION_DATA_DIR / f"{name}-units.json"
                dataset = json.loads(target.read_text())
                if request.get("traceId") != dataset["trace"]["id"] or request.get("granularity") != dataset["granularity"]:
                    raise ValueError("Dataset identity or granularity mismatch")
                codes = {code["id"] for group in dataset["codebook"] for code in group["codes"]}
                def validate_labels(value: Any, count: int) -> dict[str, list[str]]:
                    if not isinstance(value, dict):
                        raise ValueError("Labels must be an object")
                    for index, labels in value.items():
                        if not index.isdigit() or not 0 <= int(index) < count or not isinstance(labels, list) or any(not isinstance(code, str) or code not in codes for code in labels):
                            raise ValueError("Invalid annotation labels")
                    return value
                annotations = validate_labels(request.get("annotations"), len(dataset["steps"]))
                raw_labels = validate_labels(request.get("rawEventAnnotations", {}), len(dataset["rawSteps"]))
                decisions = request.get("ruleDecisions", {})
                if not isinstance(decisions, dict) or any(not isinstance(value, str) or value not in {"confirmed", "rejected", "uncertain"} for value in decisions.values()):
                    raise ValueError("Invalid rule decisions")
                backup_dir = ANNOTATION_DATA_DIR / ".backups"
                backup_dir.mkdir(exist_ok=True)
                backup = backup_dir / f"{name}-{uuid.uuid4().hex}.json"
                backup.write_bytes(target.read_bytes())
                dataset.update(annotations=annotations, rawEventAnnotations=raw_labels, ruleDecisions=decisions)
                with tempfile.NamedTemporaryFile(mode="w", dir=ANNOTATION_DATA_DIR, suffix=".tmp", delete=False) as saved:
                    json.dump(dataset, saved, ensure_ascii=False)
                    saved.write("\n")
                    temporary_path = saved.name
                os.replace(temporary_path, target)
                self._send_json(HTTPStatus.OK, {"ok": True, "saved": f"annotation_data/{name}-units.json", "backup": str(backup.relative_to(ANNOTATION_DATA_DIR))})
                return
            if path == "/api/admin/login":
                configured_token = _admin_token()
                supplied_token = request.get("token")
                if configured_token is None:
                    self._send_json(
                        HTTPStatus.SERVICE_UNAVAILABLE,
                        {"ok": False, "error": {"message": "Admin dashboard is not configured."}},
                    )
                    return
                if not isinstance(supplied_token, str) or not hmac.compare_digest(supplied_token, configured_token):
                    self._send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"ok": False, "error": {"message": "Invalid admin key."}},
                    )
                    return
                cookie_value = _admin_cookie_value(configured_token)
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True},
                    {"Set-Cookie": self._admin_cookie_header(cookie_value, ADMIN_SESSION_SECONDS)},
                )
                return

            if path == "/api/progress":
                progress = task_progress(get_trace_store(), request.get("participant_id"), request.get("dsl"), request.get("recruitment"))
                response = {"ok": True, "progress": progress}
                if progress["completed"]:
                    response["completion_url"] = build_study_config()["prolific"]["completion_url"]
                self._send_json(HTTPStatus.OK, response)
                return

            if path == "/api/sessions":
                validate_task_dsl(request.get("task_id", "playground"), request.get("dsl"))
                if request.get("task_id") in TASK_DSL:
                    progress = assert_task_unlocked(get_trace_store(), request.get("participant_id"), request["task_id"], request.get("recruitment"))
                    if next(task for task in progress["tasks"] if task["id"] == request["task_id"])["completed"]:
                        raise ValueError("This task is already completed")
                manifest = get_trace_store().create_session(
                    participant_id=request.get("participant_id"),
                    task_id=request.get("task_id", "playground"),
                    client=request.get("client"),
                    initial_source=request.get("initial_source"),
                    recruitment=request.get("recruitment"),
                )
                self._send_json(HTTPStatus.CREATED, {"ok": True, "session": manifest})
                return

            if path == "/api/events":
                batch = get_trace_store().append_event_batch(
                    session_id=request.get("session_id"),
                    batch_id=request.get("batch_id"),
                    events=request.get("events"),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **batch})
                return

            if path == "/api/sessions/end":
                saved_manifest = get_trace_store()._read_manifest(request.get("session_id"))
                if saved_manifest["task_id"] in TASK_DSL:
                    final_hash = "sha256:" + hashlib.sha256(request.get("final_source", "").encode("utf-8")).hexdigest() if isinstance(request.get("final_source", ""), str) else None
                    accepted_id = saved_manifest.get("passed_submission_id")
                    if not accepted_id:
                        raise ValueError("Pass and submit the current task before completing its session")
                    if accepted_id:
                        accepted = json.loads((get_trace_store()._session_dir(request["session_id"]) / "submissions" / f"{accepted_id}.json").read_text())
                        if accepted["code_state_id"] != final_hash:
                            raise ValueError("Final source must match the accepted submission")
                    if saved_manifest["status"] == "completed" and saved_manifest.get("final_code_state_id") != final_hash:
                        raise ValueError("A completed task cannot be changed")
                event_batches = request.get("event_batches")
                if event_batches is not None:
                    if not isinstance(event_batches, list):
                        raise ValueError("event_batches must be an array")
                    for batch in event_batches:
                        if not isinstance(batch, dict):
                            raise ValueError("Every event batch must be an object")
                        get_trace_store().append_event_batch(
                            session_id=request.get("session_id"),
                            batch_id=batch.get("batch_id"),
                            events=batch.get("events"),
                        )
                else:
                    events = request.get("events")
                    if events:
                        get_trace_store().append_event_batch(
                            session_id=request.get("session_id"),
                            batch_id=request.get("batch_id"),
                            events=events,
                        )
                manifest = get_trace_store().end_session(
                    request.get("session_id"), request.get("final_source", ""),
                    expected_submission_id=saved_manifest.get("passed_submission_id") if saved_manifest["task_id"] in TASK_DSL else None,
                )
                response = {"ok": True, "session": manifest}
                if manifest["task_id"] in TASK_DSL:
                    progress = task_progress(get_trace_store(), manifest["participant_id"], TASK_DSL[manifest["task_id"]], manifest.get("recruitment"))
                    response["progress"] = progress
                    if progress["completed"]:
                        response["completion_url"] = build_study_config()["prolific"]["completion_url"]
                self._send_json(HTTPStatus.OK, response)
                return

            source = request.get("source")
            session_id = request.get("session_id")
            is_submission = path == "/api/submit"
            if is_submission and not isinstance(session_id, str):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": {"message": "A study session is required before submitting."}},
                )
                return
            if is_submission and not isinstance(source, str):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": {"message": "source must be a string"}},
                )
                return
            requested_at = utc_now()
            execution_id = str(uuid.uuid4())
            task_id = request.get("task_id", TASK_ID)
            validate_task_dsl(task_id, request.get("dsl"))
            if is_submission and task_id in RUNTIME_TASKS:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": "This language currently supports Run only; study task checks are not configured."}})
                return
            if task_id in TASK_DSL and not isinstance(session_id, str):
                raise ValueError("A study session is required for this task")
            if session_id:
                manifest = get_trace_store()._read_manifest(session_id)
                if (task_id in TASK_DSL or manifest["task_id"] in {*LEGACY_TASK_DSL, *TASK_DSL}) and manifest["task_id"] != task_id:
                    raise ValueError("Task does not match the study session")
                if task_id in TASK_DSL:
                    assert_task_unlocked(get_trace_store(), manifest["participant_id"], task_id, manifest.get("recruitment"))
                    if manifest["status"] == "completed":
                        source_hash = "sha256:" + hashlib.sha256(source.encode("utf-8")).hexdigest() if isinstance(source, str) else None
                        if is_submission and source_hash == manifest.get("final_code_state_id") and manifest.get("passed_submission_id"):
                            session_dir = get_trace_store()._session_dir(session_id)
                            accepted = json.loads((session_dir / "submissions" / f"{manifest['passed_submission_id']}.json").read_text())
                            execution = json.loads((session_dir / "executions" / accepted["execution_id"] / "result.json").read_text())
                            replay = {**execution["compiler_result"], "trace_saved": True, "execution_id": accepted["execution_id"], "code_state_id": accepted["code_state_id"], "submission": accepted}
                            self._send_json(HTTPStatus.OK, replay)
                            return
                        raise ValueError("This task session is completed and cannot be changed")
            status, result = evaluate_source(source, task_id) if task_id != TASK_ID else evaluate_source(source)
            if status != HTTPStatus.OK and "check" not in result:
                self._send_json(status, result)
                return
            stored = None
            if session_id and isinstance(source, str):
                try:
                    stored = get_trace_store().record_execution(
                        session_id=session_id,
                        source=source,
                        result=result,
                        requested_at=requested_at,
                        execution_id=execution_id,
                    )
                except (KeyError, OSError, ValueError) as storage_error:
                    result["trace_saved"] = False
                    result["trace_error"] = {
                        "type": type(storage_error).__name__,
                        "message": str(storage_error),
                    }
                else:
                    result["trace_saved"] = True
                    result["execution_id"] = stored["execution_id"]
                    result["code_state_id"] = stored["code_state_id"]
            if is_submission:
                if stored is None:
                    self._send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        {"ok": False, "error": {"type": "StorageError", "message": "The submission could not be saved."}},
                    )
                    return
                submission = get_trace_store().record_submission(
                    session_id=session_id,
                    source=source,
                    check=result["check"],
                    execution_id=stored["execution_id"],
                )
                result["submission"] = {
                    "submission_id": submission["submission_id"],
                    "passed": submission["passed"],
                    "submitted_at": submission["submitted_at"],
                }
                if submission["passed"] and task_id not in TASK_DSL:
                    result["completion_url"] = build_study_config()["prolific"]["completion_url"]
            self._send_json(status, result)
        except SessionConflict as error:
            self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": {"message": str(error)}})
        except ValueError as error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"message": str(error)}})
        except KeyError as error:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": {"message": str(error)}})
        except OSError as error:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": False, "error": {"type": "StorageError", "message": f"Could not save trace data: {error}"}},
            )

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[web] {self.address_string()} — {format % args}")


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), KnitScriptHandler)
    print(f"CrowdCode is running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping CrowdCode.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
