import hashlib
import hmac
import json
import os
import re
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, parse_qsl, urlparse


DEFAULT_WEBAPP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "webapp")


def normalize_phone(value):
    return re.sub(r"\D", "", str(value or ""))


def mask_phone(value):
    digits = normalize_phone(value)
    if not digits:
        return ""
    if len(digits) <= 4:
        return digits
    if len(digits) < 8:
        return digits[:2] + "****" + digits[-2:]
    return digits[:2] + ("*" * (len(digits) - 5)) + digits[-3:]


def sanitize_text(value):
    text = str(value or "")
    return "".join(ch for ch in text if ch in "\n\t\r" or ord(ch) >= 32)


def load_activity_logs(path):
    if not path or not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _record_date(timestamp):
    timestamp = str(timestamp or "").strip()
    if not timestamp:
        return None
    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).date()
    except Exception:
        try:
            return datetime.strptime(timestamp[:10], "%Y-%m-%d").date()
        except Exception:
            return None


def build_otp_records(logs, get_country_info_fn=None, detect_service_fn=None):
    records = []
    for log in logs or []:
        if not isinstance(log, dict):
            continue
        if str(log.get("action", "")).upper() != "OTP_RECEIVED":
            continue
        details = log.get("details") if isinstance(log.get("details"), dict) else {}
        number_digits = normalize_phone(details.get("number") or details.get("phone") or "")
        code = str(details.get("otp") or details.get("otp_code") or details.get("code") or "").strip()
        if not number_digits or not code:
            continue
        message = sanitize_text(details.get("sms") or details.get("message") or details.get("text") or "")
        service = str(details.get("service") or "").strip()
        if not service and detect_service_fn:
            try:
                service = detect_service_fn(message) or "SMS"
            except Exception:
                service = "SMS"
        service = service.upper()
        if service in ("SMS SERVICE", "UNKNOWN", ""):
            service = "SMS"
        country = str(details.get("country_name") or "").strip()
        if not country and get_country_info_fn:
            try:
                _flag, name = get_country_info_fn(number_digits)
                country = name if name and name != "Unknown" else "Unknown"
            except Exception:
                country = "Unknown"
        if not country:
            country = "Unknown"
        records.append({
            "number": number_digits,
            "masked_number": mask_phone(number_digits),
            "service": service,
            "country": country,
            "code": code,
            "message": message,
            "timestamp": str(log.get("timestamp") or "").strip(),
        })
    records.sort(key=lambda item: item["timestamp"], reverse=True)
    return records


def verify_telegram_init_data(init_data, bot_token):
    if not init_data or not bot_token:
        return False
    try:
        pairs = dict(parse_qsl(str(init_data), keep_blank_values=True))
        received_hash = pairs.pop("hash", "")
        if not received_hash:
            return False
        data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
        secret_key = hmac.new(b"WebAppData", str(bot_token).encode("utf-8"), hashlib.sha256).digest()
        calculated = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(calculated, received_hash)
    except Exception:
        return False


class RateLimiter:
    def __init__(self, limit=30, window=60):
        self.limit = limit
        self.window = window
        self._events = {}
        self._lock = threading.Lock()

    def allow(self, key):
        now = time.monotonic()
        cutoff = now - self.window
        with self._lock:
            events = [stamp for stamp in self._events.get(key, []) if stamp > cutoff]
            if len(events) >= self.limit:
                self._events[key] = events
                return False
            events.append(now)
            self._events[key] = events
            if len(self._events) > 2000:
                stale_keys = [k for k, v in self._events.items() if not v or v[-1] <= cutoff]
                for stale in stale_keys:
                    self._events.pop(stale, None)
            return True


def _json_safe_records(records, include_timestamp=True):
    items = []
    for record in records:
        item = {
            "service": record["service"],
            "country": record["country"],
            "masked_number": record["masked_number"],
            "code": record["code"],
            "message": record["message"],
        }
        if include_timestamp:
            item["timestamp"] = record["timestamp"]
        items.append(item)
    return items


