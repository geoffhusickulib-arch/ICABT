#!/usr/bin/env python3
"""
Modular Budget Analysis Engine for ICABT (International Collections Analysis & Budget Tool).

Keeps all FOLIO Finance / Orders / Invoices / Budget reporting cleanly isolated from
ICAT's bibliographic modules (folio_api.py, discipline_analyzer.py, etc.).

Capabilities:
  - Instant load of cached budget snapshot (budget_data/dashboard_master_data.json)
  - Quick Balance Refresh (~5s): refreshes live /finance/budgets, /funds, /ledgers,
    and /fiscal-years only, then rebuilds dataset + exports
  - Full FOLIO Refresh (~5m): background 8-step harvest + dataset + Excel/HTML/PDF
    with live progress polling and clean subprocess cancellation
  - One-click export helpers for Excel (.xlsx), PDF report, and standalone HTML dashboard
"""

import json
import os
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from config import load_config, save_config

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(BASE_DIR, "budget_scripts")
SHARED_DATA_DIR = os.path.join(BASE_DIR, "budget_data")
SHARED_REPORTS_DIR = os.path.join(BASE_DIR, "budget_reports")

DEFAULT_PUBLISH_WEB_URL = "https://kansas-my.sharepoint.com/:f:/g/personal/husic_home_ku_edu/IgACd4NmnP5oSokgT3nzc4Z0AW6j17qz_KyiB9G8grpXNvE?e=4rDQYa"


def _is_cloud_synced_dir(path):
    low = os.path.abspath(path).lower()
    return any(tok in low for tok in ("onedrive", "sharepoint", "dropbox", "google drive", "cloudstorage"))


USE_LOCAL_CACHE = _is_cloud_synced_dir(BASE_DIR) or os.environ.get("ICABT_LOCAL_CACHE") == "1"
if USE_LOCAL_CACHE:
    _CACHE_ROOT = os.path.join(os.path.expanduser("~"), ".icabt_local_cache")
    DATA_DIR = os.path.join(_CACHE_ROOT, "budget_data")
    REPORTS_DIR = os.path.join(_CACHE_ROOT, "budget_reports")
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)
    # Seed missing baseline snapshots from shared folder so colleagues see data immediately
    for _src_dir, _dst_dir in ((SHARED_DATA_DIR, DATA_DIR), (SHARED_REPORTS_DIR, REPORTS_DIR)):
        if os.path.isdir(_src_dir):
            for _fn in os.listdir(_src_dir):
                _sp = os.path.join(_src_dir, _fn)
                _dp = os.path.join(_dst_dir, _fn)
                if os.path.isfile(_sp) and not os.path.exists(_dp):
                    try:
                        shutil.copy2(_sp, _dp)
                    except Exception:
                        pass
else:
    DATA_DIR = SHARED_DATA_DIR
    REPORTS_DIR = SHARED_REPORTS_DIR

HARVEST_STEPS = [
    ("Harvesting FOLIO Finance ledgers, funds & budgets", "probe_finance.py"),
    ("Harvesting core International transactions, orders & vendors", "probe_intl_deep.py"),
    ("Harvesting expanded areas, invoice lines & Inventory metadata", "harvest_expanded_and_icat.py"),
]

BUILD_STEPS = [
    ("Compiling reconciled master analytics dataset", "build_report_dataset.py"),
    ("Computing approval channels & regional sub-splits", "build_dashboard_dataset.py"),
    ("Generating 9-tab Excel workbook (.xlsx)", "generate_intl_excel_v2.py"),
    ("Generating standalone shareable HTML dashboard", "generate_intl_dashboard.py"),
    ("Generating 9-page KU-branded PDF report", "generate_intl_pdf.py"),
]

