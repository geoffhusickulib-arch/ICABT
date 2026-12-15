import json
import os
import ssl
import urllib.request
import urllib.parse
import urllib.error

SSL_CTX = ssl._create_unverified_context()
CONFIG_FILE = os.path.expanduser("~/.folio_harvester_config.json")
OUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "folio_eresource_deep_audit.json")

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
        with urllib.request.urlopen(req, timeout=25, context=SSL_CTX) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(body)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")[:250]
    except Exception as e:
        return -1, str(e)

out = {}

# 1. Fetch ALL 1,129 selected eHoldings packages (12 pages x 100)
print("=== 1. FETCHING ALL SELECTED EHOLDINGS PACKAGES ===")
all_pkgs = []
for page in range(1, 15):
    st, dt = folio_get(f"/eholdings/packages?filter%5Bselected%5D=true&count=100&page={page}", accept="application/vnd.api+json")
    if st != 200 or not isinstance(dt, dict):
        print(f"  page {page}: status={st}")
        break
    items = dt.get("data") or []
    if not items:
        break
    for it in items:
        a = it.get("attributes") or {}
        all_pkgs.append({
            "id": it.get("id"),
            "name": a.get("name"),
            "providerName": a.get("providerName"),
            "contentType": a.get("contentType"),
            "selectedCount": a.get("selectedCount"),
            "titleCount": a.get("titleCount"),
            "isCustom": a.get("isCustom"),
            "visibilityHidden": (a.get("visibilityData") or {}).get("isHidden"),
        })
    if len(items) < 100:
        break
print(f"  Total selected eHoldings packages fetched: {len(all_pkgs)}")
out["eholdings_selected_packages"] = all_pkgs

# 2. Sample eHoldings titles & package resources to see exact metadata fields (subjects? language? ISSN? coverage?)
print("\n=== 2. SAMPLING EHOLDINGS TITLES & PACKAGE RESOURCES ===")
st_t, dt_t = folio_get("/eholdings/titles?filter%5Bselected%5D=true&q=Slavic&count=5", accept="application/vnd.api+json")
print(f"  /eholdings/titles?q=Slavic (selected): status={st_t}, total={(dt_t.get('meta') or {}).get('totalResults') if isinstance(dt_t, dict) else dt_t}")
out["eholdings_title_sample"] = dt_t

# Pick a mid-size package to inspect its /resources endpoint
sample_pkg_id = None
for p in all_pkgs:
    nm = (p.get("name") or "").lower()
    if any(k in nm for k in ["east view", "ceeol", "cnki", "airiti", "slavic", "latin", "africa"]) and (p.get("selectedCount") or 0) > 0:
        sample_pkg_id = p["id"]
        print(f"  Inspecting resources of package: {p['name']} ({sample_pkg_id}), selectedCount={p['selectedCount']}")
        break
if not sample_pkg_id and all_pkgs:
    sample_pkg_id = all_pkgs[0]["id"]
if sample_pkg_id:
    st_r, dt_r = folio_get(f"/eholdings/packages/{sample_pkg_id}/resources?filter%5Bselected%5D=true&count=3", accept="application/vnd.api+json")
    print(f"  package resources status={st_r}, total={(dt_r.get('meta') or {}).get('totalResults') if isinstance(dt_r, dict) else dt_r}")
    out["eholdings_pkg_resources_sample"] = dt_r

# 3. Fetch ALL Agreements (185) and Licenses (106)
print("\n=== 3. FETCHING ALL ERM AGREEMENTS & LICENSES ===")
agreements = []
for page in range(1, 5):
    st, dt = folio_get(f"/erm/sas?perPage=100&page={page}&stats=true")
    if st != 200 or not isinstance(dt, dict):
        break
    res = dt.get("results") or []
    if not res:
        break
    for a in res:
        agreements.append({
            "id": a.get("id"),
            "name": a.get("name"),
            "status": (a.get("agreementStatus") or {}).get("label"),
            "startDate": a.get("startDate"),
            "endDate": a.get("endDate"),
            "items_count": len(a.get("items") or []),
            "linkedLicenses": [(ll.get("remoteId_object") or {}).get("name") for ll in (a.get("linkedLicenses") or [])],
            "orgs": [(o.get("org") or {}).get("name") for o in (a.get("orgs") or [])],
            "tags": [t.get("value") for t in (a.get("tags") or [])],
        })
    if len(res) < 100:
        break
print(f"  Total agreements fetched: {len(agreements)}")
out["agreements"] = agreements

licenses = []
for page in range(1, 4):
    st, dt = folio_get(f"/licenses/licenses?perPage=100&page={page}&stats=true")
    if st != 200 or not isinstance(dt, dict):
        break
    res = dt.get("results") or []
    if not res:
        break
    for l in res:
        licenses.append({
            "id": l.get("id"),
            "name": l.get("name"),
            "status": (l.get("status") or {}).get("label"),
            "type": (l.get("type") or {}).get("label"),
            "startDate": l.get("startDate"),
            "endDate": l.get("endDate"),
            "orgs": [(o.get("org") or {}).get("name") for o in (l.get("orgs") or [])],
        })
    if len(res) < 100:
        break
print(f"  Total licenses fetched: {len(licenses)}")
out["licenses"] = licenses

# 4. Inspect the 115,400 Inventory "computer -- online resource" instances by language & sample records!
print("\n=== 4. INVENTORY 'computer -- online resource' (115,400) BY LANGUAGE ===")
FMT_ONLINE = "f5e8210f-7640-459b-a71f-552567f92369"
online_langs = {}
for lang in ["eng", "rus", "chi", "jpn", "kor", "spa", "por", "ger", "fre", "ara", "pol", "ukr", "cze", "heb", "per", "tur", "ita", "swa", "hin", "vie"]:
    q = urllib.parse.quote(f'instanceFormatIds=="{FMT_ONLINE}" and languages=="{lang}"')
    st, dt = folio_get(f"/search/instances?query={q}&limit=5")
    cnt = dt.get("totalRecords", -1) if isinstance(dt, dict) else -1
    samples = []
    if isinstance(dt, dict):
        for inst in (dt.get("instances") or [])[:5]:
            samples.append({
                "id": inst.get("id"),
                "title": inst.get("title"),
                "discoverySuppress": inst.get("discoverySuppress"),
                "source": inst.get("source"),
                "ea": [e.get("uri") for e in (inst.get("electronicAccess") or [])[:2]],
            })
    online_langs[lang] = {"totalRecords": cnt, "samples": samples}
    print(f"  {lang}: {cnt:,}")
out["inventory_online_format_by_lang"] = online_langs

# Also check electronicAccess=* count in /search/instances or discoverySuppress breakdown of those 115,400
for label, qstr in [
    ("online_fmt_unsuppressed", f'instanceFormatIds=="{FMT_ONLINE}" and discoverySuppress=="false"'),
    ("online_fmt_suppressed", f'instanceFormatIds=="{FMT_ONLINE}" and discoverySuppress=="true"'),
    ("online_fmt_has_holdings", f'instanceFormatIds=="{FMT_ONLINE}" and holdings.permanentLocationId=*'),
]:
    q = urllib.parse.quote(qstr)
    st, dt = folio_get(f"/search/instances?query={q}&limit=3")
    cnt = dt.get("totalRecords", -1) if isinstance(dt, dict) else st
    print(f"  {label}: {cnt}")
    out[label] = {"status": st, "totalRecords": cnt, "sample": (dt.get("instances") or [])[:3] if isinstance(dt, dict) else None}

with open(OUT_FILE, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
print(f"\nSaved deep audit to {OUT_FILE}")
