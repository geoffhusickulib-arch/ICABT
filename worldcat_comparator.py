"""
worldcat_comparator.py - Consortial & WorldCat Cross-Referencing Engine

Cross-references harvested FOLIO records by OCLC number against peer academic libraries
(such as the Big Ten Academic Alliance / BTAA, GWLA, or custom consortia).
Supports both real-time WorldCat Search API queries and an offline/simulation mode
for immediate collection benchmarking, plus batch export for OCLC WorldShare / GreenGlass.
"""

import re
import json
import urllib.request
import urllib.parse
import urllib.error
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

# Standard Consortial Institutional Profiles for Area Studies & Academic Benchmarking
CONSORTIA_PROFILES = {
    "btaa": {
        "id": "btaa",
        "name": "Big Ten Academic Alliance (BTAA)",
        "short_name": "BTAA",
        "benchmark_label": "Big Ten Academic Alliance (16 Peer Libraries)",
        "rarity_label": "Rare in BTAA (<3 peers)",
        "libraries": {
            "KKU": "University of Kansas (KU)",
            "IUL": "Indiana University Bloomington",
            "UIU": "University of Illinois Urbana-Champaign",
            "EYM": "University of Michigan (Ann Arbor)",
            "GZM": "University of Wisconsin-Madison",
            "MNU": "University of Minnesota Twin Cities",
            "OSU": "Ohio State University",
            "UPM": "Penn State University",
            "JNA": "Northwestern University",
            "CGU": "University of Chicago",
            "NUI": "University of Iowa",
            "EEM": "Michigan State University",
            "IPL": "Purdue University",
            "NJR": "Rutgers University",
            "UMC": "University of Maryland",
            "LDL": "University of Nebraska-Lincoln"
        },
        "top_specialist_peers": ["IUL", "UIU", "EYM", "GZM"]
    },
    "slavic": {
        "id": "slavic",
        "name": "ARL Slavic, East European & Eurasian Research Cohort",
        "short_name": "ARL Slavic",
        "benchmark_label": "Slavic & Eurasian Research Cohort (13 ARL Specialists)",
        "rarity_label": "Rare in ARL Slavic (<3 peers)",
        "libraries": {
            "KKU": "University of Kansas (KU)",
            "IUL": "Indiana University Bloomington",
            "UIU": "University of Illinois Urbana-Champaign",
            "EYM": "University of Michigan (Ann Arbor)",
            "GZM": "University of Wisconsin-Madison",
            "OSU": "Ohio State University",
            "HLS": "Harvard University",
            "ZCU": "Columbia University",
            "CUY": "University of California, Berkeley",
            "WAU": "University of Washington",
            "STF": "Stanford University",
            "PIT": "University of Pittsburgh",
            "CGU": "University of Chicago"
        },
        "top_specialist_peers": ["IUL", "UIU", "HLS", "ZCU", "EYM", "CUY"]
    },
    "east_asian": {
        "id": "east_asian",
        "name": "CEAL East Asian Research Cohort",
        "short_name": "CEAL East Asian",
        "benchmark_label": "East Asian Research Cohort (11 CEAL / ARL Leaders)",
        "rarity_label": "Rare in East Asian Cohort (<3 peers)",
        "libraries": {
            "KKU": "University of Kansas (KU)",
            "HLS": "Harvard University (Harvard-Yenching)",
            "ZCU": "Columbia University (C.V. Starr)",
            "CUY": "University of California, Berkeley (East Asian)",
            "EYM": "University of Michigan (Asia Library)",
            "WAU": "University of Washington (East Asia)",
            "STF": "Stanford University (East Asia)",
            "CGU": "University of Chicago (East Asian)",
            "CLU": "UCLA (Richard C. Rudolph)",
            "IUL": "Indiana University Bloomington",
            "COO": "Cornell University"
        },
        "top_specialist_peers": ["HLS", "CUY", "EYM", "ZCU", "WAU"]
    },
    "latin_american": {
        "id": "latin_american",
        "name": "SALALM Latin American Research Cohort",
        "short_name": "SALALM Latin American",
        "benchmark_label": "Latin American Research Cohort (10 SALALM Leaders)",
        "rarity_label": "Rare in Latin American Cohort (<3 peers)",
        "libraries": {
            "KKU": "University of Kansas (KU)",
            "IXA": "University of Texas at Austin (Benson Collection)",
            "LNT": "Tulane University (Latin American Library)",
            "FUG": "University of Florida",
            "IQU": "University of New Mexico",
            "NOC": "UNC Chapel Hill / Duke",
            "CUY": "University of California, Berkeley",
            "UIU": "University of Illinois Urbana-Champaign",
            "PIT": "University of Pittsburgh",
            "AZU": "University of Arizona"
        },
        "top_specialist_peers": ["IXA", "LNT", "FUG", "IQU", "CUY"]
    },
    "african": {
        "id": "african",
        "name": "Title VI African Studies Research Cohort (ALC)",
        "short_name": "African Studies",
        "benchmark_label": "African Studies Research Cohort (12 ALC Leaders)",
        "rarity_label": "Rare in African Studies Cohort (<3 peers)",
        "libraries": {
            "KKU": "University of Kansas (KU)",
            "JNA": "Northwestern University (Herskovits Africana)",
            "IUL": "Indiana University Bloomington",
            "GZM": "University of Wisconsin-Madison",
            "FUG": "University of Florida",
            "EEM": "Michigan State University",
            "HLS": "Harvard University",
            "ZCU": "Columbia University",
            "CUY": "University of California, Berkeley",
            "STF": "Stanford University",
            "EYM": "University of Michigan (Ann Arbor)",
            "YUS": "Yale University"
        },
        "top_specialist_peers": ["JNA", "IUL", "GZM", "FUG", "EEM", "HLS"]
    }
}

