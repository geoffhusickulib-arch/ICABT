#!/usr/bin/env python3
"""Read-only probe of FOLIO Finance, Orders, and Invoice endpoints for KU International Collections."""

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
CONFIG_PATH = os.path.expanduser("~/.folio_harvester_config.json")
OUT_PATH = os.path.join(DATA_DIR, "finance_probe_results.json")


def load_config():
    if not os.path.exists(CONFIG_PATH):
        raise FileNotFoundError(f"Config not found at {CONFIG_PATH}")
    st = os.stat(CONFIG_PATH)
    mtime = datetime.fromtimestamp(st.st_mtime).isoformat()
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    print(f"Loaded config from {CONFIG_PATH} (mtime: {mtime}, keys: {list(cfg.keys())})")
    return cfg


class FolioProbeClient:
    def __init__(self, cfg):
        self.base_url = cfg.get("api_base_url", "https://api-ku.folio.ebsco.com").rstrip("/")
        self.tenant = cfg.get("tenant_id", "fs00001272")
        self.token = cfg.get("auth_token", "")
        self.ctx = ssl._create_unverified_context()
        self.headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-okapi-tenant": self.tenant,
            "Authorization": f"Bearer {self.token}",
            "x-okapi-token": self.token,
        }
        if cfg.get("cookie"):
            self.headers["Cookie"] = cfg["cookie"]
        elif self.token:
            self.headers["Cookie"] = f"folioAccessToken={self.token}"

    def get(self, path, params=None):
        url = f"{self.base_url}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=self.headers, method="GET")
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=30) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, json.loads(body) if body else {}
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8")[:500]
            except Exception:
                pass
            return e.code, {"error": str(e), "body": err_body}
        except Exception as e:
            return 0, {"error": str(e)}

    def get_all(self, path, list_key, params=None, page_size=500, max_records=10000):
        all_items = []
        offset = 0
        total = None
        base_params = dict(params or {})
        while True:
            p = dict(base_params)
            p["limit"] = page_size
            p["offset"] = offset
            status, data = self.get(path, p)
            if status != 200:
                return status, all_items, total, data
            items = data.get(list_key, [])
            total = data.get("totalRecords", len(items))
            all_items.extend(items)
            if len(items) < page_size or len(all_items) >= total or len(all_items) >= max_records:
                return status, all_items, total, None
            offset += page_size
            time.sleep(0.1)


def main():
    cfg = load_config()
    client = FolioProbeClient(cfg)
    results = {
        "timestamp": datetime.now().isoformat(),
        "base_url": client.base_url,
        "tenant": client.tenant,
        "endpoints": {},
    }

    # Core finance metadata endpoints
    core_endpoints = [
        ("fiscal_years", "/finance/fiscal-years", "fiscalYears", None),
        ("ledgers", "/finance/ledgers", "ledgers", None),
        ("groups", "/finance/groups", "groups", None),
        ("fund_types", "/finance/fund-types", "fundTypes", None),
        ("expense_classes", "/finance/expense-classes", "expenseClasses", None),
        ("acq_units", "/acquisitions-units/units", "acquisitionsUnits", None),
        ("funds", "/finance/funds", "funds", None),
        ("group_fund_fiscal_years", "/finance/group-fund-fiscal-years", "groupFundFiscalYears", None),
        ("budgets", "/finance/budgets", "budgets", None),
    ]

    for name, path, list_key, params in core_endpoints:
        print(f"Probing {path} ...", flush=True)
        status, items, total, err = client.get_all(path, list_key, params=params, page_size=500, max_records=10000)
        print(f"  -> HTTP {status}, fetched={len(items)}, totalRecords={total}" + (f", err={err}" if err else ""))
        results["endpoints"][name] = {
            "path": path,
            "status": status,
            "fetched": len(items),
            "totalRecords": total,
            "error": err,
            "records": items,
        }
        if status == 401:
            print("HTTP 401 Unauthorized — FOLIO session token expired. Refresh via bookmarklet and retry.", file=sys.stderr)
            sys.exit(41)

    # Permission probes on transactional/bridge endpoints (limit=5 only)
    perm_probes = [
        ("transactions_sample", "/finance/transactions", {"limit": 5}),
        ("order_lines_sample", "/orders/order-lines", {"limit": 5}),
        ("orders_sample", "/orders/composite-orders", {"limit": 5}),
        ("invoices_sample", "/invoice/invoices", {"limit": 5}),
        ("invoice_lines_sample", "/invoice/invoice-lines", {"limit": 5}),
        ("organizations_sample", "/organizations/organizations", {"limit": 5}),
        ("budget_expense_classes_sample", "/finance-storage/budget-expense-classes", {"limit": 5}),
    ]

    results["permission_probes"] = {}
    for name, path, params in perm_probes:
        status, data = client.get(path, params)
        total = data.get("totalRecords") if isinstance(data, dict) else None
        print(f"Permission probe {path} -> HTTP {status}, totalRecords={total}")
        results["permission_probes"][name] = {
            "path": path,
            "status": status,
            "totalRecords": total,
            "sample_keys": list(data.keys()) if isinstance(data, dict) else None,
            "error": data if status != 200 else None,
        }

    os.makedirs(DATA_DIR, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Saved probe results to {OUT_PATH}")


if __name__ == "__main__":
    main()