EXPORT_MAP = {
    "xlsx": (
        "KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
    "pdf": (
        "KU_International_Collections_FOLIO_Finance_Pilot_Report.pdf",
        "application/pdf",
    ),
    "html": (
        "KU_International_Collections_Dashboard.html",
        "text/html; charset=utf-8",
    ),
    "report_html": (
        "KU_International_Collections_FOLIO_Finance_Pilot_Report.html",
        "text/html; charset=utf-8",
    ),
}

_JOB_LOCK = threading.Lock()
_ACTIVE_PROC = None
_JOB_STATE = {
    "status": "idle",        # idle | running | done | error | cancelled
    "mode": "",              # quick | full | rebuild
    "step_index": 0,
    "step_total": 0,
    "step_label": "",
    "started_at": None,
    "finished_at": None,
    "elapsed_sec": 0.0,
    "error": "",
    "fiscal_year": "",
    "archive_dir": "",
    "logs": [],
}


def _append_log(line):
    line = (line or "").rstrip()
    if not line:
        return
    with _JOB_LOCK:
        _JOB_STATE["logs"].append(line)
        if len(_JOB_STATE["logs"]) > 120:
            _JOB_STATE["logs"] = _JOB_STATE["logs"][-120:]


def get_job_status():
    with _JOB_LOCK:
        st = dict(_JOB_STATE)
        st["logs"] = list(_JOB_STATE["logs"][-40:])
        if st["status"] == "running" and st["started_at"]:
            st["elapsed_sec"] = round(time.time() - st["started_at"], 1)
        return st


def _make_folio_headers(cfg):
    token = (cfg.get("auth_token") or "").strip()
    tenant = (cfg.get("tenant_id") or "fs00001272").strip()
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "x-okapi-tenant": tenant,
        "Authorization": f"Bearer {token}",
        "x-okapi-token": token,
    }
    if cfg.get("cookie"):
        headers["Cookie"] = cfg["cookie"]
    elif token:
        headers["Cookie"] = f"folioAccessToken={token}"
    return headers


def _folio_get_all(base_url, headers, path, list_key, page_size=500, max_records=10000):
    ctx = ssl._create_unverified_context()
    all_items = []
    offset = 0
    total = None
    while True:
        qs = urllib.parse.urlencode({"limit": page_size, "offset": offset})
        url = f"{base_url.rstrip('/')}{path}?{qs}"
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, all_items, total, f"HTTP {e.code}: {e.reason}"
        except Exception as e:
            return 0, all_items, total, str(e)

        items = data.get(list_key, [])
        total = data.get("totalRecords", len(items))
        all_items.extend(items)
        if len(items) < page_size or len(all_items) >= total or len(all_items) >= max_records:
            return 200, all_items, total, None
        offset += page_size


def _get_available_fiscal_years():
    base_path = os.path.join(DATA_DIR, "finance_probe_results.json")
    if not os.path.exists(base_path):
        return []
    try:
        with open(base_path, "r", encoding="utf-8") as f:
            base = json.load(f)
        fys = base.get("endpoints", {}).get("fiscal_years", {}).get("records", [])
        return [
            {
                "code": fy.get("code", ""),
                "name": fy.get("name", fy.get("code", "")),
                "periodStart": (fy.get("periodStart") or "")[:10],
                "periodEnd": (fy.get("periodEnd") or "")[:10],
            }
            for fy in fys
        ]
    except Exception:
        return []


def _get_base_timestamp():
    base_path = os.path.join(DATA_DIR, "finance_probe_results.json")
    if not os.path.exists(base_path):
        return ""
    try:
        with open(base_path, "r", encoding="utf-8") as f:
            return json.load(f).get("timestamp", "")
    except Exception:
        return ""


def _list_archives():
    arch_root = os.path.join(REPORTS_DIR, "archive")
    if not os.path.isdir(arch_root):
        return []
    entries = []
    for name in sorted(os.listdir(arch_root), reverse=True):
        full = os.path.join(arch_root, name)
        if os.path.isdir(full):
            entries.append(name)
    return entries[:12]


