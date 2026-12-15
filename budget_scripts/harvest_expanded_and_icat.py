#!/usr/bin/env python3
"""
Harvest:
1. Transactions, Order Lines, Parent POs, Vendors for added International areas:
   FRITA, FRITA_COM, MIDDLE, MIDDLE_COM, GLOBAL, zHUMC_COM, zSUMM_COM
2. Invoice lines for ALL 9 International areas + shared endowments
3. Inventory Instance records (+ lookup tables) for ALL linked instanceIds across all 9 areas
"""

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
CONFIG_PATH = os.path.expanduser("~/.folio_harvester_config.json")
BASE_PATH = os.path.join(DATA_DIR, "finance_probe_results.json")
DEEP_PATH = os.path.join(DATA_DIR, "intl_deep_probe.json")
OUT_PATH = os.path.join(DATA_DIR, "intl_icat_enriched.json")

ADDED_CODES = [
    "FRITA", "FRITA_COM",
    "MIDDLE", "MIDDLE_COM",
    "GLOBAL",
    "zHUMC_COM", "zSUMM_COM",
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
            time.sleep(0.03)


def main():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    with open(BASE_PATH, "r", encoding="utf-8") as f:
        base = json.load(f)
    with open(DEEP_PATH, "r", encoding="utf-8") as f:
        deep = json.load(f)

    client = FolioClient(cfg)

    # Quick auth check
    st, _ = client.get("/finance/fiscal-years", {"limit": 1})
    if st == 401:
        print("AUTH_EXPIRED_401", file=sys.stderr)
        sys.exit(41)
    elif st != 200:
        print(f"AUTH_CHECK_FAILED HTTP {st}", file=sys.stderr)
        sys.exit(1)
    print("Auth check OK (HTTP 200)!", flush=True)

    funds_by_code = {f["code"]: f for f in base["endpoints"]["funds"]["records"]}

    out = {
        "timestamp": datetime.now().isoformat(),
        "added_transactions_by_code": {},
        "added_order_lines_by_code": {},
        "added_purchase_orders_by_id": {},
        "added_vendors_by_id": {},
        "invoice_lines_by_code": {},
        "lookups": {},
        "instances_by_id": {},
    }

    # 1. Added funds transactions & order lines
    new_po_ids = set()
    for code in ADDED_CODES:
        fund = funds_by_code.get(code)
        if not fund:
            continue
        fid = fund["id"]
        st, txs, tot, err = client.get_all("/finance/transactions", "transactions", params={"query": f'fromFundId=="{fid}" or toFundId=="{fid}"'}, page_size=500)
        print(f"  [{code:<10}] transactions -> HTTP {st}, {len(txs)}/{tot}", flush=True)
        if st == 401:
            print("AUTH_EXPIRED_401", file=sys.stderr)
            sys.exit(41)
        out["added_transactions_by_code"][code] = {"status": st, "totalRecords": tot, "records": txs}

        st2, pols, tot2, err2 = client.get_all("/orders/order-lines", "poLines", params={"query": f'fundDistribution="\\"{fid}\\""'}, page_size=500)
        if st2 != 200 or tot2 == 0:
            st2, pols, tot2, err2 = client.get_all("/orders/order-lines", "poLines", params={"query": f'fundDistribution=="*{fid}*"'}, page_size=500)
        print(f"  [{code:<10}] order-lines  -> HTTP {st2}, {len(pols)}/{tot2}", flush=True)
        out["added_order_lines_by_code"][code] = {"status": st2, "totalRecords": tot2, "records": pols}
        for p in pols:
            pid = p.get("purchaseOrderId")
            if pid and pid not in deep["purchase_orders_by_id"]:
                new_po_ids.add(pid)

    # 2. Fetch new parent POs and vendors
    po_list = list(new_po_ids)
    new_vendor_ids = set()
    print(f"Fetching {len(po_list)} new parent POs ...", flush=True)
    for i in range(0, len(po_list), 40):
        chunk = po_list[i:i+40]
        cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
        st, pos, tot, err = client.get_all("/orders-storage/purchase-orders", "purchaseOrders", params={"query": cql}, page_size=100)
        if st != 200:
            st, pos, tot, err = client.get_all("/orders/composite-orders", "purchaseOrders", params={"query": cql}, page_size=100)
        for po in pos:
            out["added_purchase_orders_by_id"][po["id"]] = {
                "id": po["id"],
                "poNumber": po.get("poNumber"),
                "orderType": po.get("orderType"),
                "workflowStatus": po.get("workflowStatus"),
                "vendor": po.get("vendor"),
                "dateOrdered": po.get("dateOrdered"),
            }
            v = po.get("vendor")
            if v and v not in deep["vendors_by_id"]:
                new_vendor_ids.add(v)

    v_list = list(new_vendor_ids)
    print(f"Fetching {len(v_list)} new vendors ...", flush=True)
    for i in range(0, len(v_list), 40):
        chunk = v_list[i:i+40]
        cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
        st, orgs, tot, err = client.get_all("/organizations/organizations", "organizations", params={"query": cql}, page_size=100)
        for org in orgs:
            out["added_vendors_by_id"][org["id"]] = {
                "id": org["id"],
                "code": org.get("code"),
                "name": org.get("name"),
                "status": org.get("status"),
            }

    # 3. Lookup tables for Inventory
    for name, path, lk in [
        ("instance_types", "/instance-types", "instanceTypes"),
        ("instance_formats", "/instance-formats", "instanceFormats"),
        ("modes_of_issuance", "/modes-of-issuance", "issuanceModes"),
        ("classification_types", "/classification-types", "classificationTypes"),
    ]:
        st, items, tot, _ = client.get_all(path, lk, page_size=500)
        print(f"Lookup {path} -> HTTP {st}, count={len(items)}", flush=True)
        out["lookups"][name] = items

    # 4. Collect ALL unique instanceIds across ALL deep + added order lines
    all_instance_ids = set()
    for code, obj in deep["order_lines_by_code"].items():
        for p in obj["records"]:
            if p.get("instanceId"):
                all_instance_ids.add(p["instanceId"])
    for code, obj in out["added_order_lines_by_code"].items():
        for p in obj["records"]:
            if p.get("instanceId"):
                all_instance_ids.add(p["instanceId"])

    inst_list = sorted(all_instance_ids)
    print(f"Fetching {len(inst_list)} unique Inventory Instances in batches of 40 ...", flush=True)

    def fetch_inst_chunk(chunk):
        cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
        st, recs, tot, err = client.get_all("/inventory/instances", "instances", params={"query": cql}, page_size=100)
        if st == 401:
            return 401, []
        trimmed = []
        for r in recs:
            trimmed.append({
                "id": r.get("id"),
                "hrid": r.get("hrid"),
                "title": r.get("title"),
                "languages": r.get("languages", []),
                "instanceTypeId": r.get("instanceTypeId"),
                "instanceFormatIds": r.get("instanceFormatIds", []),
                "modeOfIssuanceId": r.get("modeOfIssuanceId"),
                "classifications": r.get("classifications", []),
                "publication": r.get("publication", []),
                "subjects": r.get("subjects", [])[:5],
                "source": r.get("source"),
            })
        return st, trimmed

    chunks = [inst_list[i:i+40] for i in range(0, len(inst_list), 40)]
    done_cnt = 0
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(fetch_inst_chunk, c) for c in chunks]
        for fut in as_completed(futs):
            st, recs = fut.result()
            if st == 401:
                print("AUTH_EXPIRED_401 during instance fetch", file=sys.stderr)
                sys.exit(41)
            for r in recs:
                out["instances_by_id"][r["id"]] = r
            done_cnt += 1
            if done_cnt % 15 == 0 or done_cnt == len(chunks):
                print(f"  Instance batches: {done_cnt}/{len(chunks)} (fetched {len(out['instances_by_id'])} instances)", flush=True)

    # 5. Also fetch invoice lines for all 25 target funds (super useful for actual paid spend per POL/vendor!)
    all_codes = list(deep["order_lines_by_code"].keys()) + ADDED_CODES
    print(f"Fetching invoice lines for {len(all_codes)} funds ...", flush=True)
    for code in all_codes:
        fund = funds_by_code.get(code)
        if not fund:
            continue
        fid = fund["id"]
        st, ilines, tot, _ = client.get_all("/invoice/invoice-lines", "invoiceLines", params={"query": f'fundDistributions="\\"{fid}\\""'}, page_size=500)
        if st != 200 or tot == 0:
            st, ilines, tot, _ = client.get_all("/invoice/invoice-lines", "invoiceLines", params={"query": f'fundDistributions=="*{fid}*"'}, page_size=500)
        if st == 401:
            print("AUTH_EXPIRED_401 during invoice lines fetch", file=sys.stderr)
            break
        out["invoice_lines_by_code"][code] = {"status": st, "totalRecords": tot, "records": ilines}
        if tot:
            print(f"  [{code:<10}] invoice-lines -> HTTP {st}, {len(ilines)}/{tot}", flush=True)

    os.makedirs(DATA_DIR, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"SUCCESS! Saved enriched dataset to {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
