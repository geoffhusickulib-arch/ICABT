#!/usr/bin/env python3
import http.server
import socketserver
import json
import urllib.parse
import webbrowser
import os
import sys
import threading
import base64
import time
import datetime
import ssl
from concurrent.futures import ThreadPoolExecutor

# Ensure macOS Python environments without root certs do not fail on HTTPS requests
try:
    if hasattr(ssl, '_create_unverified_context'):
        ssl._create_default_https_context = ssl._create_unverified_context
except Exception:
    pass

import os
import sys
import json
import http.server
import socketserver
import urllib.parse
import urllib.request
import base64
import time
import datetime
import importlib
import folio_api
import discipline_analyzer
import worldcat_comparator
import title_vi_generator
import budget_engine
import eresources_engine
from config import load_config, save_config, parse_curl_snippet
import zotero_export
from zotero_export import (
    generate_ris,
    generate_csv,
    generate_count_csv,
    generate_disciplinary_csv,
    generate_locate_xlsx,
)

_RELOAD_LOCK = threading.Lock()
_MODULE_MTIMES = {}

_CANCEL_LOCK = threading.Lock()
_ACTIVE_CANCEL_EVENTS = {}


def register_cancel_event(request_id):
    ev = threading.Event()
    if request_id:
        with _CANCEL_LOCK:
            _ACTIVE_CANCEL_EVENTS[request_id] = ev
    return ev


def unregister_cancel_event(request_id):
    if request_id:
        with _CANCEL_LOCK:
            _ACTIVE_CANCEL_EVENTS.pop(request_id, None)


def trigger_cancel(request_id=None):
    with _CANCEL_LOCK:
        if request_id:
            ev = _ACTIVE_CANCEL_EVENTS.get(request_id)
            if ev:
                ev.set()
                return 1
            return 0
        count = 0
        for ev in _ACTIVE_CANCEL_EVENTS.values():
            ev.set()
            count += 1
        return count


def get_folio_client(cancel_event=None):
    global folio_api, discipline_analyzer, worldcat_comparator, title_vi_generator, zotero_export
    with _RELOAD_LOCK:
        for mod in (folio_api, discipline_analyzer, worldcat_comparator, title_vi_generator, zotero_export):
            try:
                src = getattr(mod, "__file__", None)
                if src and os.path.exists(src):
                    mt = os.path.getmtime(src)
                    prev = _MODULE_MTIMES.get(src)
                    if prev is None:
                        _MODULE_MTIMES[src] = mt
                    elif mt != prev:
                        importlib.reload(mod)
                        _MODULE_MTIMES[src] = mt
            except Exception:
                pass
    cfg = load_config()
    return folio_api.FolioClient(
        cfg.get("api_base_url"),
        cfg.get("tenant_id"),
        cfg.get("auth_token"),
        locate_base_url=cfg.get("locate_base_url", "https://ku.locate.ebsco.com"),
        institution_symbol=cfg.get("institution_symbol", "KKU"),
        cancel_event=cancel_event,
    )

