#!/usr/bin/env python3
"""Targeted read-only deep probe of KU International Collections funds (transactions, expense classes, order lines)."""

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
BASE_PROBE_PATH = os.path.join(DATA_DIR, "finance_probe_results.json")
OUT_PATH = os.path.join(DATA_DIR, "intl_deep_probe.json")

TARGET_CODES = [
    # Core 6 requested areas
    "SLAV", "SLAV_COM", "zCONSLAV",
    "LINGS", "LINGS_COM",
    "GERMSC", "GERMSC_COM",
    "EAL", "EAL_COM", "zCONEAL", "zCON_COM",
    "AFRST", "AFRST_COM",
    "SPLAC", "SPLAC_COM", "zCONSPLAC", "zSTANS", "zGRIFF",
    # Adjacent international funds for brief context
    "MIDDLE", "MIDDLE_COM",
    "FRITA", "FRITA_COM",
    "GLOBAL",
]


class FolioClient:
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
                err_body = e.read().decode("utf-8")[:400]
            except Exception:
                pass
            return e.code, {"error": str(e), "body": err_body}
        except Exception as e:
            return 0, {"error": str(e)}

    def get_all(self, path, list_key, params=None, page_size=500, max_records=5000):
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
            time.sleep(0.05)


def main():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    with open(BASE_PROBE_PATH, "r", encoding="utf-8") as f:
        base = json.load(f)

    client = FolioClient(cfg)
    funds_by_code = {f["code"]: f for f in base["endpoints"]["funds"]["records"]}
    target_funds = {code: funds_by_code[code] for code in TARGET_CODES if code in funds_by_code}

    out = {
        "timestamp": datetime.now().isoformat(),
        "budget_expense_classes": [],
        "acquisition_methods": [],
        "transactions_by_code": {},
        "order_lines_by_code": {},
        "vendors_by_id": {},
    }

    # 1. All budget-expense-classes (only 248)
    print("Fetching /finance-storage/budget-expense-classes ...", flush=True)
    st, items, tot, err = client.get_all("/finance-storage/budget-expense-classes", "budgetExpenseClasses", page_size=500)
    print(f"  -> HTTP {st}, count={len(items)}/{tot}")
    if st == 401:
        print("AUTH_EXPIRED_401", file=sys.stderr)
        sys.exit(41)
    out["budget_expense_classes"] = items

    # 2. Acquisition methods lookup
    print("Fetching /orders/acquisition-methods ...", flush=True)
    st, items, tot, err = client.get_all("/orders/acquisition-methods", "acquisitionMethods", page_size=100)
    print(f"  -> HTTP {st}, count={len(items)}/{tot}")
    out["acquisition_methods"] = items

    # 3. Transactions & Order Lines per target fund
    # Focus deep pulls on the 6 requested areas (18 funds) to stay super fast
    deep_codes = [
        "SLAV", "SLAV_COM", "zCONSLAV",
        "LINGS", "LINGS_COM",
        "GERMSC", "GERMSC_COM",
        "EAL", "EAL_COM", "zCONEAL", "zCON_COM",
        "AFRST", "AFRST_COM",
        "SPLAC", "SPLAC_COM", "zCONSPLAC", "zSTANS", "zGRIFF",
    ]

    vendor_ids = set()
    po_ids = set()

    for code in deep_codes:
        fund = target_funds.get(code)
        if not fund:
            continue
        fid = fund["id"]

        # Transactions where fromFundId == fid or toFundId == fid
        cql_tx = f'fromFundId=="{fid}" or toFundId=="{fid}"'
        st, txs, tot, err = client.get_all("/finance/transactions", "transactions", params={"query": cql_tx}, page_size=500)
        print(f"  [{code:<10}] transactions -> HTTP {st}, fetched={len(txs)}/{tot}", flush=True)
        if st == 401:
            print("AUTH_EXPIRED_401", file=sys.stderr)
            sys.exit(41)
        out["transactions_by_code"][code] = {"status": st, "totalRecords": tot, "records": txs, "error": err}

        # Order lines where fundDistribution contains fid
        cql_pol = f'fundDistribution="\\"{fid}\\""'
        st2, pols, tot2, err2 = client.get_all("/orders/order-lines", "poLines", params={"query": cql_pol}, page_size=500)
        if st2 != 200 or tot2 == 0:
            # fallback CQL syntax
            cql_pol2 = f'fundDistribution=="*{fid}*"'
            st2, pols, tot2, err2 = client.get_all("/orders/order-lines", "poLines", params={"query": cql_pol2}, page_size=500)
        print(f"  [{code:<10}] order-lines  -> HTTP {st2}, fetched={len(pols)}/{tot2}", flush=True)
        out["order_lines_by_code"][code] = {"status": st2, "totalRecords": tot2, "records": pols, "error": err2}

        for p in pols:
            if p.get("purchaseOrderId"):
                po_ids.add(p["purchaseOrderId"])
            if p.get("vendorDetail", {}).get("vendorAccount"):
                pass

    # 4. Also check /orders/purchase-orders for unique PO IDs? Or fetch vendors for a sample / batch?
    # Let's fetch POs in batches of 50 to get vendor UUIDs!
    po_list = list(po_ids)
    print(f"Fetching {len(po_list)} parent purchase orders (for vendor + orderType) ...", flush=True)
    pos_by_id = {}
    for i in range(0, len(po_list), 40):
        chunk = po_list[i:i+40]
        cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
        st, pos, tot, err = client.get_all("/orders-storage/purchase-orders", "purchaseOrders", params={"query": cql}, page_size=100)
        if st != 200:
            st, pos, tot, err = client.get_all("/orders/composite-orders", "purchaseOrders", params={"query": cql}, page_size=100)
        for po in pos:
            pos_by_id[po["id"]] = {
                "id": po["id"],
                "poNumber": po.get("poNumber"),
                "orderType": po.get("orderType"),
                "workflowStatus": po.get("workflowStatus"),
                "vendor": po.get("vendor"),
                "dateOrdered": po.get("dateOrdered"),
            }
            if po.get("vendor"):
                vendor_ids.add(po["vendor"])
    print(f"  -> fetched {len(pos_by_id)} POs, {len(vendor_ids)} unique vendors")
    out["purchase_orders_by_id"] = pos_by_id

    # 5. Fetch vendor names
    v_list = list(vendor_ids)
    print(f"Fetching {len(v_list)} vendor organizations ...", flush=True)
    for i in range(0, len(v_list), 40):
        chunk = v_list[i:i+40]
        cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
        st, orgs, tot, err = client.get_all("/organizations/organizations", "organizations", params={"query": cql}, page_size=100)
        for org in orgs:
            out["vendors_by_id"][org["id"]] = {
                "id": org["id"],
                "code": org.get("code"),
                "name": org.get("name"),
                "status": org.get("status"),
            }
    print(f"  -> fetched {len(out['vendors_by_id'])} vendors")

    os.makedirs(DATA_DIR, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Saved deep probe to {OUT_PATH}")


if __name__ == "__main__":
    main()