def make_handler(config):
    activity_logs_file = config.get("activity_logs_file", "")
    get_country_info_fn = config.get("get_country_info_fn")
    detect_service_fn = config.get("detect_service_fn")
    now_fn = config.get("now_fn") or datetime.now
    webapp_dir = config.get("webapp_dir") or DEFAULT_WEBAPP_DIR
    verify_init_data = bool(config.get("verify_init_data"))
    bot_token = str(config.get("bot_token") or "")
    brand_name = str(config.get("brand_name") or "PIPS OTP Bot")
    brand_subtitle = str(config.get("brand_subtitle") or "Fast OTP lookup & live codes")
    telegram_url = str(config.get("telegram_url") or "https://t.me/Poriot_ke")
    rate_limiter = RateLimiter(limit=int(config.get("codes_rate_limit", 30)), window=60)

    class CodeboxHandler(BaseHTTPRequestHandler):
        server_version = "PIPSCodebox/1.0"

        def log_message(self, fmt, *args):
            return

        def _common_headers(self, api=False):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Telegram-Init-Data")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            if api:
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            else:
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self' https://telegram.org; "
                    "script-src 'self' 'unsafe-inline' https://telegram.org; "
                    "style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data: https:; "
                    "connect-src 'self'; base-uri 'none'; form-action 'none'; "
                    "frame-ancestors 'self' https://web.telegram.org https://*.telegram.org",
                )

        def _send_json(self, status, payload, extra_headers=None):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self._common_headers(api=True)
                for key, value in (extra_headers or {}).items():
                    self.send_header(key, str(value))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _send_html(self, status, html_text):
            body = html_text.encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self._common_headers(api=False)
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _client_key(self):
            forwarded = self.headers.get("X-Forwarded-For", "")
            if forwarded:
                return forwarded.split(",")[0].strip()
            return self.client_address[0] if self.client_address else "unknown"

        def _is_authorized(self, query):
            if not verify_init_data:
                return True
            init_data = self.headers.get("X-Telegram-Init-Data", "")
            if not init_data:
                init_data = (query.get("init_data") or [""])[0]
            return verify_telegram_init_data(init_data, bot_token)

        def _serve_index(self):
            index_path = os.path.join(webapp_dir, "index.html")
            if not os.path.exists(index_path):
                self._send_json(500, {"error": "Web app frontend not found"})
                return
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    template = handle.read()
            except Exception as exc:
                self._send_json(500, {"error": f"Unable to read frontend: {exc}"})
                return
            escaped_name = html_escape(brand_name)
            escaped_subtitle = html_escape(brand_subtitle)
            escaped_url = html_escape(telegram_url, quote=True)
            page = (
                template.replace("{{BRAND_NAME}}", escaped_name)
                .replace("{{BRAND_SUBTITLE}}", escaped_subtitle)
                .replace("{{TELEGRAM_URL}}", escaped_url)
            )
            self._send_html(200, page)

        def do_OPTIONS(self):
            self.send_response(204)
            self._common_headers(api=True)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = parse_qs(parsed.query)

            if path in ("/", "/webapp", "/index.html"):
                self._serve_index()
                return
            if path == "/health":
                self._send_json(200, {"ok": True, "service": "codebox"})
                return
            if not self._is_authorized(query):
                self._send_json(401, {"error": "Invalid Telegram initData"})
                return

            if path == "/api/feed":
                try:
                    limit = int((query.get("limit") or ["30"])[0])
                except ValueError:
                    limit = 30
                limit = max(1, min(limit, 100))
                records = build_otp_records(
                    load_activity_logs(activity_logs_file),
                    get_country_info_fn=get_country_info_fn,
                    detect_service_fn=detect_service_fn,
                )
                today = now_fn().date()
                today_count = sum(1 for record in records if _record_date(record["timestamp"]) == today)
                items = _json_safe_records(records[:limit])
                self._send_json(200, {"today_count": today_count, "items": items})
                return

            if path == "/api/codes":
                client_key = self._client_key()
                if not rate_limiter.allow(client_key):
                    self._send_json(429, {"error": "Too many requests. Please wait a moment."}, {"Retry-After": "60"})
                    return
                number = normalize_phone((query.get("number") or [""])[0])
                if not number:
                    self._send_json(200, [])
                    return
                records = build_otp_records(
                    load_activity_logs(activity_logs_file),
                    get_country_info_fn=get_country_info_fn,
                    detect_service_fn=detect_service_fn,
                )
                matches = [record for record in records if record["number"] == number]
                self._send_json(200, _json_safe_records(matches))
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self):
            self._send_json(405, {"error": "Method not allowed"})

    return CodeboxHandler


def html_escape(value, quote=True):
    text = str(value or "")
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if quote:
        text = text.replace('"', "&quot;").replace("'", "&#x27;")
    return text


def start_webapp_server(
    port=8080,
    activity_logs_file="",
    get_country_info_fn=None,
    detect_service_fn=None,
    now_fn=None,
    verify_init_data=False,
    bot_token="",
    brand_name="PIPS OTP Bot",
    brand_subtitle="Fast OTP lookup & live codes",
    telegram_url="https://t.me/Poriot_ke",
    webapp_dir=None,
    host="0.0.0.0",
):
    config = {
        "activity_logs_file": activity_logs_file,
        "get_country_info_fn": get_country_info_fn,
        "detect_service_fn": detect_service_fn,
        "now_fn": now_fn,
        "verify_init_data": verify_init_data,
        "bot_token": bot_token,
        "brand_name": brand_name,
        "brand_subtitle": brand_subtitle,
        "telegram_url": telegram_url,
        "webapp_dir": webapp_dir or DEFAULT_WEBAPP_DIR,
    }
    handler = make_handler(config)
    server = ThreadingHTTPServer((host, int(port)), handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, name="codebox-webapp", daemon=True)
    thread.start()
    return server