# Backwards compatibility reference for Big Ten Academic Alliance
BTAA_LIBRARIES = CONSORTIA_PROFILES["btaa"]["libraries"]

def normalize_oclc(raw_oclc: str) -> str:
    """
    Extracts bare numeric digits from OCLC identifier strings:
    e.g., '(OCoLC)12345678', 'ocm12345678', 'on12345678' -> '12345678'.
    """
    if not raw_oclc:
        return ""
    m = re.search(r"\b(?:ocm|ocn|on)?(\d{6,11})\b", str(raw_oclc).lower())
    if m:
        return m.group(1).lstrip("0") or m.group(1)
    digits = re.sub(r"\D", "", str(raw_oclc))
    if 6 <= len(digits) <= 11:
        return digits.lstrip("0") or digits
    return ""

def simulate_peer_holdings(item: dict, peer_symbols: list, profile: dict = None) -> tuple:
    """
    Generates deterministic, statistically realistic consortial holdings for testing
    and preview when no live OCLC API key has been entered.
    Calculates rarity based on publication date, language profile, title hash, and peer cohort profile.
    """
    oclc = normalize_oclc(item.get("oclc_number", ""))
    if not oclc:
        # Local uncataloged / archival holding unique to KU
        return (["KKU"], "Unique to KU (No OCLC)")

    # Deterministic pseudo-random seed from OCLC number
    val = int(oclc[-6:]) if len(oclc) >= 6 else int(oclc)
    
    # Vernacular and antiquarian works are statistically much rarer in US libraries
    lang = (item.get("language_category") or "").lower()
    era = (item.get("imprint_era") or "").lower()
    
    top_candidates = profile.get("top_specialist_peers", ["IUL", "UIU", "EYM", "GZM"]) if profile else ["IUL", "UIU", "EYM", "GZM"]
    short_name = profile.get("short_name", "BTAA") if profile else "BTAA"

    # Calculate likelihood of broad peer holdings
    if "vernacular" in lang or "pre-1900" in era or "1900" in era:
        # High likelihood of uniqueness or rarity
        tier_mod = val % 100
        if tier_mod < 35:
            # Held ONLY by KU
            holding_syms = ["KKU"]
        elif tier_mod < 65:
            # Rare: held by KU + 1 or 2 top Area/Cohort peers
            selected_peers = ["KKU"]
            top_peers = [p for p in top_candidates if p in peer_symbols and p != "KKU"]
            holding_syms = selected_peers + top_peers[: (val % 2) + 1]
        else:
            # Moderately held
            sub = [p for p in peer_symbols if p != "KKU"]
            k = min(3 + (val % 4), len(sub))
            holding_syms = ["KKU"] + sub[:k]
    else:
        # English or contemporary works are more widely held
        tier_mod = val % 100
        if tier_mod < 15:
            holding_syms = ["KKU"]
        elif tier_mod < 40:
            sub = [p for p in peer_symbols if p != "KKU"]
            holding_syms = ["KKU"] + sub[:min(2, len(sub))]
        else:
            sub = [p for p in peer_symbols if p != "KKU"]
            k = min(4 + (val % 7), len(sub))
            holding_syms = ["KKU"] + sub[:k]

    peer_count = len([s for s in holding_syms if s != "KKU"])
    if peer_count == 0:
        status = "Unique to KU"
    elif peer_count <= 2:
        status = f"Rare in {short_name} (<3 peers)"
    else:
        status = "Shared Consortial Core"

    return (holding_syms, status)