def make_content_disposition(filename, disposition_type="attachment"):
    clean = (
        str(filename)
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2012", "-")
        .replace("\u2015", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    safe_ascii = clean.encode("ascii", "replace").decode("ascii").replace("?", "_").replace('"', '')
    if not safe_ascii:
        safe_ascii = "export.csv"
    encoded_utf8 = urllib.parse.quote(clean.encode("utf-8"))
    return f'{disposition_type}; filename="{safe_ascii}"; filename*=UTF-8\'\'{encoded_utf8}'

PORT = 8765
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_VERSION = "ICABT 1.2 (2026-12-15 15:20)"
BUILD_TIMESTAMP = "ICABT 1.2 — 2026-12-15 15:20 CST"

def get_token_expiry(token: str) -> dict:
    if not token or len(token) < 20:
        return {"has_token": False, "is_expired": True, "formatted": "No Token", "remaining_seconds": 0}
    try:
        parts = token.split(".")
        if len(parts) >= 2:
            payload = parts[1]
            payload += "=" * (-len(payload) % 4)
            data = json.loads(base64.urlsafe_b64decode(payload))
            if data.get("typ") == "Refresh":
                return {
                    "has_token": False,
                    "is_expired": True,
                    "is_refresh_token": True,
                    "formatted": "Refresh Token (Need Access Token)",
                    "remaining_seconds": 0
                }
            exp = data.get("exp")
            if exp:
                now = time.time()
                remaining = int(exp - now)
                is_expired = remaining <= 0
                is_warning = (0 < remaining <= 600)  # 10 minutes or less
                
                exp_dt = datetime.datetime.fromtimestamp(exp)
                exp_time_str = exp_dt.strftime("%I:%M:%S %p").lstrip("0")
                if is_expired:
                    formatted = f"Expired at {exp_time_str}"
                elif remaining < 60:
                    formatted = f"{remaining}s left"
                elif remaining < 3600:
                    mins = remaining // 60
                    formatted = f"{mins}m left"
                else:
                    hours = remaining // 3600
                    mins = (remaining % 3600) // 60
                    formatted = f"{hours}h {mins}m left"

                return {
                    "has_token": True,
                    "exp": exp,
                    "exp_time": exp_time_str,
                    "remaining_seconds": max(0, remaining),
                    "is_expired": is_expired,
                    "is_warning": is_warning,
                    "formatted": formatted,
                    "username": data.get("sub") or data.get("username") or ""
                }
    except Exception:
        pass
    
    return {
        "has_token": True,
        "exp": None,
        "remaining_seconds": None,
        "is_expired": False,
        "is_warning": False,
        "formatted": "Active"
    }

class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

class ICATHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Keep terminal log clean
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, x-okapi-token, x-okapi-tenant, *")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            index_path = os.path.join(BASE_DIR, "index.html")
            if os.path.exists(index_path):
                with open(index_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
                self.send_header("Pragma", "no-cache")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404, "index.html not found")
            return

        elif path == "/budget_tab.js":
            js_path = os.path.join(BASE_DIR, "budget_tab.js")
            if os.path.exists(js_path):
                with open(js_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404, "budget_tab.js not found")
            return

        elif path == "/eresources_tab.js":
            js_path = os.path.join(BASE_DIR, "eresources_tab.js")
            if os.path.exists(js_path):
                with open(js_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404, "eresources_tab.js not found")
            return

        elif path == "/api/eresources/data":
            try:
                self._send_json(eresources_engine.get_eresources_payload())
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        elif path == "/api/eresources/status":
            self._send_json(eresources_engine.get_job_status())
            return

        elif path.startswith("/api/eresources/package/") and path.endswith("/titles"):
            pkg_id = urllib.parse.unquote(path[len("/api/eresources/package/"):-len("/titles")].strip("/"))
            qs = urllib.parse.parse_qs(parsed.query)
            page = int((qs.get("page") or ["1"])[0])
            count = int((qs.get("count") or ["100"])[0])
            q = (qs.get("q") or [""])[0]
            res = eresources_engine.fetch_package_titles(pkg_id, page=page, count=count, q=q)
            st = 200 if res.get("status") == 200 else (res.get("status") if isinstance(res.get("status"), int) and 400 <= res.get("status") < 600 else 500)
            self._send_json(res, status=st)
            return

        elif path.startswith("/api/eresources/export/"):
            kind = path.split("/api/eresources/export/", 1)[1].strip("/").lower()
            try:
                fpath, fname, mime = eresources_engine.get_export_file(kind, include_date=True)
                if not fpath or not os.path.exists(fpath):
                    self._send_json({"error": f"Unknown export format: '{kind}'"}, status=404)
                    return
                with open(fpath, "rb") as f:
                    data_bytes = f.read()
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Disposition", make_content_disposition(fname, "attachment"))
                self.send_header("Content-Length", str(len(data_bytes)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data_bytes)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        elif path == "/api/budget/data":
            try:
                self._send_json(budget_engine.get_budget_payload())
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        elif path == "/api/budget/status":
            self._send_json(budget_engine.get_job_status())
            return

        elif path == "/api/budget/publish-settings":
            self._send_json(budget_engine.get_publish_settings())
            return

        elif path.startswith("/api/budget/export/"):
            kind = path.split("/api/budget/export/", 1)[1].strip("/")
            fpath, fname, mime = budget_engine.get_export_file(kind)
            if not fpath or not os.path.exists(fpath):
                self._send_json({"error": f"Export '{kind}' is not available yet. Try running a Budget Refresh first."}, status=404)
                return
            with open(fpath, "rb") as f:
                data_bytes = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Disposition", make_content_disposition(fname, "attachment"))
            self.send_header("Content-Length", str(len(data_bytes)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data_bytes)
            return

        elif path == "/api/marc-countries":
            client = get_folio_client()
            self._send_json(folio_api.MARC_COUNTRY_CODES)
            return

        elif path == "/api/marc-languages":
            client = get_folio_client()
            self._send_json(folio_api.MARC_LANGUAGE_CODES)
            return

        elif path == "/api/marc-language-families":
            client = get_folio_client()
            self._send_json(folio_api.MARC_LANGUAGE_FAMILIES)
            return

        elif path == "/api/status":
            cfg = load_config()
            tok = cfg.get("auth_token", "")
            tok_info = get_token_expiry(tok)
            self._send_json({
                "api_base_url": cfg.get("api_base_url"),
                "tenant_id": cfg.get("tenant_id"),
                "locate_base_url": cfg.get("locate_base_url", "https://ku.locate.ebsco.com"),
                "has_token": bool(tok),
                "token_info": tok_info,
                "has_worldcat_key": bool(cfg.get("worldcat_api_key")),
                "institution_symbol": cfg.get("institution_symbol", "KKU"),
                "consortium_symbols": cfg.get("consortium_symbols", []),
                "version": APP_VERSION,
                "build_timestamp": BUILD_TIMESTAMP,
                "pid": os.getpid()
            })
            return

        elif path.startswith("/api/instance/"):
            inst_id = path.split("/api/instance/")[1]
            client = get_folio_client()
            try:
                full = client.get_full_instance(inst_id)
                if full:
                    self._send_json({
                        "subjects": full.get("subjects") or [],
                        "identifiers": full.get("identifiers") or [],
                        "languages": full.get("languages") or []
                    })
                else:
                    self._send_json({"subjects": [], "identifiers": [], "languages": []})
            except Exception as e:
                self._send_json({"subjects": [], "identifiers": [], "languages": [], "error": str(e)})
            return

        elif path.startswith("/api/marc/"):
            inst_id = path.split("/api/marc/")[1]
            client = get_folio_client()
            try:
                marc_res = client.get_formatted_marc(inst_id)
                self._send_json(marc_res)
            except Exception as e:
                self._send_json({"has_marc": False, "formatted_marc": "", "instance_id": inst_id, "error": str(e)})
            return

        self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(length) if length > 0 else b"{}"

        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception:
            body = {}

        if path == "/api/eresources/refresh":
            res = eresources_engine.start_refresh_job()
            self._send_json(res, status=200 if res.get("started") else 409)
            return

        if path == "/api/eresources/cancel":
            self._send_json({"status": "ok", "job": eresources_engine.cancel_job()})
            return

        if path == "/api/eresources/publish":
            ok, msg, info = eresources_engine.publish_to_folder(
                publish_folder=body.get("publish_folder"),
                publish_files=body.get("publish_files"),
                publish_web_url=body.get("publish_web_url"),
                include_date=body.get("include_date"),
            )
            if ok:
                self._send_json({"status": "ok", "message": msg, "result": info})
            else:
                self._send_json({"error": msg}, status=400)
            return

        if path == "/api/eresources/overrides":
            try:
                kind = (body.get("kind") or "").strip()
                item_id = (body.get("id") or "").strip()
                region = body.get("region")
                res = eresources_engine.save_override(kind, item_id, region)
                self._send_json(res)
            except Exception as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if path == "/api/budget/quick-refresh":
            fy = (body.get("fiscal_year") or "").strip()
            ok, msg = budget_engine.quick_balance_refresh(fiscal_year=fy)
            if ok:
                self._send_json({"status": "ok", "message": "Live fund balances refreshed.", "payload": budget_engine.get_budget_payload()})
            else:
                self._send_json({"error": msg, "job": budget_engine.get_job_status()}, status=400)
            return

        if path == "/api/budget/full-refresh":
            fy = (body.get("fiscal_year") or "").strip()
            archive = bool(body.get("archive", True))
            ok, msg = budget_engine.start_full_refresh(fiscal_year=fy, archive=archive)
            if ok:
                self._send_json({"status": "started", "message": msg, "job": budget_engine.get_job_status()})
            else:
                self._send_json({"error": msg, "job": budget_engine.get_job_status()}, status=400)
            return

        if path == "/api/budget/rebuild":
            fy = (body.get("fiscal_year") or "").strip()
            ok, msg = budget_engine.rebuild_for_fiscal_year(fiscal_year=fy)
            if ok:
                self._send_json({"status": "ok", "payload": budget_engine.get_budget_payload()})
            else:
                self._send_json({"error": msg}, status=400)
            return

        if path == "/api/budget/cancel":
            cancelled = budget_engine.cancel_job()
            self._send_json({"status": "cancelled" if cancelled else "idle", "job": budget_engine.get_job_status()})
            return

        if path == "/api/budget/publish-settings":
            res = budget_engine.save_publish_settings(
                publish_folder=body.get("publish_folder"),
                publish_web_url=body.get("publish_web_url"),
                publish_files=body.get("publish_files"),
                include_date=body.get("include_date"),
            )
            self._send_json({"status": "ok", "publish_settings": res})
            return

        if path == "/api/budget/publish":
            ok, msg, info = budget_engine.publish_to_folder(
                publish_folder=body.get("publish_folder"),
                publish_files=body.get("publish_files"),
                publish_web_url=body.get("publish_web_url"),
                include_date=body.get("include_date"),
            )
            if ok:
                self._send_json({"status": "ok", "message": msg, "result": info})
            else:
                self._send_json({"error": msg}, status=400)
            return

        if path == "/api/publish-artifact":
            ok, msg, info = budget_engine.publish_custom_artifact(
                filename=body.get("filename", "ICABT_Report.html"),
                content_text=body.get("content_text"),
                content_base64=body.get("content_base64"),
                compile_pdf=bool(body.get("compile_pdf", False)),
            )
            if ok:
                self._send_json({"status": "ok", "message": msg, "result": info})
            else:
                self._send_json({"error": msg}, status=400)
            return

        if path == "/api/cancel":
            req_id = (body.get("request_id") or "").strip() or None
            cancelled_n = trigger_cancel(req_id)
            self._send_json({"status": "cancelled", "cancelled_count": cancelled_n, "request_id": req_id})
            return

        if path == "/api/search":
            req_id = (body.get("request_id") or "").strip()
            cancel_ev = register_cancel_event(req_id)
            client = get_folio_client(cancel_event=cancel_ev)
            try:
                limit = int(body.get("limit", 100))
                offset = int(body.get("offset", 0))
                res = client.search(
                    subject=body.get("subject", ""),
                    subdivision=body.get("subdivision", ""),
                    language=body.get("language", ""),
                    author=body.get("author", ""),
                    date_from=body.get("date_from", ""),
                    date_to=body.get("date_to", ""),
                    call_number=body.get("call_number", ""),
                    place=body.get("place", ""),
                    country=body.get("country", ""),
                    format_type=body.get("format_type", ""),
                    geo_code=body.get("geo_code", ""),
                    keyword=body.get("keyword", ""),
                    suppress_discovery=body.get("suppress_discovery", True),
                    discipline=body.get("discipline", ""),
                    literary_facet=body.get("literary_facet", ""),
                    translations_only=body.get("translations_only", False),
                    location_filter=body.get("location_filter", "all"),
                    language_mode=body.get("language_mode", "or"),
                    limit=limit,
                    offset=offset
                )
                self._send_json(res)
            except folio_api.QueryCancelledError:
                self._send_json({"cancelled": True})
            except ValueError as ve:
                self._send_json({"error": str(ve)}, status=400)
            except Exception as e:
                print(f"[ERROR] /api/search: {e}", file=sys.stderr)
                self._send_json({"error": str(e)}, status=500)
            finally:
                unregister_cancel_event(req_id)
            return

        elif path == "/api/count":
            req_id = (body.get("request_id") or "").strip()
            cancel_ev = register_cancel_event(req_id)
            client = get_folio_client(cancel_event=cancel_ev)
            try:
                cql = client.build_display_query(
                    subject=body.get("subject", ""),
                    subdivision=body.get("subdivision", ""),
                    language=body.get("language", ""),
                    author=body.get("author", ""),
                    date_from=body.get("date_from", ""),
                    date_to=body.get("date_to", ""),
                    call_number=body.get("call_number", ""),
                    place=body.get("place", ""),
                    country=body.get("country", ""),
                    format_type=body.get("format_type", ""),
                    geo_code=body.get("geo_code", ""),
                    keyword=body.get("keyword", ""),
                    suppress_discovery=body.get("suppress_discovery", True),
                    discipline=body.get("discipline", ""),
                    literary_facet=body.get("literary_facet", ""),
                    translations_only=body.get("translations_only", False),
                    location_filter=body.get("location_filter", "all"),
                    language_mode=body.get("language_mode", "or")
                )
                count_res = client.get_count(
                    subject=body.get("subject", ""),
                    subdivision=body.get("subdivision", ""),
                    language=body.get("language", ""),
                    author=body.get("author", ""),
                    date_from=body.get("date_from", ""),
                    date_to=body.get("date_to", ""),
                    call_number=body.get("call_number", ""),
                    place=body.get("place", ""),
                    country=body.get("country", ""),
                    format_type=body.get("format_type", ""),
                    geo_code=body.get("geo_code", ""),
                    keyword=body.get("keyword", ""),
                    suppress_discovery=body.get("suppress_discovery", True),
                    discipline=body.get("discipline", ""),
                    literary_facet=body.get("literary_facet", ""),
                    translations_only=body.get("translations_only", False),
                    location_filter=body.get("location_filter", "all"),
                    language_mode=body.get("language_mode", "or"),
                    count_volumes=body.get("count_volumes", True)
                )
                tot_rec = count_res.get("totalRecords", 0)
                overall_base = client.get_collection_benchmark(format_type=body.get("format_type", "any"))
                coll_pct = round((tot_rec / max(overall_base, 1)) * 100, 3) if tot_rec > 0 else 0.0

                # Calculate applicable parent scope baseline & percentage ("all works that otherwise apply")
                scope_baseline = None
                scope_pct = None
                scope_label = None

                lang = body.get("language", "").strip()
                translations_only = body.get("translations_only", False)
                disc = body.get("discipline", "").strip()
                lit = body.get("literary_facet", "").strip()
                d_from = body.get("date_from", "").strip()
                d_to = body.get("date_to", "").strip()

                if lang and lang.lower() != "any":
                    if lit or disc or d_from or d_to or translations_only:
                        base_lang_count = client.get_language_baseline(lang)
                        if base_lang_count > 0:
                            scope_baseline = base_lang_count
                            scope_pct = round((tot_rec / base_lang_count) * 100, 1)
                            scope_label = f"all {lang.lower()} titles ({base_lang_count:,})"
                            if translations_only and (lit or disc or d_from or d_to):
                                base_trans_count = client.get_language_translations_baseline(lang)
                                if base_trans_count > 0:
                                    scope_pct = round((tot_rec / base_trans_count) * 100, 1)
                                    scope_baseline = base_trans_count
                                    scope_label = f"all {lang.lower()} English translations ({base_trans_count:,})"
                elif body.get("country", "").strip():
                    country = body.get("country", "").strip()
                    if lit or disc or d_from or d_to or body.get("subject", "").strip() or body.get("subdivision", "").strip() or body.get("call_number", "").strip() or body.get("location_filter", "all") != "all":
                        base_c_count = client.get_country_baseline(country, suppress_discovery=body.get("suppress_discovery", True))
                        if base_c_count > 0:
                            scope_baseline = base_c_count
                            scope_pct = round((tot_rec / base_c_count) * 100, 1)
                            scope_label = f"all MARC 008 country {country.lower()} titles ({base_c_count:,})"
                elif overall_base > 0 and (lit or disc or d_from or d_to):
                    scope_baseline = overall_base
                    scope_pct = coll_pct
                    scope_label = f"entire library ({overall_base:,})"

                self._send_json({
                    "totalRecords": tot_rec,
                    "totalVolumes": count_res.get("totalVolumes"),
                    "isEstimated": count_res.get("isEstimated", False),
                    "isEstimatedTitles": count_res.get("isEstimatedTitles", False),
                    "bilingual_capped": count_res.get("bilingual_capped", False),
                    "bilingual_note": count_res.get("bilingual_note", ""),
                    "subdiv_capped": count_res.get("subdiv_capped", False),
                    "cql": cql,
                    "srs_expression": count_res.get("srs_expression", ""),
                    "srs_note": count_res.get("srs_note", ""),
                    "overall_baseline": overall_base,
                    "collection_percentage": coll_pct,
                    "scope_percentage": scope_pct,
                    "scope_baseline": scope_baseline,
                    "scope_label": scope_label,
                    "location_summary": count_res.get("location_summary")
                })
            except folio_api.QueryCancelledError:
                self._send_json({"cancelled": True})
            except ValueError as ve:
                self._send_json({"error": str(ve)}, status=400)
            except Exception as e:
                print(f"[ERROR] /api/count: {e}", file=sys.stderr)
                self._send_json({"error": str(e)}, status=500)
            finally:
                unregister_cancel_event(req_id)
            return

        elif path == "/api/analysis/census":
            req_id = (body.get("request_id") or "").strip()
            cancel_ev = register_cancel_event(req_id)
            client = get_folio_client(cancel_event=cancel_ev)
            try:
                census_data = client.get_disciplinary_census(
                    language=body.get("language", ""),
                    country=body.get("country", ""),
                    date_from=body.get("date_from", ""),
                    date_to=body.get("date_to", ""),
                    format_type=body.get("format_type", "any"),
                    geo_code=body.get("geo_code", ""),
                    keyword=body.get("keyword", ""),
                    suppress_discovery=body.get("suppress_discovery", True),
                    location_filter=body.get("location_filter", "all"),
                    language_mode=body.get("language_mode", "or")
                )
                self._send_json(census_data)
            except folio_api.QueryCancelledError:
                self._send_json({"cancelled": True})
            except ValueError as ve:
                self._send_json({"error": str(ve)}, status=400)
            except Exception as e:
                print(f"[ERROR] /api/analysis/census: {e}", file=sys.stderr)
                self._send_json({"error": str(e)}, status=500)
            finally:
                unregister_cancel_event(req_id)
            return

        elif path == "/api/analysis/profile":
            req_id = (body.get("request_id") or "").strip()
            cancel_ev = register_cancel_event(req_id)
            try:
                instances = body.get("instances", [])
                offset = int(body.get("offset", 0))
                limit = int(body.get("limit", 250))
                total_scope = int(body.get("total_scope_records", 0))
                # If no instances supplied directly, allow on-demand retrieval
                if not instances and (body.get("language") or body.get("country") or body.get("discipline") or body.get("subject") or body.get("subdivision") or body.get("literary_facet")):
                    client = get_folio_client(cancel_event=cancel_ev)
                    res = client.search(
                        subject=body.get("subject", ""),
                        subdivision=body.get("subdivision", ""),
                        language=body.get("language", ""),
                        author=body.get("author", ""),
                        date_from=body.get("date_from", ""),
                        date_to=body.get("date_to", ""),
                        call_number=body.get("call_number", ""),
                        place=body.get("place", ""),
                        country=body.get("country", ""),
                        format_type=body.get("format_type", ""),
                        geo_code=body.get("geo_code", ""),
                        keyword=body.get("keyword", ""),
                        suppress_discovery=body.get("suppress_discovery", True),
                        discipline=body.get("discipline", ""),
                        literary_facet=body.get("literary_facet", ""),
                        translations_only=body.get("translations_only", False),
                        location_filter=body.get("location_filter", "all"),
                        language_mode=body.get("language_mode", "or"),
                        limit=limit,
                        offset=offset
                    )
                    instances = res.get("instances", [])
                    total_scope = res.get("totalRecords", len(instances))
                elif not total_scope:
                    total_scope = len(instances)

                if body.get("literary_facet") and instances and body.get("instances"):
                    client = get_folio_client()
                    instances = client._filter_instances_by_literary_facet(instances, body.get("literary_facet"))
                    if not total_scope:
                        total_scope = len(instances)

                analysis = discipline_analyzer.analyze_collection(instances)
                analysis["total_scope_records"] = total_scope
                analysis["offset"] = offset
                analysis["limit"] = limit

                cql_str = ""
                if not body.get("instances") and (body.get("language") or body.get("country") or body.get("discipline") or body.get("subject") or body.get("subdivision") or body.get("literary_facet")):
                    try:
                        cql_str = client.build_display_query(
                            subject=body.get("subject", ""),
                            subdivision=body.get("subdivision", ""),
                            language=body.get("language", ""),
                            author=body.get("author", ""),
                            date_from=body.get("date_from", ""),
                            date_to=body.get("date_to", ""),
                            call_number=body.get("call_number", ""),
                            place=body.get("place", ""),
                            country=body.get("country", ""),
                            format_type=body.get("format_type", ""),
                            geo_code=body.get("geo_code", ""),
                            keyword=body.get("keyword", ""),
                            suppress_discovery=body.get("suppress_discovery", True),
                            discipline=body.get("discipline", ""),
                            literary_facet=body.get("literary_facet", ""),
                            translations_only=body.get("translations_only", False),
                            location_filter=body.get("location_filter", "all"),
                            language_mode=body.get("language_mode", "or")
                        )
                    except Exception:
                        pass
                analysis["cql"] = cql_str
                if not body.get("instances") and 'res' in locals() and isinstance(res, dict):
                    if res.get("srs_note"):
                        analysis["srs_note"] = res["srs_note"]
                    if res.get("srs_expression"):
                        analysis["srs_expression"] = res["srs_expression"]
                    if res.get("bilingual_capped"):
                        analysis["bilingual_capped"] = res["bilingual_capped"]
                    if res.get("bilingual_note"):
                        analysis["bilingual_note"] = res["bilingual_note"]

                # Calculate parent applicable scope baseline & percentage
                client = get_folio_client()
                lang = body.get("language", "").strip()
                translations_only = body.get("translations_only", False)
                disc = body.get("discipline", "").strip()
                lit = body.get("literary_facet", "").strip()
                d_from = body.get("date_from", "").strip()
                d_to = body.get("date_to", "").strip()

                scope_baseline = None
                scope_pct = None
                scope_label = None

                if lang and lang.lower() != "any":
                    if lit or disc or d_from or d_to or translations_only:
                        base_lang_count = client.get_language_baseline(lang)
                        if base_lang_count > 0:
                            scope_baseline = base_lang_count
                            scope_pct = round((total_scope / base_lang_count) * 100, 1)
                            scope_label = f"all {lang.lower()} titles ({base_lang_count:,})"
                            if translations_only and (lit or disc or d_from or d_to):
                                base_trans_count = client.get_language_translations_baseline(lang)
                                if base_trans_count > 0:
                                    scope_pct = round((total_scope / base_trans_count) * 100, 1)
                                    scope_baseline = base_trans_count
                                    scope_label = f"all {lang.lower()} English translations ({base_trans_count:,})"
                elif body.get("country", "").strip():
                    country = body.get("country", "").strip()
                    if lit or disc or d_from or d_to or body.get("location_filter", "all") != "all":
                        base_c_count = client.get_country_baseline(country, suppress_discovery=body.get("suppress_discovery", True))
                        if base_c_count > 0:
                            scope_baseline = base_c_count
                            scope_pct = round((total_scope / base_c_count) * 100, 1)
                            scope_label = f"all MARC 008 country {country.lower()} titles ({base_c_count:,})"

                analysis["scope_percentage"] = scope_pct
                analysis["scope_baseline"] = scope_baseline
                analysis["scope_label"] = scope_label
                self._send_json(analysis)
            except folio_api.QueryCancelledError:
                self._send_json({"cancelled": True})
            except ValueError as ve:
                self._send_json({"error": str(ve)}, status=400)
            except Exception as e:
                print(f"[ERROR] /api/analysis/profile: {e}", file=sys.stderr)
                self._send_json({"error": str(e)}, status=500)
            finally:
                unregister_cancel_event(req_id)
            return

        elif path == "/api/analysis/export":
            try:
                instances = body.get("instances", [])
                custom_name = body.get("filename", "").strip() or "FOLIO_Disciplinary_Subject_Analysis.csv"
                if not custom_name.lower().endswith(".csv"):
                    custom_name += ".csv"

                # Batch-enrich missing MARC 008 country codes (0.89s per 100 IDs)
                missing_cc = [i for i in instances if isinstance(i, dict) and i.get("id") and not i.get("country_code")]
                if missing_cc:
                    try:
                        client = get_folio_client()
                        marc_map = client.batch_get_marc_008_info([i["id"] for i in missing_cc])
                        for i in missing_cc:
                            cc_val = marc_map.get(i["id"], {}).get("country", "")
                            if cc_val:
                                i["country_code"] = cc_val
                    except Exception:
                        pass

                classified = []
                for inst in instances:
                    if not inst.get("super_division"):
                        cl = discipline_analyzer.classify_record(inst)
                        c_inst = dict(inst)
                        c_inst["super_division"] = cl["super_division"]
                        c_inst["discipline"] = cl["discipline"]
                        c_inst["classified_by"] = cl["classified_by"]
                        classified.append(c_inst)
                    else:
                        classified.append(inst)

                cfg = load_config()
                locate_base_url = cfg.get("locate_base_url", "https://ku.locate.ebsco.com")
                content = zotero_export.generate_disciplinary_csv(
                    classified, locate_base_url=locate_base_url
                ).encode("utf-8-sig")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", make_content_disposition(custom_name))
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content)
                return
            except Exception as e:
                self._send_json({"error": f"Disciplinary export failed: {str(e)}"}, status=500)
                return

        elif path == "/api/export":
            try:
                query_params = urllib.parse.parse_qs(parsed.query)
                fmt = query_params.get("format", ["ris"])[0].lower()
                instances = body.get("instances", [])
                custom_name = body.get("filename", "").strip()
                search_locate_url = (body.get("search_locate_url") or "").strip()
                criteria_summary = (body.get("criteria_summary") or "").strip()
                locate_note = (body.get("locate_note") or "").strip()

                client = get_folio_client()
                cfg = load_config()
                locate_base_url = cfg.get("locate_base_url", "https://ku.locate.ebsco.com")

                # Rapid parallel enrichment of full instance subjects (up to 15 concurrent threads)
                missing_items = [i for i in instances if isinstance(i, dict) and not i.get("subjects")]
                if missing_items:
                    def fetch_item_details(item):
                        try:
                            full = client.get_full_instance(item.get("id"))
                            if full:
                                item["subjects"] = full.get("subjects") or []
                                item["identifiers"] = full.get("identifiers") or []
                                item["languages"] = full.get("languages") or []
                                item["hrid"] = full.get("hrid") or item.get("hrid", "")
                                if "discoverySuppress" in full:
                                    is_sup = bool(full.get("discoverySuppress"))
                                    item["discoverySuppress"] = is_sup
                                    item["discovery_suppress"] = is_sup
                        except Exception:
                            pass

                    with ThreadPoolExecutor(max_workers=15) as executor:
                        list(executor.map(fetch_item_details, missing_items))

                # Rapid batch enrichment of MARC 008/15-17 country_code (100 IDs per ~0.89s call)
                missing_cc = [i for i in instances if isinstance(i, dict) and i.get("id") and not i.get("country_code")]
                if missing_cc:
                    try:
                        marc_map = client.batch_get_marc_008_info([i["id"] for i in missing_cc])
                        for item in missing_cc:
                            cc_val = marc_map.get(item["id"], {}).get("country", "")
                            if cc_val:
                                item["country_code"] = cc_val
                    except Exception:
                        pass

                if fmt == "ris":
                    content = zotero_export.generate_ris(
                        instances, locate_base_url=locate_base_url
                    ).encode("utf-8")
                    filename = custom_name if custom_name else "folio_zotero_export.ris"
                    if not filename.lower().endswith(".ris"):
                        filename += ".ris"
                    content_type = "application/x-research-info-systems; charset=utf-8"
                elif fmt == "xlsx":
                    content = zotero_export.generate_locate_xlsx(
                        instances,
                        locate_base_url=locate_base_url,
                        search_locate_url=search_locate_url,
                        criteria_summary=criteria_summary,
                        locate_note=locate_note,
                    )
                    filename = custom_name if custom_name else "folio_locate_links.xlsx"
                    if not filename.lower().endswith(".xlsx"):
                        filename += ".xlsx"
                    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                else:
                    # utf-8-sig adds the UTF-8 BOM (\xef\xbb\xbf) so Excel renders diacritics perfectly
                    content = zotero_export.generate_csv(
                        instances, locate_base_url=locate_base_url
                    ).encode("utf-8-sig")
                    filename = custom_name if custom_name else "folio_records.csv"
                    if not filename.lower().endswith(".csv"):
                        filename += ".csv"
                    content_type = "text/csv; charset=utf-8"

                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Disposition", make_content_disposition(filename))
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content)
                return
            except Exception as e:
                self._send_json({"error": f"Export failed: {str(e)}"}, status=500)
                return

        elif path == "/api/export_counts":
            try:
                count_logs = body.get("counts", [])
                custom_name = body.get("filename", "").strip() or "KU_Collection_Count_Report.csv"
                if not custom_name.lower().endswith(".csv"):
                    custom_name += ".csv"

                content = generate_count_csv(count_logs).encode("utf-8-sig")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", make_content_disposition(custom_name))
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content)
                return
            except Exception as e:
                self._send_json({"error": f"Count export failed: {str(e)}"}, status=500)
                return

        elif path == "/api/consortial/compare":
            try:
                instances = body.get("instances", [])
                consortium_id = body.get("consortium") or "btaa"
                cfg = load_config()
                api_key = cfg.get("worldcat_api_key", "")
                custom_peers = body.get("consortium_symbols") or cfg.get("consortium_symbols")
                result = worldcat_comparator.benchmark_consortium(instances, oclc_api_key=api_key, consortium_id=consortium_id, custom_peer_symbols=custom_peers)
                self._send_json(result)
            except Exception as e:
                print(f"[ERROR] /api/consortial/compare: {e}", file=sys.stderr)
                self._send_json({"error": str(e)}, status=500)
            return

        elif path == "/api/consortial/export_oclc":
            try:
                instances = body.get("instances", [])
                export_fmt = body.get("format", "txt").lower()
                custom_name = body.get("filename", "").strip() or f"KU_Harvested_OCLC_Batch.{export_fmt}"
                if not custom_name.lower().endswith(f".{export_fmt}"):
                    custom_name += f".{export_fmt}"

                content = worldcat_comparator.generate_oclc_batch_file(instances, export_type=export_fmt)
                if export_fmt == "csv":
                    content_bytes = content.encode("utf-8-sig")
                    mime = "text/csv; charset=utf-8"
                else:
                    content_bytes = content.encode("utf-8")
                    mime = "text/plain; charset=utf-8"

                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Disposition", make_content_disposition(custom_name))
                self.send_header("Content-Length", str(len(content_bytes)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content_bytes)
                return
            except Exception as e:
                self._send_json({"error": f"OCLC export failed: {str(e)}"}, status=500)
                return

        elif path == "/api/title_vi/generate":
            try:
                instances = body.get("instances", [])
                center_name = body.get("center_name") or "Center for Russian, East European & Eurasian Studies (CREES)"
                area_focus = body.get("area_focus") or "Slavic, East European & Eurasian Studies"
                grant_cycle = body.get("grant_cycle") or "2026–2030 Quadrennial Review"
                consortium_id = body.get("consortium") or "btaa"

                # 1. Analyze collection
                analysis = discipline_analyzer.analyze_collection(instances)

                # 2. Consortial benchmark
                cfg = load_config()
                api_key = cfg.get("worldcat_api_key", "")
                custom_peers = body.get("consortium_symbols") or cfg.get("consortium_symbols")
                consortial = worldcat_comparator.benchmark_consortium(instances, oclc_api_key=api_key, consortium_id=consortium_id, custom_peer_symbols=custom_peers)

                # 3. Generate Title VI narrative & tables
                report = title_vi_generator.generate_title_vi_narrative(
                    analysis_data=analysis,
                    consortial_data=consortial,
                    center_name=center_name,
                    area_focus=area_focus,
                    grant_cycle=grant_cycle
                )
                self._send_json({
                    "report": report,
                    "analysis": analysis,
                    "consortial": consortial
                })
            except Exception as e:
                print(f"[ERROR] /api/title_vi/generate: {e}", file=sys.stderr)
                self._send_json({"error": str(e)}, status=500)
            return

        elif path == "/api/title_vi/export_doc":
            try:
                report_data = body.get("report", {})
                custom_name = body.get("filename", "").strip() or "Title_VI_Library_Grant_Narrative.doc"
                if not (custom_name.lower().endswith(".doc") or custom_name.lower().endswith(".docx")):
                    custom_name += ".doc"

                doc_html = title_vi_generator.generate_title_vi_word_doc(report_data)
                content_bytes = doc_html.encode("utf-8")

                self.send_response(200)
                self.send_header("Content-Type", "application/msword; charset=utf-8")
                self.send_header("Content-Disposition", make_content_disposition(custom_name))
                self.send_header("Content-Length", str(len(content_bytes)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content_bytes)
                return
            except Exception as e:
                self._send_json({"error": f"Word export failed: {str(e)}"}, status=500)
                return

        elif path == "/api/parse_curl":
            curl_str = body.get("curl", "")
            res = parse_curl_snippet(curl_str)
            self._send_json(res)
            return

        elif path == "/api/settings":
            cfg = load_config()
            cfg["api_base_url"] = body.get("api_base_url", cfg.get("api_base_url"))
            cfg["tenant_id"] = body.get("tenant_id", cfg.get("tenant_id"))
            if "auth_token" in body:
                cfg["auth_token"] = body.get("auth_token", "").strip()
                if cfg["auth_token"]:
                    print(f"[AUTH] ✅ Token successfully synced to ICABT ({len(cfg['auth_token'])} chars)")
                else:
                    print("[AUTH] 🔴 Token cleared / disconnected")
            if "worldcat_api_key" in body:
                cfg["worldcat_api_key"] = body.get("worldcat_api_key", "").strip()
            if "worldcat_api_secret" in body:
                cfg["worldcat_api_secret"] = body.get("worldcat_api_secret", "").strip()
            if "institution_symbol" in body:
                cfg["institution_symbol"] = body.get("institution_symbol", "KKU").strip().upper()
            if "consortium_symbols" in body and isinstance(body["consortium_symbols"], list):
                cfg["consortium_symbols"] = [s.strip().upper() for s in body["consortium_symbols"] if s.strip()]
            save_config(cfg)
            self._send_json({"status": "ok"})
            return

        self.send_error(404, "Not Found")


def run():
    target_port = PORT
    httpd = None

    for p in range(PORT, PORT + 20):
        try:
            httpd = ReusableTCPServer(("localhost", p), ICATHandler)
            target_port = p
            break
        except OSError:
            try:
                httpd = ReusableTCPServer(("127.0.0.1", p), ICATHandler)
                target_port = p
                break
            except OSError:
                continue

    if not httpd:
        print("Error: Could not bind to an available port.")
        sys.exit(1)

    url = f"http://localhost:{target_port}"
    print("\n" + "="*64)
    print("  📚 International Collections Analysis & Budget Tool (ICABT)")
    print(f"  Running at: {url}")
    if target_port != PORT:
        print(f"  [!] Note: Port {PORT} was already in use (ICAT may still be open).")
        print(f"      Close ICAT and restart ICABT for 1-click Chrome extension sync.")
    print("  Press Ctrl+C to stop.")
    print("="*64 + "\n")

    def open_browser():
        time.sleep(0.4)
        if not os.environ.get("ICABT_NO_BROWSER"):
            webbrowser.open(url)

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping ICABT server...")
        httpd.server_close()

if __name__ == "__main__":
    run()
