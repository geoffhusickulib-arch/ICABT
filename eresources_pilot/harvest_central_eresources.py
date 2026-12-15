import json
import os
import ssl
import time
import urllib.request
import urllib.parse
import urllib.error
from concurrent.futures import ThreadPoolExecutor

SSL_CTX = ssl._create_unverified_context()
CONFIG_FILE = os.path.expanduser("~/.folio_harvester_config.json")
PILOT_DIR = os.path.dirname(os.path.abspath(__file__))
ICABT_ROOT = os.path.dirname(PILOT_DIR)
OUT_FILE = os.path.join(PILOT_DIR, "folio_central_eresources_full.json")

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
    cfg = json.load(f)

BASE = cfg.get("api_base_url", "https://api-ku.folio.ebsco.com").rstrip("/")
TENANT = cfg.get("tenant_id", "fs00001272")
TOKEN = cfg.get("auth_token", "")

def folio_get(path, accept="application/json"):
    url = BASE + path
    req = urllib.request.Request(url)
    req.add_header("x-okapi-tenant", TENANT)
    req.add_header("x-okapi-token", TOKEN)
    req.add_header("Cookie", f"folioAccessToken={TOKEN}")
    req.add_header("Accept", accept)
    try:
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")[:250]
    except Exception as e:
        return -1, str(e)

def fetch_all_cql(endpoint, record_key, cql, page_size=500):
    all_recs = []
    offset = 0
    total = None
    while True:
        q = urllib.parse.quote(cql)
        st, dt = folio_get(f"{endpoint}?query={q}&limit={page_size}&offset={offset}")
        if st != 200 or not isinstance(dt, dict):
            print(f"  WARN {endpoint} offset={offset}: status={st} {str(dt)[:120]}")
            break
        recs = dt.get(record_key) or []
        if total is None:
            total = dt.get("totalRecords", len(recs))
        all_recs.extend(recs)
        if len(recs) < page_size or len(all_recs) >= total:
            break
        offset += page_size
    return all_recs, total or len(all_recs)

t0 = time.time()
with open(os.path.join(ICABT_ROOT, "budget_data", "finance_probe_results.json")) as f:
    fp = json.load(f)

funds = fp["endpoints"]["funds"]["records"]
fund_id_by_code = {fu["code"]: fu["id"] for fu in funds}
fund_code_by_id = {fu["id"]: fu["code"] for fu in funds}

CENTRAL_CODES = ["DBASE", "JRNLPKG", "STREAM", "OPEN", "PPDEBA", "EDDA", "PPDFLIST", "GENPER"]

print("=== 1. FETCHING ALL CENTRAL E-RESOURCE FUND PO LINES ===")
central_pols = {}
all_po_ids = set()
all_pol_ids = set()

for code in CENTRAL_CODES:
    fid = fund_id_by_code.get(code)
    if not fid:
        continue
    recs, tot = fetch_all_cql("/orders/order-lines", "poLines", f'fundDistribution=="*{fid}*"', page_size=500)
    central_pols[code] = recs
    for r in recs:
        if r.get("purchaseOrderId"):
            all_po_ids.add(r["purchaseOrderId"])
        if r.get("id"):
            all_pol_ids.add(r["id"])
    print(f"  {code:10s}: fetched {len(recs)} / {tot} PO lines ({time.time()-t0:.1f}s)")

print(f"\n=== 2. FETCHING TRANSACTIONS & INVOICE LINES FOR CENTRAL FUNDS ===")
central_txns = {}
central_inv_lines = {}
for code in CENTRAL_CODES:
    fid = fund_id_by_code.get(code)
    if not fid:
        continue
    txns, t_tot = fetch_all_cql("/finance/transactions", "transactions", f'fromFundId=="{fid}" or toFundId=="{fid}"', page_size=500)
    central_txns[code] = txns
    invs, i_tot = fetch_all_cql("/invoice/invoice-lines", "invoiceLines", f'fundDistributions=="*{fid}*"', page_size=500)
    central_inv_lines[code] = invs
    print(f"  {code:10s}: {len(txns)}/{t_tot} txns | {len(invs)}/{i_tot} invoice lines ({time.time()-t0:.1f}s)")

print(f"\n=== 3. FETCHING PURCHASE ORDERS ({len(all_po_ids)} unique POs) ===")
po_list = sorted(all_po_ids)
po_chunks = [po_list[i:i+40] for i in range(0, len(po_list), 40)]
pos_by_id = {}
vendor_ids = set()

def fetch_po_chunk(chunk):
    cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
    recs, _ = fetch_all_cql("/orders/composite-orders", "purchaseOrders", cql, page_size=100)
    return recs