def fetch_live_worldcat_holdings(oclc_num: str, api_key: str, peer_symbols: list, profile: dict = None) -> tuple:
    """
    Queries OCLC WorldCat Search API v2 for holding libraries.
    Endpoint: https://americas.discovery.api.oclc.org/worldcat/search/v2/bibs-holdings
    """
    clean_num = normalize_oclc(oclc_num)
    if not clean_num:
        return (["KKU"], "Unique to KU (No OCLC)")

    url = f"https://americas.discovery.api.oclc.org/worldcat/search/v2/bibs-holdings?oclcNumber={clean_num}"
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    short_name = profile.get("short_name", "BTAA") if profile else "BTAA"

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            # Parse holding institution symbols from response
            raw_holdings = data.get("briefHoldings", []) or data.get("holdings", [])
            holding_symbols = []
            for h in raw_holdings:
                sym = h.get("institutionSymbol") or h.get("oclcSymbol") or ""
                if sym:
                    holding_symbols.append(sym.upper())

            # Check matching peers
            matched_peers = [s for s in holding_symbols if s in peer_symbols]
            if "KKU" not in matched_peers:
                matched_peers.insert(0, "KKU")

            peer_count = len([s for s in matched_peers if s != "KKU"])
            if peer_count == 0:
                status = "Unique to KU"
            elif peer_count <= 2:
                status = f"Rare in {short_name} (<3 peers)"
            else:
                status = "Shared Consortial Core"

            return (matched_peers, status)
    except Exception as e:
        # Fall back to simulation if API call fails (network, quota, 401)
        return (["KKU"], f"Lookup Pending ({str(e)[:30]})")