def _archive_outputs():
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    master_path = os.path.join(DATA_DIR, "dashboard_master_data.json")
    fy_suffix = ""
    if os.path.exists(master_path):
        try:
            with open(master_path, "r", encoding="utf-8") as f:
                m = json.load(f)
            fy_code = (m.get("fiscal_year_code") or m.get("fiscal_year") or "").replace(" ", "")
            if fy_code:
                fy_suffix = f"_{fy_code}"
        except Exception:
            pass
    dest_dir = os.path.join(REPORTS_DIR, "archive", f"{stamp}{fy_suffix}")
    os.makedirs(dest_dir, exist_ok=True)
    for fname, _ in EXPORT_MAP.values():
        src = os.path.join(REPORTS_DIR, fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dest_dir, fname))
    if os.path.exists(master_path):
        shutil.copy2(master_path, os.path.join(dest_dir, "dashboard_master_data.json"))
    return dest_dir


def get_budget_payload():
    """Return compact dashboard payload + metadata for Tab 4 instant loading."""
    master_path = os.path.join(DATA_DIR, "dashboard_master_data.json")
    exports_avail = {}
    for key, (fname, _) in EXPORT_MAP.items():
        fpath = os.path.join(REPORTS_DIR, fname)
        exports_avail[key] = {
            "exists": os.path.exists(fpath),
            "filename": fname,
            "size_bytes": os.path.getsize(fpath) if os.path.exists(fpath) else 0,
            "mtime": datetime.fromtimestamp(os.path.getmtime(fpath)).isoformat() if os.path.exists(fpath) else "",
        }

    meta = {
        "has_data": os.path.exists(master_path),
        "harvest_timestamp": _get_base_timestamp(),
        "available_fiscal_years": _get_available_fiscal_years(),
        "exports": exports_avail,
        "archives": _list_archives(),
        "job": get_job_status(),
        "publish_settings": get_publish_settings(),
        "using_local_cache": USE_LOCAL_CACHE,
    }

    if not os.path.exists(master_path):
        return {"meta": meta, "data": None}

    with open(master_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Compact order_lines payload (same format as standalone dashboard for snappy browser speed)
    compact_ols = []
    for ol in data.get("order_lines", []):
        compact_ols.append({
            "ak": ol["area_key"],
            "a": ol["area"],
            "sr": ol["subregion"],
            "fc": ol["fund_code"],
            "pid": ol.get("po_line_id", ""),
            "pn": ol["po_line_number"],
            "t": ol["title"],
            "v": ol["vendor"],
            "ch": ol["acq_channel"],
            "od": ol.get("order_date", ""),
            "ods": ol.get("order_date_source", ""),
            "ot": ol["order_type"],
            "wf": ol["workflow_status"],
            "ps": ol["payment_status"],
            "fm": ol["order_format"],
            "cur": ol["currency"],
            "oa": ol["orig_est_price"],
            "eu": ol["usd_est_price"],
            "enc": ol["active_enc_usd"],
            "pd": ol["paid_inv_usd"],
            "ap": ol["approved_inv_usd"],
            "op": ol["open_inv_usd"],
            "lk": ol["has_instance"] == "Yes",
            "iid": ol.get("instance_id", ""),
            "hr": ol["instance_hrid"],
            "lg": ol["language"],
            "lc": ol["lc_class"],
            "ls": ol["lc_subclass"],
            "cn": ol["call_number"],
            "pp": ol["pub_place"],
            "py": ol["pub_year"],
        })

    payload = {
        "generated_date": data.get("generated_date", ""),
        "fiscal_year": data.get("fiscal_year", "FY 2027"),
        "fiscal_year_code": data.get("fiscal_year_code", "FY2027"),
        "fiscal_year_dates": data.get("fiscal_year_dates", ""),
        "macro": data.get("macro", {}),
        "grand_totals": data.get("grand_totals", {}),
        "area_summaries": data.get("area_summaries", []),
        "fund_rows": data.get("fund_rows", []),
        "shared_endowments": data.get("shared_endowments", []),
        "languages": data.get("languages", []),
        "lc_broad": data.get("lc_broad", []),
        "lc_subclasses": data.get("lc_subclasses", []),
        "vendors": data.get("vendors", []),
        "expense_classes": data.get("expense_classes", []),
        "transfers": data.get("transfers", []),
        "channel_matrix": data.get("channel_matrix", []),
        "subregions": data.get("subregions", {}),
        "splac_country_batches": data.get("splac_country_batches", []),
        "order_lines": compact_ols,
    }
    return {"meta": meta, "data": payload}


def _run_script_steps(steps, env, start_idx=1, total_steps=None):
    global _ACTIVE_PROC
    if total_steps is None:
        total_steps = len(steps)

    for offset, (label, script_name) in enumerate(steps):
        step_num = start_idx + offset
        with _JOB_LOCK:
            if _JOB_STATE["status"] == "cancelled":
                return False, "Cancelled by user."
            _JOB_STATE["step_index"] = step_num
            _JOB_STATE["step_label"] = label
        _append_log(f"[{step_num}/{total_steps}] {label} ({script_name}) ...")

        script_path = os.path.join(SCRIPTS_DIR, script_name)
        run_env = dict(env)
        run_env["ICABT_DATA_DIR"] = DATA_DIR
        run_env["ICABT_REPORTS_DIR"] = REPORTS_DIR
        proc = subprocess.Popen(
            [sys.executable, script_path],
            cwd=BASE_DIR,
            env=run_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        with _JOB_LOCK:
            _ACTIVE_PROC = proc

        try:
            if proc.stdout:
                for line in proc.stdout:
                    _append_log(line)
            rc = proc.wait()
        finally:
            with _JOB_LOCK:
                _ACTIVE_PROC = None

        with _JOB_LOCK:
            if _JOB_STATE["status"] == "cancelled":
                return False, "Cancelled by user."

        if rc == 41:
            return False, (
                "FOLIO session token expired (HTTP 401). "
                "Click the FOLIO Token Sync extension in Chrome (while logged into FOLIO) and try again."
            )
        if rc != 0:
            # Make Excel step soft-fail gracefully if openpyxl isn't installed on a colleague's Windows PC
            if script_name == "generate_intl_excel_v2.py":
                _append_log("[!] Excel (.xlsx) step skipped (install openpyxl with 'pip install openpyxl' to enable Excel export). HTML Dashboard and PDF will still build.")
                continue
            # Make PDF step soft-fail nicely if Chrome/Edge isn't found
            if script_name == "generate_intl_pdf.py":
                _append_log("[!] PDF compilation skipped (Chrome/Edge headless binary not found); HTML Dashboard succeeded.")
                continue
            return False, f"Step '{label}' failed (exit code {rc}). Check logs for details."

    return True, ""


def _check_auth_preflight():
    cfg = load_config()
    token = (cfg.get("auth_token") or "").strip()
    if not token:
        return False, "No active FOLIO session token found. Click the FOLIO Token Sync Chrome extension while signed into KU FOLIO."
    base_url = (cfg.get("api_base_url") or "https://api-ku.folio.ebsco.com").rstrip("/")
    headers = _make_folio_headers(cfg)
    st, _, _, err = _folio_get_all(base_url, headers, "/finance/fiscal-years", "fiscalYears", page_size=5, max_records=5)
    if st == 401:
        return False, "Your FOLIO session token has expired (HTTP 401). Click the FOLIO Token Sync Chrome extension while signed into KU FOLIO and try again."
    if st != 200:
        return False, f"Could not reach KU FOLIO Finance API ({err or f'HTTP {st}'})."
    return True, ""


def start_full_refresh(fiscal_year="", archive=True):
    """Launch the full 8-step live FOLIO harvest + rebuild in a background thread."""
    with _JOB_LOCK:
        if _JOB_STATE["status"] == "running":
            return False, "A budget refresh is already running."

    ok, err = _check_auth_preflight()
    if not ok:
        return False, err

    with _JOB_LOCK:
        _JOB_STATE.update({
            "status": "running",
            "mode": "full",
            "step_index": 0,
            "step_total": len(HARVEST_STEPS) + len(BUILD_STEPS),
            "step_label": "Starting full FOLIO Finance & Inventory harvest...",
            "started_at": time.time(),
            "finished_at": None,
            "elapsed_sec": 0.0,
            "error": "",
            "fiscal_year": fiscal_year or "",
            "archive_dir": "",
            "logs": ["[+] FOLIO session verified (HTTP 200). Starting full harvest..."],
        })

    def worker():
        os.makedirs(DATA_DIR, exist_ok=True)
        os.makedirs(REPORTS_DIR, exist_ok=True)
        env = os.environ.copy()
        if fiscal_year:
            env["BUDGET_FISCAL_YEAR"] = fiscal_year

        all_steps = HARVEST_STEPS + BUILD_STEPS
        success, err_msg = _run_script_steps(all_steps, env, start_idx=1, total_steps=len(all_steps))
        arch_dir = ""
        if success and archive:
            try:
                arch_dir = _archive_outputs()
                _append_log(f"[+] Saved dated snapshot to {arch_dir}")
            except Exception as e:
                _append_log(f"[!] Archive warning: {e}")

        with _JOB_LOCK:
            if _JOB_STATE["status"] != "cancelled":
                _JOB_STATE["status"] = "done" if success else "error"
                _JOB_STATE["error"] = err_msg
            _JOB_STATE["archive_dir"] = arch_dir
            _JOB_STATE["finished_at"] = time.time()
            _JOB_STATE["elapsed_sec"] = round(_JOB_STATE["finished_at"] - (_JOB_STATE["started_at"] or _JOB_STATE["finished_at"]), 1)
            if success:
                _JOB_STATE["step_label"] = "Completed!"

    threading.Thread(target=worker, daemon=True).start()
    return True, "Started full refresh."


def quick_balance_refresh(fiscal_year=""):
    """
    Fast ~5-second live balance refresh: pulls only /finance/fiscal-years, /ledgers,
    /funds, and /budgets from live FOLIO, updates finance_probe_results.json in-place,
    and rebuilds the dashboard dataset and exports using the existing bibliographic cache.
    """
    with _JOB_LOCK:
        if _JOB_STATE["status"] == "running":
            return False, "A budget refresh is already running."

    ok, err = _check_auth_preflight()
    if not ok:
        return False, err

    base_path = os.path.join(DATA_DIR, "finance_probe_results.json")
    deep_path = os.path.join(DATA_DIR, "intl_deep_probe.json")
    enr_path = os.path.join(DATA_DIR, "intl_icat_enriched.json")
    if not (os.path.exists(base_path) and os.path.exists(deep_path) and os.path.exists(enr_path)):
        return False, "No prior baseline snapshot found yet—please run a Full FOLIO Refresh first."

    with _JOB_LOCK:
        _JOB_STATE.update({
            "status": "running",
            "mode": "quick",
            "step_index": 1,
            "step_total": 1 + len(BUILD_STEPS),
            "step_label": "Fetching live FOLIO fund balances...",
            "started_at": time.time(),
            "finished_at": None,
            "elapsed_sec": 0.0,
            "error": "",
            "fiscal_year": fiscal_year or "",
            "archive_dir": "",
            "logs": ["[+] Quick Balance Refresh: fetching live FOLIO funds & budgets..."],
        })

    try:
        cfg = load_config()
        base_url = (cfg.get("api_base_url") or "https://api-ku.folio.ebsco.com").rstrip("/")
        headers = _make_folio_headers(cfg)

        with open(base_path, "r", encoding="utf-8") as f:
            base = json.load(f)

        quick_endpoints = [
            ("fiscal_years", "/finance/fiscal-years", "fiscalYears"),
            ("ledgers", "/finance/ledgers", "ledgers"),
            ("funds", "/finance/funds", "funds"),
            ("budgets", "/finance/budgets", "budgets"),
        ]
        for key, path, list_key in quick_endpoints:
            st, items, tot, qerr = _folio_get_all(base_url, headers, path, list_key)
            if st == 401:
                raise RuntimeError("FOLIO session token expired (HTTP 401). Click the Token Sync extension and retry.")
            if st != 200:
                raise RuntimeError(f"Error fetching {path}: {qerr or f'HTTP {st}'}")
            base["endpoints"][key] = {
                "path": path,
                "status": st,
                "fetched": len(items),
                "totalRecords": tot,
                "error": None,
                "records": items,
            }
            _append_log(f"  -> {path}: {len(items)} records")

        base["timestamp"] = datetime.now().isoformat()
        with open(base_path, "w", encoding="utf-8") as f:
            json.dump(base, f, indent=2)

        env = os.environ.copy()
        if fiscal_year:
            env["BUDGET_FISCAL_YEAR"] = fiscal_year

        success, err_msg = _run_script_steps(BUILD_STEPS, env, start_idx=2, total_steps=1 + len(BUILD_STEPS))
        with _JOB_LOCK:
            _JOB_STATE["status"] = "done" if success else "error"
            _JOB_STATE["error"] = err_msg
            _JOB_STATE["finished_at"] = time.time()
            _JOB_STATE["elapsed_sec"] = round(_JOB_STATE["finished_at"] - _JOB_STATE["started_at"], 1)
            if success:
                _JOB_STATE["step_label"] = "Live balances updated!"
        return success, err_msg
    except Exception as e:
        with _JOB_LOCK:
            _JOB_STATE["status"] = "error"
            _JOB_STATE["error"] = str(e)
            _JOB_STATE["finished_at"] = time.time()
            _JOB_STATE["elapsed_sec"] = round(_JOB_STATE["finished_at"] - _JOB_STATE["started_at"], 1)
        return False, str(e)


def rebuild_for_fiscal_year(fiscal_year=""):
    """Rebuild dataset & exports offline from cached JSON for a selected fiscal year."""
    with _JOB_LOCK:
        if _JOB_STATE["status"] == "running":
            return False, "A budget refresh is already running."
        _JOB_STATE.update({
            "status": "running",
            "mode": "rebuild",
            "step_index": 0,
            "step_total": len(BUILD_STEPS),
            "step_label": "Rebuilding from cached snapshot...",
            "started_at": time.time(),
            "finished_at": None,
            "elapsed_sec": 0.0,
            "error": "",
            "fiscal_year": fiscal_year or "",
            "archive_dir": "",
            "logs": [f"[+] Rebuilding budget reports offline (FY: {fiscal_year or 'auto'})..."],
        })
    env = os.environ.copy()
    if fiscal_year:
        env["BUDGET_FISCAL_YEAR"] = fiscal_year
    success, err_msg = _run_script_steps(BUILD_STEPS, env, start_idx=1, total_steps=len(BUILD_STEPS))
    with _JOB_LOCK:
        _JOB_STATE["status"] = "done" if success else "error"
        _JOB_STATE["error"] = err_msg
        _JOB_STATE["finished_at"] = time.time()
        _JOB_STATE["elapsed_sec"] = round(_JOB_STATE["finished_at"] - _JOB_STATE["started_at"], 1)
        if success:
            _JOB_STATE["step_label"] = "Rebuilt!"
    return success, err_msg


def cancel_job():
    global _ACTIVE_PROC
    with _JOB_LOCK:
        if _JOB_STATE["status"] != "running":
            return False
        _JOB_STATE["status"] = "cancelled"
        _JOB_STATE["step_label"] = "Cancelled by user"
        _JOB_STATE["finished_at"] = time.time()
        proc = _ACTIVE_PROC
    if proc is not None:
        try:
            proc.terminate()
            time.sleep(0.2)
            if proc.poll() is None:
                proc.kill()
        except Exception:
            pass
    _append_log("[!] Harvest cancelled by user.")
    return True


def dated_filename(fname):
    """Append today's _YYYY-MM-DD stamp before the file extension."""
    stem, ext = os.path.splitext(fname)
    stamp = datetime.now().strftime("%Y-%m-%d")
    return f"{stem}_{stamp}{ext}"


def get_export_file(kind, include_date=True):
    """Return (filepath, download_filename, mime_type) for a requested export kind."""
    if kind not in EXPORT_MAP:
        return None, None, None
    fname, mime = EXPORT_MAP[kind]
    fpath = os.path.join(REPORTS_DIR, fname)
    if not os.path.exists(fpath):
        # Attempt on-demand rebuild from cached data
        rebuild_for_fiscal_year()
    dl_name = dated_filename(fname) if include_date else fname
    if not os.path.exists(fpath):
        return None, dl_name, mime
    return fpath, dl_name, mime


def get_publish_settings():
    """Return per-computer Publish & OneDrive settings stored in ~/.folio_harvester_config.json."""
    cfg = load_config()
    files = cfg.get("budget_publish_files")
    if not isinstance(files, list) or not files:
        files = ["html", "pdf", "xlsx"]
    return {
        "publish_folder": (cfg.get("budget_publish_folder") or "").strip(),
        "publish_web_url": (cfg.get("budget_publish_web_url") or DEFAULT_PUBLISH_WEB_URL).strip(),
        "publish_files": [k for k in files if k in ("html", "pdf", "xlsx")],
        "include_date": bool(cfg.get("budget_publish_include_date", True)),
        "last_published_at": cfg.get("budget_last_published_at") or "",
        "last_published_files": cfg.get("budget_last_published_files") or [],
    }


def save_publish_settings(publish_folder=None, publish_web_url=None, publish_files=None, include_date=None):
    """Persist per-computer Publish settings into ~/.folio_harvester_config.json."""
    cfg = load_config()
    if publish_folder is not None:
        cfg["budget_publish_folder"] = str(publish_folder).strip()
    if publish_web_url is not None:
        url = str(publish_web_url).strip()
        cfg["budget_publish_web_url"] = url or DEFAULT_PUBLISH_WEB_URL
    if isinstance(publish_files, list):
        valid = [k for k in publish_files if k in ("html", "pdf", "xlsx")]
        cfg["budget_publish_files"] = valid or ["html"]
    if include_date is not None:
        cfg["budget_publish_include_date"] = bool(include_date)
    save_config(cfg)
    return get_publish_settings()


def publish_to_folder(publish_folder=None, publish_files=None, publish_web_url=None, include_date=None):
    """Copy the latest selected deliverables to a local synced OneDrive/Dropbox folder."""
    settings = save_publish_settings(
        publish_folder=publish_folder if publish_folder is not None else None,
        publish_web_url=publish_web_url if publish_web_url is not None else None,
        publish_files=publish_files if publish_files is not None else None,
        include_date=include_date if include_date is not None else None,
    )
    target = os.path.expanduser(settings["publish_folder"])
    if not target:
        return False, "Please enter a local synced folder path (e.g., your OneDrive or Dropbox folder) first.", None
    if not os.path.isdir(target):
        return False, f"Folder not found on this computer: {target}", None

    selected = settings["publish_files"] or ["html"]
    use_date = settings.get("include_date", True)
    copied = []
    skipped = []
    for kind in selected:
        fpath, out_name, _ = get_export_file(kind, include_date=use_date)
        if fpath and os.path.exists(fpath):
            dest = os.path.join(target, out_name)
            shutil.copy2(fpath, dest)
            copied.append({"kind": kind, "filename": out_name, "size_bytes": os.path.getsize(dest)})
        else:
            skipped.append(kind)

    if not copied:
        return False, "No export files were available to publish. Try running a Budget Refresh first.", None

    ts = datetime.now().strftime("%b %d, %Y at %I:%M %p").replace(" 0", " ")
    cfg = load_config()
    cfg["budget_last_published_at"] = ts
    cfg["budget_last_published_files"] = [c["filename"] for c in copied]
    save_config(cfg)

    return True, f"Published {len(copied)} file(s) to {target}", {
        "target_folder": target,
        "copied": copied,
        "skipped": skipped,
        "published_at": ts,
        "publish_settings": get_publish_settings(),
    }


def _find_headless_browser():
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    found = next((c for c in candidates if os.path.exists(c)), None)
    if found:
        return found
    return shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome") or shutil.which("msedge")


def publish_custom_artifact(filename, content_text=None, content_base64=None, compile_pdf=False):
    """
    Publish an arbitrary ICABT report (Disciplinary Breakdown HTML/PDF, Title VI .doc,
    Session Report .doc/PDF, CSV, etc.) to the configured local synced OneDrive/Dropbox folder.
    If no local folder is configured yet, returns mode='web_fallback' with the dated filename
    and saved OneDrive web URL so the browser can download + open OneDrive Web cleanly.
    """
    import base64
    import re
    import tempfile

    settings = get_publish_settings()
    use_date = settings.get("include_date", True)
    safe_name = re.sub(r'[\\/:*?"<>|]+', "_", (filename or "ICABT_Report.html").strip())
    if use_date and not re.search(r"_\d{4}-\d{2}-\d{2}\.[^.]+$", safe_name):
        safe_name = dated_filename(safe_name)

    if content_base64:
        raw_bytes = base64.b64decode(content_base64)
    elif content_text is not None:
        raw_bytes = content_text.encode("utf-8")
    else:
        return False, "No report content provided.", None

    target = os.path.expanduser(settings.get("publish_folder") or "")
    has_local = bool(target and os.path.isdir(target))

    # Optional headless PDF compilation when publishing HTML reports (Disciplinary / Session)
    pdf_bytes = None
    pdf_name = None
    if compile_pdf and safe_name.lower().endswith(".html"):
        browser = _find_headless_browser()
        if browser:
            pdf_name = os.path.splitext(safe_name)[0] + ".pdf"
            tmp_dir = tempfile.mkdtemp(prefix="icabt_art_")
            try:
                tmp_html = os.path.join(tmp_dir, safe_name)
                tmp_pdf = os.path.join(tmp_dir, pdf_name)
                with open(tmp_html, "wb") as f:
                    f.write(raw_bytes)
                profile_dir = os.path.join(tempfile.gettempdir(), "cprofile_icabt_art_pdf")
                subprocess.run(
                    [
                        browser, "--headless", "--disable-gpu", "--no-sandbox",
                        "--no-pdf-header-footer", f"--user-data-dir={profile_dir}",
                        f"--print-to-pdf={tmp_pdf}", tmp_html,
                    ],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
                )
                if os.path.exists(tmp_pdf) and os.path.getsize(tmp_pdf) > 0:
                    with open(tmp_pdf, "rb") as pf:
                        pdf_bytes = pf.read()
            except Exception:
                pdf_bytes = None
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)

    if has_local:
        written = []
        if pdf_bytes and pdf_name:
            dest_pdf = os.path.join(target, pdf_name)
            with open(dest_pdf, "wb") as f:
                f.write(pdf_bytes)
            written.append(pdf_name)
        dest = os.path.join(target, safe_name)
        with open(dest, "wb") as f:
            f.write(raw_bytes)
        written.append(safe_name)
        return True, f"Published {', '.join(written)} to {target}", {
            "mode": "local_folder",
            "target_folder": target,
            "files": written,
            "web_url": settings.get("publish_web_url") or DEFAULT_PUBLISH_WEB_URL,
        }

    # No local synced folder configured on this computer -> return cleanly for browser download + OneDrive Web open
    return True, "Ready for OneDrive Web upload.", {
        "mode": "web_fallback",
        "filename": pdf_name if (pdf_bytes and pdf_name) else safe_name,
        "html_filename": safe_name,
        "pdf_base64": base64.b64encode(pdf_bytes).decode("ascii") if pdf_bytes else "",
        "web_url": settings.get("publish_web_url") or DEFAULT_PUBLISH_WEB_URL,
    }