with ThreadPoolExecutor(max_workers=6) as ex:
    for recs in ex.map(fetch_po_chunk, po_chunks):
        for po in recs:
            pos_by_id[po["id"]] = {
                "id": po.get("id"),
                "poNumber": po.get("poNumber"),
                "orderType": po.get("orderType"),
                "workflowStatus": po.get("workflowStatus"),
                "vendor": po.get("vendor"),
                "dateOrdered": po.get("dateOrdered"),
                "ongoing": po.get("ongoing"),
            }
            if po.get("vendor"):
                vendor_ids.add(po["vendor"])

# Also collect accessProvider vendor IDs from PO lines
for recs in central_pols.values():
    for r in recs:
        ap = (r.get("eresource") or {}).get("accessProvider")
        if ap:
            vendor_ids.add(ap)

print(f"  Fetched {len(pos_by_id)} POs, {len(vendor_ids)} unique vendors ({time.time()-t0:.1f}s)")

print(f"\n=== 4. FETCHING VENDORS ({len(vendor_ids)}) ===")
v_list = sorted(vendor_ids)
v_chunks = [v_list[i:i+40] for i in range(0, len(v_list), 40)]
vendors_by_id = {}

def fetch_v_chunk(chunk):
    cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
    recs, _ = fetch_all_cql("/organizations/organizations", "organizations", cql, page_size=100)
    return recs

with ThreadPoolExecutor(max_workers=6) as ex:
    for recs in ex.map(fetch_v_chunk, v_chunks):
        for v in recs:
            vendors_by_id[v["id"]] = {
                "id": v.get("id"),
                "name": v.get("name"),
                "code": v.get("code"),
                "status": v.get("status"),
            }
print(f"  Fetched {len(vendors_by_id)} vendors ({time.time()-t0:.1f}s)")

print("\n=== 5. FETCHING ALL INVOICES FOR CENTRAL INVOICE LINES ===")
inv_ids = set()
for recs in central_inv_lines.values():
    for il in recs:
        if il.get("invoiceId"):
            inv_ids.add(il["invoiceId"])
inv_list = sorted(inv_ids)
inv_chunks = [inv_list[i:i+40] for i in range(0, len(inv_list), 40)]
invoices_by_id = {}

def fetch_inv_chunk(chunk):
    cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
    recs, _ = fetch_all_cql("/invoice/invoices", "invoices", cql, page_size=100)
    return recs

with ThreadPoolExecutor(max_workers=6) as ex:
    for recs in ex.map(fetch_inv_chunk, inv_chunks):
        for inv in recs:
            invoices_by_id[inv["id"]] = {
                "id": inv.get("id"),
                "vendorInvoiceNo": inv.get("vendorInvoiceNo"),
                "status": inv.get("status"),
                "invoiceDate": inv.get("invoiceDate"),
                "paymentDate": inv.get("paymentDate"),
                "vendorId": inv.get("vendorId"),
                "total": inv.get("total"),
            }
print(f"  Fetched {len(invoices_by_id)} invoices ({time.time()-t0:.1f}s)")

print("\n=== 6. FETCHING FULL DETAILS OF ALL 11 CUSTOM EHOLDINGS PACKAGES ===")
with open(os.path.join(PILOT_DIR, "folio_eresource_deep_audit.json")) as f:
    deep = json.load(f)
custom_pkgs = [p for p in deep.get("eholdings_selected_packages", []) if p.get("isCustom")]
custom_pkg_samples = {}
for cp in custom_pkgs:
    pid = cp["id"]
    st, dt = folio_get(f"/eholdings/packages/{pid}/resources?filter%5Bselected%5D=true&count=25", accept="application/vnd.api+json")
    if st == 200 and isinstance(dt, dict):
        titles = [(x.get("attributes", {}).get("name"), x.get("attributes", {}).get("publicationType"), x.get("attributes", {}).get("url")) for x in (dt.get("data") or [])]
        custom_pkg_samples[pid] = {"name": cp["name"], "total": (dt.get("meta") or {}).get("totalResults"), "sample_titles": titles}
        print(f"  Custom pkg '{cp['name']}': {custom_pkg_samples[pid]['total']} titles")

out = {
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    "central_pols": central_pols,
    "central_txns": central_txns,
    "central_inv_lines": central_inv_lines,
    "pos_by_id": pos_by_id,
    "vendors_by_id": vendors_by_id,
    "invoices_by_id": invoices_by_id,
    "custom_pkg_samples": custom_pkg_samples,
}
with open(OUT_FILE, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
print(f"\nDONE in {time.time()-t0:.1f}s! Saved to {OUT_FILE}")