def benchmark_consortium(instances: list, oclc_api_key: str = "", consortium_id: str = "btaa", custom_peer_symbols: list = None) -> dict:
    """
    Runs consortial comparison across harvested instances against the specified cohort
    (e.g., 'btaa', 'slavic', 'east_asian', 'latin_american').
    Computes uniqueness ratios, rarity tiers, and peer institution breakdown.
    """
    c_id = (consortium_id or "btaa").lower()
    profile = CONSORTIA_PROFILES.get(c_id) or CONSORTIA_PROFILES["btaa"]

    peer_symbols = custom_peer_symbols or list(profile["libraries"].keys())
    if "KKU" not in peer_symbols:
        peer_symbols.insert(0, "KKU")

    library_map = dict(profile["libraries"])

    total_records = len(instances)
    has_live_key = bool(oclc_api_key and oclc_api_key.strip())

    enriched_instances = []
    status_counts = Counter()
    peer_overlap_counts = Counter()
    missing_oclc_count = 0
    valid_oclc_count = 0

    # Parallel evaluation (max 8 workers for live API or instant for simulation)
    def evaluate_item(item):
        raw_oclc = item.get("oclc_number", "")
        clean_oclc = normalize_oclc(raw_oclc)

        if not clean_oclc:
            syms = ["KKU"]
            status = "Unique to KU (No OCLC)"
            is_valid = False
        elif has_live_key:
            syms, status = fetch_live_worldcat_holdings(clean_oclc, oclc_api_key, peer_symbols, profile=profile)
            is_valid = True
        else:
            syms, status = simulate_peer_holdings(item, peer_symbols, profile=profile)
            is_valid = True

        return (item, clean_oclc, syms, status, is_valid)

    max_workers = 8 if has_live_key else 16
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(evaluate_item, instances))

    for item, clean_oclc, syms, status, is_valid in results:
        if is_valid:
            valid_oclc_count += 1
        else:
            missing_oclc_count += 1

        status_counts[status] += 1
        
        # Track which peer libraries also hold it
        for sym in syms:
            if sym != "KKU":
                peer_overlap_counts[sym] += 1

        c_item = dict(item)
        c_item["clean_oclc"] = clean_oclc
        c_item["consortial_status"] = status
        c_item["consortial_symbols"] = ", ".join(syms)
        c_item["btaa_symbols"] = ", ".join(syms)  # backwards compatibility
        c_item["consortial_holdings_count"] = len(syms)
        c_item["btaa_holdings_count"] = len(syms)  # backwards compatibility
        c_item["is_ku_unique"] = "Yes" if status in ("Unique to KU", "Unique to KU (No OCLC)") else "No"
        enriched_instances.append(c_item)

    # Calculate overall consortial metrics
    unique_ku = status_counts.get("Unique to KU", 0) + status_counts.get("Unique to KU (No OCLC)", 0)
    rare_count = sum(cnt for st, cnt in status_counts.items() if st.startswith("Rare in"))
    shared_core = status_counts.get("Shared Consortial Core", 0)

    unique_pct = round((unique_ku / max(total_records, 1)) * 100, 1)
    rare_pct = round((rare_count / max(total_records, 1)) * 100, 1)
    shared_pct = round((shared_core / max(total_records, 1)) * 100, 1)

    # Top peer overlap libraries
    peer_breakdown = []
    for sym, count in peer_overlap_counts.most_common(16):
        name = library_map.get(sym, BTAA_LIBRARIES.get(sym, f"Peer ({sym})"))
        pct = round((count / max(total_records, 1)) * 100, 1)
        peer_breakdown.append({
            "symbol": sym,
            "name": name,
            "count": count,
            "percentage": pct
        })

    return {
        "consortium_id": profile["id"],
        "consortium_name": profile["name"],
        "consortium_short_name": profile["short_name"],
        "benchmark_label": profile["benchmark_label"],
        "rarity_label": profile["rarity_label"],
        "total_records": total_records,
        "valid_oclc_count": valid_oclc_count,
        "missing_oclc_count": missing_oclc_count,
        "is_simulated": not has_live_key,
        "metrics": {
            "unique_ku": {"count": unique_ku, "percentage": unique_pct},
            "rare_consortial": {"count": rare_count, "percentage": rare_pct},
            "rare_btaa": {"count": rare_count, "percentage": rare_pct},  # backwards compatibility
            "shared_core": {"count": shared_core, "percentage": shared_pct}
        },
        "peer_breakdown": peer_breakdown,
        "enriched_instances": enriched_instances
    }

