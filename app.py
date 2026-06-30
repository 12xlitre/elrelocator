#!/usr/bin/env python3
import json
import logging
import os
import re
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, quote, urlencode, urlparse, urlunparse

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

from generate_document import DEFAULT_ENTITY_TYPE_ID, DOCUMENTS, generate_document


APP_ROOT = Path(__file__).resolve().parent


def load_env_file(path):
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key:
            os.environ.setdefault(key, value)


load_env_file(APP_ROOT / ".env")

HOST = os.environ.get("GENERATOR_HOST", "127.0.0.1")
PORT = int(os.environ.get("GENERATOR_PORT", "8080"))
OUTPUT_DIR = Path(os.environ.get("GENERATOR_OUTPUT_DIR", "generated"))
TOKEN_PARAM_NAMES = ("token", "key", "secret", "secretKey", "generatorToken")
SECRET_QUERY_KEYS = {name.lower() for name in TOKEN_PARAM_NAMES}
INSECURE_TOKENS = {
    "change-me",
    "change-me-long-random-token",
    "replace-with-generated-secret-key",
}

logging.basicConfig(
    level=os.environ.get("GENERATOR_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("document-generator")


def json_response(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def get_auth_token(handler):
    auth = handler.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth.removeprefix("Bearer ").strip()
    return handler.headers.get("X-Generator-Token", "").strip()


def configured_token():
    token = os.environ.get("GENERATOR_API_TOKEN", "").strip()
    if not token:
        raise RuntimeError("GENERATOR_API_TOKEN is not configured")
    if token in INSECURE_TOKENS:
        raise RuntimeError("GENERATOR_API_TOKEN must be changed from the example value")
    return token


def first_value(params, key, default=None):
    value = params.get(key, default)
    if isinstance(value, list):
        return value[0] if value else default
    return value


def query_auth_token(params):
    for key in TOKEN_PARAM_NAMES:
        value = first_value(params or {}, key, "")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def require_auth(handler, params=None):
    try:
        expected = configured_token()
    except RuntimeError as exc:
        json_response(handler, 500, {"ok": False, "error": str(exc)})
        return False
    if get_auth_token(handler) != expected and query_auth_token(params) != expected:
        json_response(handler, 401, {"ok": False, "error": "Unauthorized"})
        return False
    return True


def public_base_url(handler=None):
    configured_url = os.environ.get("GENERATOR_PUBLIC_URL", "").strip()
    if configured_url:
        return configured_url.rstrip("/")
    if handler:
        proto = handler.headers.get("X-Forwarded-Proto", "").split(",")[0].strip()
        if not proto:
            proto = "https" if handler.headers.get("X-Forwarded-Ssl", "").lower() == "on" else "http"
        host = handler.headers.get("X-Forwarded-Host", "").split(",")[0].strip()
        if not host:
            host = handler.headers.get("Host", f"{HOST}:{PORT}")
        return f"{proto}://{host}".rstrip("/")
    return f"http://{HOST}:{PORT}".rstrip("/")


def build_handler_url(base_url, token, doc_type=None):
    query_parts = [
        f"token={quote(token, safe='')}",
        "itemId={{ID}}",
    ]
    if doc_type:
        query_parts.append(f"docType={quote(doc_type, safe='')}")
    return f"{base_url.rstrip('/')}/generate?{'&'.join(query_parts)}"


def redacted_path(path):
    parsed = urlparse(path)
    if not parsed.query:
        return path
    redacted = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        redacted.append((key, "***" if key.lower() in SECRET_QUERY_KEYS else value))
    return urlunparse(parsed._replace(query=urlencode(redacted, safe="*")))


def read_body_params(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    if length <= 0:
        return {}
    if length > 1024 * 1024:
        raise ValueError("Request body is too large")
    raw = handler.rfile.read(length)
    content_type = handler.headers.get("Content-Type", "")
    text = raw.decode("utf-8")
    if "application/json" in content_type:
        return json.loads(text)
    if "application/x-www-form-urlencoded" in content_type:
        return {key: first_value({key: value}, key) for key, value in parse_qs(text).items()}
    return {}


def parse_bool(value, default):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def parse_item_id(value):
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    match = re.search(r"_(\d+)$", text)
    if match:
        return int(match.group(1))
    match = re.search(r"(\d+)$", text)
    if match:
        return int(match.group(1))
    raise ValueError(f"Cannot parse itemId: {text}")


class GeneratorHandler(BaseHTTPRequestHandler):
    server_version = "BitrixDocumentGenerator/0.1"

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            json_response(
                self,
                200,
                {
                    "ok": True,
                    "service": "bitrix-document-generator",
                    "implementedDocuments": sorted(DOCUMENTS),
                },
            )
            return
        if parsed.path == "/handler-url":
            self.handle_handler_url(parsed)
            return
        if parsed.path == "/generate":
            self.handle_generate(parsed)
            return
        json_response(self, 404, {"ok": False, "error": "Not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/generate":
            json_response(self, 404, {"ok": False, "error": "Not found"})
            return
        self.handle_generate(parsed)

    def handle_handler_url(self, parsed):
        query_params = {key: first_value({key: value}, key) for key, value in parse_qs(parsed.query).items()}
        if not require_auth(self, query_params):
            return

        try:
            token = configured_token()
            doc_type = query_params.get("docType") or None
            handler_url = build_handler_url(public_base_url(self), token, doc_type=doc_type)
            json_response(
                self,
                200,
                {
                    "ok": True,
                    "handlerUrl": handler_url,
                    "bitrixHandlerMethod": "GET or POST",
                    "itemIdPlaceholder": "{{ID}}",
                    "documentType": doc_type or "from UF_CRM_8_DOC_TYPE",
                    "implementedDocuments": sorted(DOCUMENTS),
                },
            )
        except RuntimeError as exc:
            json_response(self, 500, {"ok": False, "error": str(exc)})

    def handle_generate(self, parsed):
        query_params = {key: first_value({key: value}, key) for key, value in parse_qs(parsed.query).items()}
        if not require_auth(self, query_params):
            return

        try:
            body_params = read_body_params(self) if self.command == "POST" else {}
            payload = {**body_params, **query_params}
            item_id = parse_item_id(payload["itemId"])
            doc_type = payload.get("docType") or None
            attach_timeline = parse_bool(payload.get("attachTimeline"), True)

            webhook_url = os.environ.get("B24_WEBHOOK_URL", "").strip()
            if not webhook_url:
                raise RuntimeError("B24_WEBHOOK_URL is not configured")
            entity_type_id = int(os.environ.get("B24_DOCUMENT_ENTITY_TYPE_ID", DEFAULT_ENTITY_TYPE_ID))

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            output = OUTPUT_DIR / f"item_{item_id}_{timestamp}.pdf"
            output_path, comment_id, resolved_type = generate_document(
                webhook_url=webhook_url,
                entity_type_id=entity_type_id,
                item_id=item_id,
                doc_type=doc_type,
                output=output,
                attach_timeline=attach_timeline,
            )
            logger.info(
                "generated document item_id=%s doc_type=%s output=%s timeline_comment_id=%s",
                item_id,
                resolved_type,
                output_path,
                comment_id,
            )
            json_response(
                self,
                200,
                {
                    "ok": True,
                    "itemId": item_id,
                    "entityTypeId": entity_type_id,
                    "documentType": resolved_type,
                    "timelineCommentId": comment_id,
                    "output": str(output_path),
                },
            )
        except KeyError as exc:
            json_response(self, 400, {"ok": False, "error": f"Missing required field: {exc.args[0]}"})
        except ValueError as exc:
            json_response(self, 400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            logger.exception("generation failed")
            json_response(self, 500, {"ok": False, "error": str(exc)})

    def log_message(self, format, *args):
        message = format % args
        request_line = f"{self.command} {redacted_path(self.path)} {self.request_version}"
        message = re.sub(r'"[^"]+"', f'"{request_line}"', message, count=1)
        logger.info("%s - %s", self.address_string(), message)


def main():
    if "--print-handler-url" in sys.argv:
        print(build_handler_url(public_base_url(), configured_token()))
        return

    server = ThreadingHTTPServer((HOST, PORT), GeneratorHandler)
    logger.info("starting document generator on http://%s:%s", HOST, PORT)
    if os.environ.get("GENERATOR_PUBLIC_URL", "").strip():
        logger.info("public generator URL is %s", public_base_url())
        logger.info("fetch the Bitrix handler URL from %s/handler-url?token=***", public_base_url())
    server.serve_forever()


if __name__ == "__main__":
    main()