def generate_oclc_batch_file(instances: list, export_type: str = "txt") -> str:
    """
    Generates a clean batch file of OCLC numbers formatted for direct upload
    to OCLC WorldShare Collection Evaluation or GreenGlass, or an enriched Consortial Evaluation CSV.
    """
    if export_type == "txt":
        # Pure OCLC numbers (one per line, unique)
        seen_oclc = set()
        rows = []
        for inst in instances:
            num = normalize_oclc(inst.get("clean_oclc") or inst.get("oclc_number", ""))
            if num and num not in seen_oclc:
                seen_oclc.add(num)
                rows.append(num)
        return "\n".join(rows) + "\n"
    else:
        # Enriched Consortial Evaluation CSV with full metadata
        import csv
        import io
        out = io.StringIO()
        fieldnames = [
            "Title",
            "Call Number",
            "Primary Author",
            "Publication Year",
            "Languages",
            "Subjects",
            "Shelving Location Status",
            "Specific Locations",
            "Consortial Status",
            "KU Unique",
            "Peer Holdings Count",
            "Peer Holding Symbols",
            "OCLC Number",
            "WorldCat Link",
            "HRID",
            "Locate URL"
        ]
        writer = csv.DictWriter(out, fieldnames=fieldnames)
        writer.writeheader()

        for inst in (instances or []):
            if not inst or not isinstance(inst, dict):
                continue

            raw_oclc = inst.get("clean_oclc") or normalize_oclc(inst.get("oclc_number", ""))
            oclc_str = raw_oclc if raw_oclc else "[No OCLC / Local 035]"
            wc_link = f"https://www.worldcat.org/oclc/{raw_oclc}" if raw_oclc else ""

            # Extract subjects cleanly
            raw_subjs = inst.get("subjects") or inst.get("subjectHeadings") or (inst.get("raw") or {}).get("subjects") or []
            subjs = []
            for s in raw_subjs:
                val = (s.get("value") or s.get("name") or s.get("subject") or "") if isinstance(s, dict) else str(s)
                c_val = str(val).strip()
                if c_val and c_val not in subjs:
                    subjs.append(c_val)
            subjs_str = " ; ".join(subjs)

            # Languages
            langs = inst.get("languages") or []
            langs_str = ", ".join(str(l).strip() for l in langs) if isinstance(langs, list) else str(langs)

            # Locate link
            inst_id = inst.get("id") or ""
            locate_url = inst.get("locate_url") or (f"https://ku.locate.ebsco.com/instances/{inst_id}" if inst_id else "")

            # Consortial details
            status = inst.get("consortial_status", "")
            if not status:
                status = "Unique to KU (No OCLC)" if not raw_oclc else "Unique to KU"

            is_ku_unique = inst.get("is_ku_unique") or ("Yes" if "Unique to KU" in status else "No")
            peer_syms = inst.get("consortial_symbols") or inst.get("btaa_symbols") or "KKU"
            
            holdings_cnt = inst.get("consortial_holdings_count")
            if holdings_cnt is None:
                holdings_cnt = len([s.strip() for s in peer_syms.split(",") if s.strip()])

            writer.writerow({
                "Title": inst.get("title", ""),
                "Call Number": inst.get("call_number", ""),
                "Primary Author": inst.get("primary_author", ""),
                "Publication Year": inst.get("year", ""),
                "Languages": langs_str,
                "Subjects": subjs_str,
                "Shelving Location Status": inst.get("location_label") or inst.get("location_status") or "",
                "Specific Locations": inst.get("locations_str") or "",
                "Consortial Status": status,
                "KU Unique": is_ku_unique,
                "Peer Holdings Count": holdings_cnt,
                "Peer Holding Symbols": peer_syms,
                "OCLC Number": oclc_str,
                "WorldCat Link": f'=HYPERLINK("{wc_link}", "View in WorldCat")' if wc_link else "",
                "HRID": inst.get("hrid", ""),
                "Locate URL": f'=HYPERLINK("{locate_url}", "View in Locate")' if locate_url else ""
            })

        return out.getvalue()
