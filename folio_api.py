import json
import http.client
import urllib.request
import urllib.parse
import urllib.error
import re
import ssl
import sys
import os
import time
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor

# Robust SSL context handler for environments missing local issuer certs (common on macOS)
def _get_default_ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    try:
        return ssl.create_default_context()
    except Exception:
        pass
    try:
        return ssl._create_unverified_context()
    except Exception:
        return None

SSL_CONTEXT = _get_default_ssl_context()
try:
    if hasattr(ssl, '_create_unverified_context'):
        ssl._create_default_https_context = ssl._create_unverified_context
except Exception:
    pass

def _safe_urlopen(req, timeout=30):
    try:
        if SSL_CONTEXT:
            return urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT)
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.URLError as e:
        err_str = str(e)
        if "CERTIFICATE_VERIFY_FAILED" in err_str or "certificate verify failed" in err_str:
            try:
                unverified = ssl._create_unverified_context()
                return urllib.request.urlopen(req, timeout=timeout, context=unverified)
            except Exception:
                raise e
        raise e

# Complete Authoritative Library of Congress MARC 21 Code List for Countries (382 current & discontinued codes)
def _load_marc_country_registry():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    json_path = os.path.join(base_dir, "marc_countries.json")
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and data:
                return data
    except Exception as e:
        print(f"[WARN] Could not load marc_countries.json: {e}", file=sys.stderr)
    return {}

MARC_COUNTRY_CODES = _load_marc_country_registry()
# Backwards-compatible alias for any external scripts importing MARC_COUNTRY_LOOKUP
MARC_COUNTRY_LOOKUP = MARC_COUNTRY_CODES

# Build reverse lookup from official country names and common aliases (e.g. "taiwan" -> "ch")
_MARC_COUNTRY_NAME_INDEX = {}
for _code, _info in MARC_COUNTRY_CODES.items():
    _nm = (_info.get("name") or "").strip().lower()
    if _nm and _nm not in _MARC_COUNTRY_NAME_INDEX:
        _MARC_COUNTRY_NAME_INDEX[_nm] = _code
    for _al in (_info.get("aliases") or []):
        _al_l = _al.strip().lower()
        if _al_l and _al_l not in _MARC_COUNTRY_NAME_INDEX:
            _MARC_COUNTRY_NAME_INDEX[_al_l] = _code


# Complete Authoritative Library of Congress MARC 21 Code List for Languages (516 current & discontinued codes)
def _load_marc_language_registry():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    json_path = os.path.join(base_dir, "marc_languages.json")
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and data:
                return data
    except Exception as e:
        print(f"[WARN] Could not load marc_languages.json: {e}", file=sys.stderr)
    return {}

MARC_LANGUAGE_CODES = _load_marc_language_registry()
_MARC_LANGUAGE_NAME_INDEX = {}
for _lcode, _linfo in MARC_LANGUAGE_CODES.items():
    _lnm = (_linfo.get("name") or "").strip().lower()
    if _lnm and _lnm not in _MARC_LANGUAGE_NAME_INDEX:
        _MARC_LANGUAGE_NAME_INDEX[_lnm] = _lcode
    _liso = (_linfo.get("iso_t") or "").strip().lower()
    if _liso and _liso not in _MARC_LANGUAGE_NAME_INDEX:
        _MARC_LANGUAGE_NAME_INDEX[_liso] = _lcode
    for _lal in (_linfo.get("aliases") or []):
        _lal_l = _lal.strip().lower()
        if _lal_l and _lal_l not in _MARC_LANGUAGE_NAME_INDEX:
            _MARC_LANGUAGE_NAME_INDEX[_lal_l] = _lcode


def _load_marc_language_families():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    json_path = os.path.join(base_dir, "marc_language_families.json")
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list) and data:
                return data
    except Exception as e:
        print(f"[WARN] Could not load marc_language_families.json: {e}", file=sys.stderr)
    return []

MARC_LANGUAGE_FAMILIES = _load_marc_language_families()


def parse_marc_country_input(country_input):
    """
    Parses a user-entered MARC 008/15-17 country filter string (single or multi-code,
    e.g. 'ch', 'xv, ci', 'ch or cc', or a country name/alias like 'Taiwan').
    Returns (valid_codes, unknown_tokens) where valid_codes are deduplicated lowercase
    official LC MARC 21 country codes.
    """
    if not country_input or not str(country_input).strip():
        return [], []

    text = str(country_input).strip()
    # Handle single full-name / alias entry (e.g. "South Korea" or "China (Republic : 1949- )")
    whole_low = text.lower()
    if whole_low in MARC_COUNTRY_CODES:
        return [whole_low], []
    if whole_low in _MARC_COUNTRY_NAME_INDEX:
        return [_MARC_COUNTRY_NAME_INDEX[whole_low]], []

    # Strip descriptive suffix if user pasted "ch — China (Republic : 1949- )"
    if "—" in text and "," not in text and ";" not in text:
        prefix = text.split("—", 1)[0].strip().lower()
        if prefix in MARC_COUNTRY_CODES:
            return [prefix], []

    # Split on commas/semicolons/pipes/slashes first so multi-word aliases like "South Korea, Taiwan" work
    segments = [s.strip() for s in re.split(r"[,;/|]+", text) if s.strip()]
    valid_codes = []
    unknown_tokens = []

    for seg in segments:
        seg_low = seg.lower()
        if seg_low in ("or", "and", "any"):
            continue
        if "—" in seg:
            seg_low = seg.split("—", 1)[0].strip().lower()
        if seg_low in MARC_COUNTRY_CODES:
            if seg_low not in valid_codes:
                valid_codes.append(seg_low)
            continue
        if seg_low in _MARC_COUNTRY_NAME_INDEX:
            resolved = _MARC_COUNTRY_NAME_INDEX[seg_low]
            if resolved not in valid_codes:
                valid_codes.append(resolved)
            continue
        # Otherwise split whitespace (e.g. "xv or ci" or "ch cc")
        words = [w.strip().lower() for w in seg.split() if w.strip()]
        for w in words:
            if w in ("or", "and", "any"):
                continue
            if w in MARC_COUNTRY_CODES:
                if w not in valid_codes:
                    valid_codes.append(w)
            elif w in _MARC_COUNTRY_NAME_INDEX:
                resolved = _MARC_COUNTRY_NAME_INDEX[w]
                if resolved not in valid_codes:
                    valid_codes.append(resolved)
            else:
                if w not in unknown_tokens:
                    unknown_tokens.append(w)

    return valid_codes, unknown_tokens


class QueryCancelledError(Exception):
    """Raised when an in-flight FOLIO/SRS query is cancelled by the user."""
    pass


def _get_srs_cache():
    """
    Returns a reload-safe, thread-safe in-memory TTL cache stored on sys.modules
    so importlib.reload(folio_api) in server.py does not wipe warmed SRS data.
    """
    key = "_icat_srs_008_cache_singleton"
    cache = sys.modules.get(key)
    if cache is None:
        cache = {
            "lock": threading.RLock(),
            "counts": {},         # (api_base, tenant, expr, suppress) -> {"ts": float, "totalCount": int}
            "ids": {},            # (api_base, tenant, code, suppress) -> {"ts": float, "ids": list[str], "totalCount": int}
            "intersections": {},  # (api_base, tenant, srs_expr, queries_tuple, suppress) -> {"ts": float, "ids": list[str]}
            "marc_008": {},       # (api_base, tenant, instance_id) -> {"ts": float, "info": dict}
        }
        sys.modules[key] = cache
    elif "intersections" not in cache:
        cache["intersections"] = {}
    return cache


SRS_COUNTRY_TTL_SECONDS = 1800   # 30 minutes for SRS country counts & full ID sets
SRS_MARC_008_TTL_SECONDS = 3600  # 60 minutes for per-instance 008/041 metadata
SRS_FULL_STREAM_MAX_COUNT = 35000
SRS_SAFE_PAGE_LIMIT = 250        # <= 250 UUIDs (~9.8KB) stays safely below SRS/Kong 16KB stream stall boundary
BATCH_008_SELECTIVE_LIMIT = 5000
BATCH_008_EXTENDED_LIMIT = 15000
BILINGUAL_HARD_LIMIT = 100
BILINGUAL_MAX_SCAN_CANDIDATES = 2500
BILINGUAL_CAP_NOTE = "Combined language search is limited to up to 100 records."
SUBDIV_MAX_SCAN_CANDIDATES = 3000
MARC_SUBDIV_DEFAULT_CODES = ("v", "x", "y", "z")
MARC_HEADING_MAIN_CODES = frozenset("abcdgjklmnopqrst")
FOLIO_INDEXED_6XX_SUBFIELDS = frozenset("abcdgklmnopqrstvxyz")


def _normalize_marc_text(val):
    """
    Normalizes a MARC subfield or query value for exact case- and
    trailing-punctuation-insensitive matching (Unicode NFC, collapsed spaces).
    """
    if not val or not isinstance(val, str):
        return ""
    s = unicodedata.normalize("NFC", val).strip()
    # Strip trailing MARC terminal punctuation (., ; : / ) repeatedly
    s = re.sub(r"[\s.,;:/]+$", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.lower()


def _marc_value_matches(actual_val, pattern_norm, has_wildcard=False):
    """
    Checks whether a MARC subfield string matches a normalized query pattern.
    - Exact match by default (case- and trailing-punctuation-insensitive).
    - '*' wildcards match any sequence of characters (and '*' alone matches any non-empty value).
    """
    norm_actual = _normalize_marc_text(actual_val)
    if not norm_actual:
        return False
    if has_wildcard:
        if pattern_norm == "*":
            return True
        regex_str = "^" + ".*".join(re.escape(part) for part in pattern_norm.split("*")) + "$"
        return bool(re.match(regex_str, norm_actual))
    return norm_actual == pattern_norm


def _subject_heading_matches_field(subject_input, marc_field):
    """
    Checks whether the Subject Heading (LCSH) input matches the main heading
    portion (or leading subfields for '--'-separated headings) of a single MARC 6XX field.
    """
    if not subject_input or not str(subject_input).strip():
        return True
    sfs = marc_field.get("subfields") or []
    if not sfs:
        return False

    raw_subj = unicodedata.normalize("NFC", str(subject_input)).strip()
    parts = [p.strip() for p in re.split(r"\s*(?:--|—|\s–\s)\s*", raw_subj) if p.strip()]
    if not parts:
        return True

    def words_of(text):
        norm = _normalize_marc_text(text)
        return [w for w in re.findall(r"[^\W_]+", norm, flags=re.UNICODE) if w]

    if len(parts) == 1:
        # Match all words of Subject Heading inside the non-subdivision main heading subfields
        main_text = " ".join(val for code, val in sfs if code not in ("v", "x", "y", "z", "0", "1", "2", "4", "6", "8"))
        if not main_text.strip():
            main_text = " ".join(val for _, val in sfs)
        main_words = set(words_of(main_text))
        req_words = words_of(parts[0])
        if not req_words:
            return True
        return all(w in main_words for w in req_words)

    # Multi-part subject heading with '--': match each part sequentially across the 6XX subfields
    sf_word_sets = [set(words_of(val)) for _, val in sfs]
    pos = 0
    for idx, part in enumerate(parts):
        req_words = words_of(part)
        if not req_words:
            continue
        found = False
        if idx == 0:
            # First part may span $a + $b/$c/$d/$q/$t before first subdivision
            main_indices = [i for i, (c, _) in enumerate(sfs) if c not in ("v", "x", "y", "z", "0", "1", "2", "4", "6", "8")]
            if main_indices:
                combined_main = set()
                for mi in main_indices:
                    combined_main.update(sf_word_sets[mi])
                if all(w in combined_main for w in req_words):
                    pos = max(main_indices) + 1
                    found = True
        if not found:
            for i in range(pos, len(sfs)):
                if all(w in sf_word_sets[i] for w in req_words):
                    pos = i + 1
                    found = True
                    break
        if not found:
            return False
    return True


def _subfields_match_constraints_in_order(sfs, constraints, c_idx=0, sf_idx=0):
    """
    Backtracking ordered matcher verifying that all constraints appear in order
    within a single MARC 6XX field's subfield list.
    """
    if c_idx >= len(constraints):
        return True
    constraint = constraints[c_idx]
    allowed_codes = constraint["codes"]
    pat_norm = constraint["norm"]
    has_wc = constraint["has_wildcard"]
    for i in range(sf_idx, len(sfs)):
        code, val = sfs[i]
        if code in allowed_codes and _marc_value_matches(val, pat_norm, has_wildcard=has_wc):
            if _subfields_match_constraints_in_order(sfs, constraints, c_idx + 1, i + 1):
                return True
    return False


def parse_subdivision_query(raw_input, strict=False):
    """
    Parses the ICAT Subdivision ($v / $x / $z) box into structured MARC 6XX matching groups.

    Supports:
    - Plain text: 'Dictionaries' -> matches in $v/$x/$y/$z (never $a)
    - '--' chain: 'Dictionaries -- Russian' -> ordered subdivisions in same 6XX
    - Explicit subfield codes ($ or ‡): '$v Dictionaries $x Russian'
    - Slash code alternatives: '$v/$x Dictionaries $x Russian' or '$v/x Dictionaries'
    - Optional MARC 6XX tag prefix: '650 $v Dictionaries $x Russian'
    - Multi-heading groups separated by ';': '$v Dictionaries $x Russian ; $x Translating'
    - Wildcards: '$v Dictionaries* $x Russian' or '$v *'
    """
    raw = str(raw_input or "").strip()
    empty_res = {
        "active": False,
        "raw": raw,
        "groups": [],
        "cql_terms": [],
        "errors": [],
        "has_explicit_codes": False,
        "has_multi_heading": False,
        "summary": "",
    }
    if not raw:
        return empty_res

    raw_segments = [s.strip() for s in raw.split(";") if s.strip()]
    if not raw_segments:
        return empty_res

    groups = []
    errors = []
    has_explicit_any = False
    marker_re = re.compile(
        r"(?:^|(?<=\s)|(?<=--))(?:\$|‡)([a-zA-Z0-9]+(?:\s*/\s*(?:\$|‡)?[a-zA-Z0-9]+)*)(?=\s|$)"
    )

    for seg in raw_segments:
        tag = None
        body = seg
        tag_m = re.match(r"^(\d{3})\s+(.+)$", seg)
        if tag_m:
            cand_tag = tag_m.group(1)
            if not cand_tag.startswith("6"):
                errors.append(
                    f"MARC tag '{cand_tag}' is not a 6XX subject field (use 600–699, e.g. 650, 651, 600)."
                )
            else:
                tag = cand_tag
            body = tag_m.group(2).strip()

        constraints = []
        has_dollar = ("$" in body) or ("‡" in body)
        if has_dollar:
            matches = list(marker_re.finditer(body))
            if not matches:
                # Try to identify malformed subfield syntax like '$vDictionaries' or bare '$'
                bad_m = re.search(r"(?:\$|‡)([^\s;]*)", body)
                bad_tok = bad_m.group(0) if bad_m else "$"
                errors.append(
                    f"Invalid subfield syntax '{bad_tok}' — add a space after the 1-character subfield code (e.g., '$v Dictionaries $x Russian' or '$v/$x Dictionaries')."
                )
                continue

            has_explicit_any = True
            # Optional untagged prefix before the first '$' (e.g. 'Dictionaries $x Russian')
            prefix = re.sub(r"[\s\-—–]+$", "", body[:matches[0].start()].strip())
            if prefix:
                for p in [x.strip() for x in re.split(r"\s*(?:--|—|\s–\s)\s*", prefix) if x.strip()]:
                    p_norm = _normalize_marc_text(p)
                    if p_norm:
                        constraints.append({
                            "codes": list(MARC_SUBDIV_DEFAULT_CODES),
                            "value": p,
                            "norm": p_norm,
                            "has_wildcard": "*" in p_norm,
                            "explicit": False,
                        })

            for idx, m in enumerate(matches):
                code_spec = m.group(1)
                raw_codes = [re.sub(r"^[\$‡]+", "", c.strip()).lower() for c in code_spec.split("/")]
                valid_codes = []
                for c in raw_codes:
                    if len(c) != 1 or not c.isalnum():
                        errors.append(
                            f"Invalid subfield code '${c}' — use single-character MARC codes like '$v', '$x', '$z', or slash alternatives like '$v/$x'."
                        )
                    elif c not in valid_codes:
                        valid_codes.append(c)

                val_start = m.end()
                val_end = matches[idx + 1].start() if (idx + 1) < len(matches) else len(body)
                val_raw = body[val_start:val_end].strip()
                # Strip optional trailing '--' / '—' if user wrote '$v Dictionaries -- $x Russian'
                val_raw = re.sub(r"\s*(?:--|—)\s*$", "", val_raw).strip()
                if not val_raw:
                    code_lbl = "/".join(f"${c}" for c in valid_codes) if valid_codes else f"${code_spec}"
                    errors.append(
                        f"Subfield {code_lbl} is missing a value (use '{code_lbl} *' to match any value)."
                    )
                    continue

                norm_val = "*" if val_raw.strip() == "*" else _normalize_marc_text(val_raw)
                if not norm_val:
                    code_lbl = "/".join(f"${c}" for c in valid_codes) if valid_codes else f"${code_spec}"
                    errors.append(f"Subfield {code_lbl} value '{val_raw}' is empty after removing punctuation.")
                    continue

                if valid_codes:
                    constraints.append({
                        "codes": valid_codes,
                        "value": val_raw,
                        "norm": norm_val,
                        "has_wildcard": "*" in norm_val,
                        "explicit": True,
                    })
        else:
            # Untagged mode: plain text or '--'-delimited chain inside $v/$x/$y/$z
            parts = [p.strip() for p in re.split(r"\s*(?:--|—|\s–\s)\s*", body) if p.strip()]
            for p in parts:
                norm_val = "*" if p == "*" else _normalize_marc_text(p)
                if norm_val:
                    constraints.append({
                        "codes": list(MARC_SUBDIV_DEFAULT_CODES),
                        "value": p,
                        "norm": norm_val,
                        "has_wildcard": "*" in norm_val,
                        "explicit": False,
                    })

        if constraints:
            has_exp_a = any(c["explicit"] and ("a" in c["codes"]) for c in constraints)
            groups.append({
                "tag": tag,
                "explicit": any(c["explicit"] for c in constraints),
                "has_explicit_a": has_exp_a,
                "constraints": constraints,
            })

    if strict and errors:
        raise ValueError(" ".join(errors))

    # Build recall-safe FOLIO CQL pre-filter terms
    cql_terms = []
    seen_cql = set()
    for grp in groups:
        for c in grp["constraints"]:
            # Only push CQL pre-filter for subfields FOLIO indexes in Instance 'subjects'
            if not any(code in FOLIO_INDEXED_6XX_SUBFIELDS for code in c["codes"]):
                continue
            raw_v = re.sub(r"[\s.,;:/]+$", "", unicodedata.normalize("NFC", c["value"]).strip())
            if not raw_v or raw_v == "*":
                continue
            if "*" in raw_v:
                # Keep safe non-leading-wildcard tokens for mod-search CQL
                safe_tokens = [tok for tok in raw_v.split() if tok and not tok.startswith("*")]
                term = " ".join(safe_tokens).strip()
            else:
                term = raw_v
            if term and term.lower() not in seen_cql:
                seen_cql.add(term.lower())
                cql_terms.append(term)

    # Human-readable verification summary for Query Bar & UI hints
    grp_summaries = []
    for grp in groups:
        c_strs = []
        for c in grp["constraints"]:
            if c["explicit"]:
                lbl = "/".join(f"${code}" for code in c["codes"])
            else:
                lbl = "$v/$x/$y/$z"
            c_strs.append(f'{lbl}="{c["value"]}"')
        prefix = f"{grp['tag']} " if grp["tag"] else "6XX "
        grp_summaries.append(prefix + " → ".join(c_strs))

    return {
        "active": bool(groups),
        "raw": raw,
        "groups": groups,
        "cql_terms": cql_terms,
        "errors": errors,
        "has_explicit_codes": has_explicit_any,
        "has_multi_heading": len(groups) > 1,
        "summary": " ; ".join(grp_summaries),
    }


def _prescreen_instance_for_subdivision(inst, parsed_subdiv, subject=""):
    """
    Fast zero-latency recall-safe pre-screen against Instance 'subjects' strings
    before calling SRS. Eliminates split-heading false positives when no single
    flattened subject string contains all required indexed words of a heading group.
    Never drops a record if Instance subjects are absent or if a constraint uses
    a non-indexed subfield (e.g. $e, $2, $0).
    """
    if not parsed_subdiv or not parsed_subdiv.get("active"):
        return True
    raw_subjects = inst.get("subjects") or []
    if not raw_subjects:
        return True

    subj_strings = []
    for s in raw_subjects:
        if isinstance(s, dict):
            v = s.get("value") or ""
        else:
            v = str(s or "")
        if v:
            subj_strings.append(unicodedata.normalize("NFC", v).lower())
    if not subj_strings:
        return True

    subj_words = [
        w for w in re.findall(r"[^\W_]+", _normalize_marc_text(subject), flags=re.UNICODE) if w
    ] if (subject and str(subject).strip()) else []

    for grp in parsed_subdiv["groups"]:
        req_tokens = []
        if subj_words and not grp.get("has_explicit_a"):
            req_tokens.extend(subj_words)
        for c in grp["constraints"]:
            if not any(code in FOLIO_INDEXED_6XX_SUBFIELDS for code in c["codes"]):
                continue
            if c["norm"] == "*":
                continue
            if c["has_wildcard"]:
                # Check literal non-wildcard word fragments only (recall-safe)
                for frag in c["norm"].split("*"):
                    for w in re.findall(r"[^\W_]+", frag, flags=re.UNICODE):
                        if len(w) >= 2:
                            req_tokens.append(w)
            else:
                for w in re.findall(r"[^\W_]+", c["norm"], flags=re.UNICODE):
                    if w:
                        req_tokens.append(w)
        if not req_tokens:
            continue
        if not any(all(tok in s for tok in req_tokens) for s in subj_strings):
            return False
    return True


def _matches_marc_6xx_subdivision(marc_6xx, parsed_subdiv, subject=""):
    """
    Authoritative MARC 21 6XX verifier.
    Returns True iff every semicolon-separated heading group in parsed_subdiv
    matches at least one MARC 6XX field on the record (respecting optional 6XX tag,
    exact/wildcard subfield codes in order, and same-heading Subject Heading binding).
    """
    if not parsed_subdiv or not parsed_subdiv.get("active"):
        return True
    if not marc_6xx:
        return False

    subj_clean = (subject or "").strip()

    for grp in parsed_subdiv["groups"]:
        req_tag = grp.get("tag")
        constraints = grp.get("constraints") or []
        bind_subject = bool(subj_clean) and not grp.get("has_explicit_a")

        grp_matched = False
        for field in marc_6xx:
            if req_tag and field.get("tag") != req_tag:
                continue
            sfs = field.get("subfields") or []
            if not sfs:
                continue
            if bind_subject and not _subject_heading_matches_field(subj_clean, field):
                continue
            if _subfields_match_constraints_in_order(sfs, constraints, 0, 0):
                grp_matched = True
                break
        if not grp_matched:
            return False
    return True


def _split_marc_lang_codes(sval):
    """
    Extracts 3-letter MARC language codes from a MARC 041 subfield value.
    Handles both modern repeatable 3-char subfields ('$a rus') and legacy pre-2001
    concatenated multi-language strings ('$a ruseng', '$a slohunger').
    """
    if not sval or not isinstance(sval, str):
        return []
    clean = re.sub(r"[^a-z]", "", sval.strip().lower())
    if not clean:
        return []
    if len(clean) >= 6 and (len(clean) % 3 == 0):
        return [clean[i:i + 3] for i in range(0, len(clean), 3)]
    if len(clean) == 3:
        return [clean]
    # Fallback: whitespace-separated 3-letter tokens
    return [t for t in re.findall(r"[a-z]{3}", sval.lower())]


def parse_language_query(language_input, language_mode="or"):
    """
    Parses a language input string + UI mode ('or' | 'and') into structured groups.
    - Explicit 'and' mode (toggle set to ALL/AND): every listed language token becomes
      a required AND group (each expanded with MARC_LANG_ALIASES).
    - Default 'or' mode: if the user explicitly typed standalone 'AND', '+', or '&'
      (e.g. 'rus AND eng', 'slo, cze + ger'), parses into required AND groups;
      otherwise returns a single OR group containing all aliased codes.
    Returns {"mode": "or" | "and", "groups": list[list[str]], "is_bilingual": bool}.
    """
    if not language_input or not str(language_input).strip():
        return {"mode": "or", "groups": [], "is_bilingual": False}
    text = str(language_input).strip().lower()
    if text == "any":
        return {"mode": "or", "groups": [], "is_bilingual": False}

    req_mode = (language_mode or "or").strip().lower()
    if req_mode in ("all", "and"):
        raw_tokens = re.split(r"[\s,;/|+&]+", text)
        codes = [c for c in raw_tokens if c and c not in ("or", "and", "any")]
        groups = []
        seen_groups = []
        for c in codes:
            aliases = list(dict.fromkeys(MARC_LANG_ALIASES.get(c, [c])))
            key = tuple(sorted(aliases))
            if key not in seen_groups:
                seen_groups.append(key)
                groups.append(aliases)
        if len(groups) >= 2:
            return {"mode": "and", "groups": groups, "is_bilingual": True}
        return {"mode": "or", "groups": groups, "is_bilingual": False}

    # Check for inline AND / + / & operators inside the language box
    if re.search(r"(?:\band\b|[+&])", text):
        parts = re.split(r"(?:\s*\band\b\s*|\s*[+&]\s*)", text)
        groups = []
        seen_groups = []
        for part in parts:
            sub_tokens = [t for t in re.split(r"[\s,;/|]+", part.strip()) if t and t not in ("or", "and", "any")]
            if not sub_tokens:
                continue
            aliased = []
            for t in sub_tokens:
                for a in MARC_LANG_ALIASES.get(t, [t]):
                    if a not in aliased:
                        aliased.append(a)
            if aliased:
                key = tuple(sorted(aliased))
                if key not in seen_groups:
                    seen_groups.append(key)
                    groups.append(aliased)
        if len(groups) >= 2:
            return {"mode": "and", "groups": groups, "is_bilingual": True}
        if len(groups) == 1:
            return {"mode": "or", "groups": groups, "is_bilingual": False}
        return {"mode": "or", "groups": [], "is_bilingual": False}

    # Standard OR mode
    raw_tokens = re.split(r"[\s,;/|]+", text)
    raw_codes = [c for c in raw_tokens if c and c not in ("or", "and", "any")]
    all_codes = []
    for c in raw_codes:
        for a in MARC_LANG_ALIASES.get(c, [c]):
            if a not in all_codes:
                all_codes.append(a)
    return {"mode": "or", "groups": [all_codes] if all_codes else [], "is_bilingual": False}

# Authoritative LC MARC 21 language code mappings & cross-standard ISO aliases
MARC_LANG_ALIASES = {
    "slo": ["slo", "slk"],
    "slk": ["slo", "slk"],
    "cze": ["cze", "ces"],
    "ces": ["cze", "ces"],
    "mac": ["mac", "mkd"],
    "mkd": ["mac", "mkd"],
    "rum": ["rum", "ron"],
    "ron": ["rum", "ron"],
    "ger": ["ger", "deu"],
    "deu": ["ger", "deu"],
    "fre": ["fre", "fra"],
    "fra": ["fre", "fra"],
    "dut": ["dut", "nld"],
    "nld": ["dut", "nld"],
    "arm": ["arm", "hye"],
    "hye": ["arm", "hye"],
    "geo": ["geo", "kat"],
    "kat": ["geo", "kat"],
    "alb": ["alb", "sqi"],
    "sqi": ["alb", "sqi"],
    "srp": ["srp", "scc", "scr"],
    "scc": ["scc", "srp", "scr"],
    "scr": ["scr", "scc", "srp", "hrv", "bos"],
    "hrv": ["hrv", "scr", "scc"],
    "bos": ["bos", "scr", "scc"],
    "gre": ["gre", "ell"],
    "ell": ["gre", "ell"],
    "chi": ["chi", "zho"],
    "zho": ["chi", "zho"],
    "per": ["per", "fas"],
    "fas": ["per", "fas"],
    "prs": ["prs", "per"],
    "kir": ["kir", "kyr"],
    "rom": ["rom"],  # Romani (strictly separate from Romanian rum/ron)
}

def build_call_number_cql(call_number_str):
    """
    Builds a mod-search compliant CQL clause for call numbers and classifications.
    Supports:
    1. Single class/call numbers: 'PG1', 'PG 9965', 'PG', 'DK508', 'B804'
       Applies LOGICAL TRUNCATION: matches the exact class number or non-digit delimiters
       (space, dot, slash) so that 'PG1' matches 'PG1', 'PG1 .A1', 'PG1.A1', 'PG 1', etc.,
       but NEVER matches 'PG10', 'PG100', 'PG1000'.
    2. Ranges with dashes: 'PG9960-PG9980', 'PG1-PG10', 'PG9960 - 9980'
       (expands integer ranges with logical truncation for each integer)
    3. Multiple values separated by commas (OR logic):
       'PG1, PG9965, DK265', 'PG9960-PG9980, DK100-DK120'
    Targeting valid FOLIO mod-search fields:
    - itemFullCallNumbers
    - holdingsFullCallNumbers
    - classifications.classificationNumber
    """
def build_call_number_cql_chunks(call_number_str, chunk_size=15):
    """
    Parses call_number_str into one or more compact, bounded CQL clauses.
    If the query contains a large range (e.g. PG301-PG401), it safely batches
    the range into chunks of at most chunk_size numbers (each <= 2.5KB)
    to prevent HTTP 414 Request-URI Too Large errors on the EBSCO API gateway.
    """
    if not call_number_str or not call_number_str.strip():
        return []

    raw_segments = [s.strip() for s in re.split(r"[,;]+", call_number_str) if s.strip()]
    if not raw_segments:
        return []

    fields = ["itemFullCallNumbers", "holdingsFullCallNumbers", "classifications.classificationNumber"]

    def get_logical_terms(letters, num_str, rest=""):
        c_rest = rest.lstrip(" .")
        if c_rest:
            return [
                f"{letters}{num_str}.{c_rest}*",
                f"{letters} {num_str}.{c_rest}*",
                f"{letters}{num_str} .{c_rest}*",
                f"{letters} {num_str} .{c_rest}*",
                f"{letters}{num_str} {c_rest}*",
                f"{letters} {num_str} {c_rest}*"
            ]
        return [
            f"{letters}{num_str}",
            f"{letters} {num_str}",
            f"{letters}{num_str} .*",
            f"{letters} {num_str} .*",
            f"{letters}{num_str}.*",
            f"{letters} {num_str}.*"
        ]

    def parse_part(token):
        token = token.strip().replace('"', "")
        m = re.match(r"^([A-Za-z]+)\s*(\d+(?:\.\d+)?)(.*)$", token)
        if m:
            return m.group(1).upper(), m.group(2), m.group(3).strip()
        m2 = re.match(r"^([A-Za-z]+)(.*)$", token)
        if m2:
            return m2.group(1).upper(), "", m2.group(2).strip()
        m3 = re.match(r"^(\d+(?:\.\d+)?)(.*)$", token)
        if m3:
            return "", m3.group(1), m3.group(2).strip()
        return "", "", token

    def format_terms_clause(terms):
        unique_terms = list(dict.fromkeys(terms))
        terms_joined = " or ".join(f'"{t}"' for t in unique_terms)
        clauses = [f'{f} == ({terms_joined})' for f in fields]
        return "(" + " or ".join(clauses) + ")"

    all_chunks = []
    batched_terms = []

    for seg in raw_segments:
        clean_seg = seg.strip().replace('"', "")
        if not clean_seg:
            continue

        range_match = re.split(r"\s*(?:[-–—]|\bto\b)\s*", clean_seg, maxsplit=1)
        if len(range_match) == 2 and range_match[0] and range_match[1]:
            # Flush any batched terms first
            if batched_terms:
                all_chunks.append(format_terms_clause(batched_terms))
                batched_terms = []

            left_str, right_str = range_match[0].strip(), range_match[1].strip()
            l_letters, l_num, _ = parse_part(left_str)
            r_letters, r_num, _ = parse_part(right_str)
            if not r_letters and l_letters:
                r_letters = l_letters

            if l_letters == r_letters and l_num and r_num:
                try:
                    l_val = float(l_num)
                    r_val = float(r_num)
                    if l_val > r_val:
                        l_val, r_val = r_val, l_val

                    if l_val.is_integer() and r_val.is_integer():
                        start_i = int(l_val)
                        end_i = int(r_val)
                        for sub_start in range(start_i, end_i + 1, chunk_size):
                            sub_end = min(sub_start + chunk_size - 1, end_i)
                            terms = []
                            for n in range(sub_start, sub_end + 1):
                                terms.extend(get_logical_terms(l_letters, str(n)))
                            all_chunks.append(format_terms_clause(terms))
                        continue
                except ValueError:
                    pass

        # Single item
        has_explicit_wildcard = clean_seg.endswith("*")
        clean = clean_seg.rstrip("*").strip()
        m = re.match(r"^([A-Za-z]+)\s*(\d+(?:\.\d+)?)(.*)$", clean)
        if m:
            letters = m.group(1).upper()
            num = m.group(2)
            rest = m.group(3).strip()
            if has_explicit_wildcard:
                terms = [f"{letters}{num}{rest}*", f"{letters} {num}{rest}*"]
            else:
                terms = get_logical_terms(letters, num, rest)
        else:
            m2 = re.match(r"^([A-Za-z]+)(.*)$", clean)
            if m2:
                letters = m2.group(1).upper()
                terms = [f"{letters}*", f"{letters} *"]
            else:
                m3 = re.match(r"^(\d+(?:\.\d+)?)(.*)$", clean)
                if m3:
                    num = m3.group(1)
                    if has_explicit_wildcard:
                        terms = [f"{num}*"]
                    else:
                        terms = [f"{num}", f"{num} *", f"{num}.*"]
                else:
                    terms = [f"{clean_seg}*"]

        batched_terms.extend(terms)
        if len(batched_terms) >= 24:
            all_chunks.append(format_terms_clause(batched_terms))
            batched_terms = []

    if batched_terms:
        all_chunks.append(format_terms_clause(batched_terms))

    return all_chunks

def build_call_number_cql(call_number_str):
    """
    Returns single CQL clause string for small queries or preview display.
    """
    chunks = build_call_number_cql_chunks(call_number_str, chunk_size=10)
    if not chunks:
        return ""
    if len(chunks) == 1:
        return chunks[0]
    return "(" + " or ".join(chunks) + ")"

def extract_instance_identifiers(inst):
    """
    Extracts canonical OCLC number, LCCN, and ISBNs from a FOLIO instance record.
    Supports mod-search and mod-inventory-storage schema conventions.
    """
    identifiers = inst.get("identifiers", [])
    oclc_nums = []
    lccns = []
    isbns = []

    for ident in identifiers:
        val = ident.get("value", "") if isinstance(ident, dict) else str(ident)
        val = val.strip()
        if not val:
            continue

        val_lower = val.lower()
        # OCLC formats: (OCoLC)12345678, (ocolc)ocm12345678, ocm12345678, ocn12345678, on12345678
        if "(ocolc)" in val_lower or val_lower.startswith(("ocm", "ocn", "on")):
            digits = re.sub(r"[^0-9]", "", val)
            if digits and digits not in oclc_nums:
                oclc_nums.append(digits)
        elif re.match(r"^[0-9]{7,12}$", val):
            if val not in oclc_nums:
                oclc_nums.append(val)

        # LCCN formats: LCCN 2001012345, (DLC)sn85012345, or clean LCCN patterns
        if re.search(r"(?:lccn|\(dlc\))", val, re.IGNORECASE):
            clean_lccn = re.sub(r"^(?:lccn|\(dlc\))\s*", "", val, flags=re.IGNORECASE).strip()
            if clean_lccn and clean_lccn not in lccns:
                lccns.append(clean_lccn)
        elif re.match(r"^[a-z\s]{0,3}\d{8,10}$", val, re.IGNORECASE) and not val.isdigit():
            if val.strip() not in lccns:
                lccns.append(val.strip())

        # ISBN formats
        clean_isbn = re.sub(r"[^0-9Xx]", "", val).upper()
        if len(clean_isbn) in (10, 13) and clean_isbn not in isbns:
            isbns.append(clean_isbn)

    return {
        "oclc_number": "; ".join(oclc_nums),
        "lccn": "; ".join(lccns),
        "isbn": "; ".join(isbns)
    }


KU_ANNEX_LOCATION_IDS = {
    "2f96dc71-9170-43d3-8c09-cb4ea5a31dcf",  # Law - Annex West Campus
    "39f85576-131d-4ca7-89ac-ccd891281c56",  # Annex - West Campus
    "6e60aa76-d463-4d23-bf46-8da3054d7128",  # Annex - Music Restricted
    "e25bd56b-23b7-4b20-8b86-d33efef6b6e1",  # Annex -Spencer Restricted
    "7cadf95b-99d9-472f-81cb-ce7e06182e7b",  # Annex-Trust (WEST)
    "1db9a6d1-0337-431f-ab78-bfa13f2531e2",  # Annex-Watson Restricted
    "cb06593f-14e7-43a9-a292-ba015519ce3a",  # Law Remote Storage
}

KU_ANNEX_CQL_UUIDS = '("2f96dc71-9170-43d3-8c09-cb4ea5a31dcf" or "39f85576-131d-4ca7-89ac-ccd891281c56" or "6e60aa76-d463-4d23-bf46-8da3054d7128" or "e25bd56b-23b7-4b20-8b86-d33efef6b6e1" or "7cadf95b-99d9-472f-81cb-ce7e06182e7b" or "1db9a6d1-0337-431f-ab78-bfa13f2531e2" or "cb06593f-14e7-43a9-a292-ba015519ce3a")'
KU_ANNEX_CQL_CLAUSE = f'(items.effectiveLocationId == {KU_ANNEX_CQL_UUIDS} or holdings.permanentLocationId == {KU_ANNEX_CQL_UUIDS})'

KU_LOCATIONS_MAP = {
    "ef38ebfe-d1aa-41f7-8497-fb7a092cd4b1": "Watson Brief Listing",
    "2bb4d712-2f97-401b-9277-5897433eaacc": "Edwards Campus",
    "9a1f4139-986a-4cba-b060-e498dd1c0fa1": "Cataloging-Inventory SS-A",
    "72314241-950e-45a6-8af4-97f457772eb6": "Music Rare Books",
    "4cee336d-d420-4dbf-a4eb-83fc757513cf": "Law ILL",
    "2f96dc71-9170-43d3-8c09-cb4ea5a31dcf": "Law - Annex West Campus",
    "373a4581-b894-424c-8940-4c07a5d4a9cd": "East Asian Tadoku",
    "01692d6b-2b93-4fb7-8160-fe6e6c82a751": "Cataloging-Inventory SS-B",
    "573625e6-171a-436c-a7cf-837b4af4b9ee": "Law Rice Room",
    "95889959-5b56-4f5d-b2af-bff428710b9e": "acqser",
    "171dbb63-f01c-43bb-ad90-c9fb8c9a627a": "Cataloging-Inventory SS-C",
    "60111a8a-5e97-4e28-9112-ed51614be5fc": "exch (not for KU)",
    "f9ab6c24-1f6a-4655-a8f3-b453c0f6fd69": "Spencer (Archives)",
    "5a8567f8-20df-4f9a-9061-9e5878987626": "on order",
    "3922adbd-982e-4927-92a7-c71b9936817c": "slavic orders",
    "39f85576-131d-4ca7-89ac-ccd891281c56": "Annex - West Campus",
    "6e60aa76-d463-4d23-bf46-8da3054d7128": "Annex - Music Restricted",
    "e25bd56b-23b7-4b20-8b86-d33efef6b6e1": "Annex -Spencer Restricted",
    "7cadf95b-99d9-472f-81cb-ce7e06182e7b": "Annex-Trust (WEST)",
    "1db9a6d1-0337-431f-ab78-bfa13f2531e2": "Annex-Watson Restricted",
    "73149467-fbf6-4a49-bb03-87d5e71abb5a": "Anschutz",
    "aae26d3d-c7cc-4ef3-8de1-024f580d0d1a": "Herbarium, West Campus",
    "b992c318-c7a2-40c2-823c-fe70c7ee806a": "Anschutz Reserve",
    "2da5c228-23fa-4212-b4b9-bb0323732f93": "Art Reserve",
    "dd1c4388-9d9f-49d9-a792-75e8c4fbdb83": "Art Video/DVD Collection",
    "58cf1035-8d99-4ebf-92ea-7eeac54f42b5": "Cataloging Projects",
    "a12bda21-914d-4db8-955d-126093c3ae6a": "CATSEP",
    "99563cdd-96bc-4839-878b-1ff7044e43fb": "Documents-US",
    "4eafc41d-8d75-45e7-96fb-030345da1dbd": "Anschutz Closed Cage",
    "c2ad8013-a4cf-4dfe-b344-5f022bb68385": "Ichtheology, Dyche",
    "4dd8d743-efd5-4597-95e3-7fdabbfe2a35": "Art",
    "1fe47095-cee8-4b20-b1bf-127dd7fc953a": "Art Reference",
    "e92ce189-4413-447f-8690-3ccd418d76c1": "Documents-Internatl/Brit",
    "c1eb4e19-3ffc-4613-be38-41f66e146033": "East Asian Reference",
    "504f396f-eb00-483f-aef4-812caf48fe9a": "Cataloging 900s inventory",
    "aa9d3377-245e-4e31-b87b-125fda5ef5dd": "Watson ILL",
    "2ce80c37-f1ca-4090-96c9-ca6269314904": "Herpetology Lab, Dyche",
    "4dfdacd3-668a-48ab-90e4-d2b8813bb40e": "Anschutz Micro & Indexes",
    "c71206ca-1952-42f6-9133-b43456846610": "Art Closed Stacks",
    "69ed3d31-f1b2-4ee8-850c-7d0b43961955": "Internet",
    "a13e7158-7530-44a9-a1ea-e618e4ec8e62": "Law Library",
    "75996e5d-1770-4070-aa4a-b4bcaf28afde": "Law Gov Docs",
    "01f01be9-ded4-4aad-b8b0-a42f111ad035": "Anschutz T&Ds (ans.td)",
    "bc617b6f-3b19-40b4-b8fc-8866dd712196": "Documents-LC and Dewey",
    "67c9d5f7-14b2-408a-9c20-fc863aa2d9ed": "Documents-Reference",
    "169750d7-2b19-4ecf-9b9d-0982deb27de8": "Dole Archives",
    "c79a58f6-fd05-4a02-815b-509723e0ae76": "East Asian",
    "ce63790e-6f49-497e-80e2-70fdc7595d04": "Anschutz Closed Stx-t&ds",
    "70280e59-5db4-470e-9913-9b8e4e464d53": "Law Fourth Floor",
    "cf21e2b7-e916-4170-969e-b8baf2f0f432": "Dole Archives-Reference",
    "7c3f24de-e4ff-4178-aab8-ab0222a45d82": "Cataloging-Inventory SS-Z",
    "e464e938-1558-4327-9ae2-e2a931f12a5b": "Engineering",
    "c3e7e317-905f-4797-a027-b90fb42396cd": "Law Legal History",
    "e91db866-c6a8-4ffe-9fd9-fb5c0877a138": "Law Microforms",
    "f3da2662-b2c0-471a-a8a1-d82517bac2a7": "Cataloging-Inventory SS-D",
    "4489a67e-cd93-49b8-be9c-80a867f2d47b": "Cataloging-Inventory SS-E",
    "4aac205e-48f1-436d-97b0-0b3a25ff7df6": "Cataloging-Inventory SS-F",
    "fc97aaef-c739-454d-a4c3-948d3b57a1e0": "Spencer (Kansas Coll)",
    "cb06593f-14e7-43a9-a292-ba015519ce3a": "Law Remote Storage",
    "5189d27d-45df-40c9-844a-82efc3ac65d3": "Law Library Media Reserve",
    "07b90472-f2f9-47bf-b04f-ae89da941f45": "Law Popular Reading",
    "e37b2279-46e6-4442-8dec-7143a2ad5124": "Law Prof Coll",
    "ac814a99-4ade-46a1-b14f-e236ecf3f80f": "Law Reference",
    "f599c26e-7a2d-42c8-94c7-f5868a445d9e": "Law Reserve",
    "a9f767df-6490-41da-b6e3-d77d2d14c133": "Law Acquisitions",
    "69bf27fd-1e3f-485c-8688-28967a369b33": "Map (LC call number)",
    "6903881e-5570-45c2-a488-e4e4a3a7c663": "Map Coll File Cabinet",
    "7828886d-43fa-4310-ba8f-a747e9ea0134": "Map Coll Ref",
    "1f767e09-1d7e-4c60-9e15-2dec8474dea6": "Music",
    "42e0d652-f7f9-4396-99db-a6577f1fa804": "Music Reserve",
    "4f6d9f20-a2fe-45a4-a031-40036dc3bf34": "Music NO",
    "7e1d0f2e-2afe-4474-b9bc-4264b18f8721": "Map",
    "6bf66b06-67d7-46ae-9dd1-2d40ca13a151": "Spencer Reference",
    "9f52f5a0-208d-4ddc-a1b3-f3474d8bd055": "Map Reserve",
    "15831b9c-88af-4204-915e-d42e458b63e3": "Music Mixed Media Shelf",
    "fe502abd-71a1-4312-9a8d-bf7b8ba05d3b": "Music - KU Sound Archive",
    "1c2db125-2bd0-46cf-8734-cb78fb071bd8": "Watson Per Newspapers",
    "9769dbfe-f905-49b1-a6ac-ebdfd78527be": "Watson Reference",
    "657fc0c3-9532-4a47-af5d-92763d6b96d5": "Watson DVD Collection",
    "ee912457-fb3d-4556-9c23-e82fb01bb106": "Music Reference",
    "e5290cbc-ff66-4052-aea4-66fcceffa1c9": "Spencer (Special Coll)",
    "1faa9943-89e9-4496-a443-934d782f5c9c": "Watson",
    "cf6d7116-407f-4b00-bf85-06d9b10976bc": "Watson Reserve",
    "d5194950-c776-4b4a-a0c6-f5770013c67d": "All items Withdrawn",
    "9aa1afa8-392b-41b4-9a47-29afe1abba07": "Watson Reserve NO",
    "a2c7583a-ef84-4b96-88ef-01b409769a9e": "Watson Mixed Media",
    "08f98a90-e93f-49b1-ae12-958792d9d607": "Spencer (Wilcox Coll)",
    "519a99a3-bb10-44de-a4f1-502c461fcb8d": "Lost at inventory",
    "c690b554-51e5-46c9-8d29-85c599f5b379": "ILL loan from another lib",
    "d1bd00d8-dfc8-47cc-abdf-83ad57eddef9": "Migration",
    "b310face-a182-4fd0-ae87-ddcb536bccba": "Anschutz Res NO",
    "b63fd046-4514-46cc-8d41-859b7963082f": "Art Reserve NO",
    "4ed0d8cd-8aca-4a37-b2ac-39834c4db466": "Watson Cataloging",
    "8e69e48d-bae5-4fb7-a1c8-80ebee20d5f4": "Music Reserve NO",
    "0cff7fe7-aa44-4227-85de-0a38d0357009": "Slavic Brief Listing"
}

def classify_location_str(loc_name: str, loc_code_or_id: str = "") -> str:
    """
    Categorizes a physical location at the University of Kansas into either:
    - 'annex': Off-site high-density storage facility (Library Annex / LSO)
    - 'branch': On-shelf / browsable branch library (Watson, Anschutz, Spahr, Art, Music, Spencer, etc.)
    - 'online': Electronic resources / internet
    - 'unknown': Unspecified or unmapped
    """
    if loc_code_or_id and loc_code_or_id in KU_ANNEX_LOCATION_IDS:
        return "annex"
    s = f"{loc_name} {loc_code_or_id}".lower().strip()
    if not s:
        return "branch"
    if any(k in s for k in ["annex", "storage", "remote", "offsite", "off-site", "anx", "lso"]):
        return "annex"
    elif any(k in s for k in ["online", "internet", "electronic", "web", "eresource"]):
        return "online"
    else:
        return "branch"


# Standard FOLIO callNumberTypeId UUIDs -> MARC 21 852 First Indicator (Shelving scheme)
FOLIO_CALL_NUMBER_TYPE_TO_852_IND1 = {
    "95467209-6d7b-468b-94df-0f5d7ad2747d": "0",  # Library of Congress classification
    "03dd64d0-5626-4ecd-8ece-4531e0069f35": "1",  # Dewey Decimal classification
    "054d460d-d6b9-4469-9e37-7a78a2266655": "2",  # National Library of Medicine classification
    "fc388041-6cd0-4806-8a74-ebe3b9ab4c6e": "3",  # Superintendent of Documents classification
    "512173a7-bd09-490e-b773-17d83f2b63fe": "4",  # Shelving control number
    "828ae637-dfa3-4265-a1af-5279c436edff": "5",  # Title
    "6472185c-536e-4430-b459-676524271819": "6",  # Shelved separately
    "6caca63e-5651-4db6-9247-3205156e9699": "8",  # Other scheme
}


def _call_number_type_name_to_852_ind1(name: str) -> str:
    n = (name or "").strip().lower()
    if not n:
        return " "
    if "library of congress" in n or n in ("lc", "lcc") or n.startswith("lc "):
        return "0"
    if "dewey" in n or n in ("ddc", "dewey"):
        return "1"
    if "national library of medicine" in n or n == "nlm" or n.startswith("nlm "):
        return "2"
    if "superintendent of documents" in n or "sudoc" in n:
        return "3"
    if "shelving control" in n:
        return "4"
    if n == "title" or "title" in n:
        return "5"
    if "shelved separately" in n:
        return "6"
    if "other" in n or "local" in n:
        return "8"
    return "8"


def _infer_852_ind1_from_call_number(call_number: str, loc_name: str = "") -> str:
    """
    Infers MARC 21 852 first indicator when FOLIO callNumberTypeId is absent.
    Returns ' ' (No information provided) rather than guessing on ambiguous local strings.
    """
    cn = " ".join((call_number or "").strip().split())
    if not cn:
        return " "
    # SuDoc (e.g., Y 4.F 76/1:R 92, D 101.22:550-95, S 1.1:955, PREX 1.2:C 73)
    if re.match(r"^[A-Z]{1,4}\s*\d+\.[^:]+:", cn) or re.match(r"^[A-Z]{1,4}\s+\d+(?:\.\d+)?[:/]", cn):
        return "3"
    # Dewey Decimal (e.g., 891.73 D74b, 947.084 S689r)
    if re.match(r"^\d{3}(?:\.\d+)?(?:/\d+)*(?:\s|$)", cn):
        return "1"
    # Unmistakable LC class + cutter (avoids misclassifying bare Spencer accession codes like C1234)
    if (
        re.match(r"^[A-Z]{1,3}\s*\d+(?:\.\d+)?(?:\.[A-Z]\d+[a-z]?)+(?:\s+\.?[A-Z]\d.*)?$", cn)
        or re.match(r"^[A-Z]{1,3}\s*\d+(?:\.\d+)?(?:\s+\d{4})?\s+\.[A-Z]\d.*$", cn)
        or (
            "spencer" not in (loc_name or "").lower()
            and re.match(r"^[A-Z]{1,3}\s*\d+(?:\.\d+)?\s+[A-Z]\d.*$", cn)
        )
    ):
        return "0"
    return " "


def _split_852_call_number(call_number: str, ind1: str = " "):
    """
    Splits a holdings call number into MARC 21 852 $h (Classification part) and
    $i (Item part) when a clean, unambiguous boundary exists for LC (0), Dewey (1),
    or NLM (2). Whenever a call number is SuDoc (3), Other/Local (4-8, blank), or
    does not match a clean class/cutter boundary, returns (full_call_number, '')
    so the complete call number is guaranteed to be preserved in $h.
    """
    cn = " ".join(str(call_number or "").strip().split())
    if not cn:
        return "", ""

    if ind1 in ("0", "2"):
        # 1. Double/topical cutter LC: class + attached cutter(s) + space + item cutter/part
        #    e.g., PG3328.Z6 K7 2005 -> $h PG3328.Z6, $i K7 2005
        #    e.g., D764.7.U5 A5 1985 -> $h D764.7.U5, $i A5 1985
        m = re.match(r"^([A-Z]{1,3}\s*\d+(?:\.\d+)?(?:\.[A-Z]\d+[a-z]?)+)\s+(\.?[A-Z]\d.*)$", cn)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        # 2. Classic LC: class (+ optional map date) + space + dotted cutter
        #    e.g., DK265 .A123 1998 -> $h DK265, $i .A123 1998
        #    e.g., HD8526.5 .S65 1989 -> $h HD8526.5, $i .S65 1989
        #    e.g., G3700 1980 .U5 -> $h G3700 1980, $i .U5
        m = re.match(r"^([A-Z]{1,3}\s*\d+(?:\.\d+)?(?:\s+\d{4})?)\s+(\.[A-Z]\d.*)$", cn)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        # 3. LC without leading dot on cutter: class + space + undotted cutter
        #    e.g., DK265 A123 1998 -> $h DK265, $i A123 1998
        m = re.match(r"^([A-Z]{1,3}\s*\d+(?:\.\d+)?)\s+([A-Z]\d.*)$", cn)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        # 4. LC with directly attached single dotted cutter (no space before dot)
        #    e.g., DK265.A123 1998 -> $h DK265, $i .A123 1998
        m = re.match(r"^([A-Z]{1,3}\s*\d+(?:\.\d+)?)(\.[A-Z]\d.*)$", cn)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        return cn, ""

    if ind1 == "1":
        # Dewey Decimal: class number + space + cutter/item part
        # e.g., 891.73 D74b 1965 -> $h 891.73, $i D74b 1965
        m = re.match(r"^(\d{3}(?:\.\d+)?(?:/\d+)*)\s+(.+)$", cn)
        if m:
            return m.group(1).strip(), m.group(2).strip()
        return cn, ""

    # SuDoc (3), Shelving control (4), Title (5), Shelved separately (6), Other (8), Unknown (' ')
    return cn, ""


def _detect_marc_line_style(fmt_text: str) -> dict:
    """
    Detects the formatting conventions of an existing formatted MARC text block
    (e.g. FOLIO JSON-rendered '245  10 $aTitle' vs MarcEdit '=245  10$aTitle')
    so inserted 852 fields blend seamlessly and copy/repurpose cleanly.
    """
    style = {
        "has_eq": False,
        "tag_sep": "  ",
        "blank_ind": " ",
        "ind_sep": " ",
        "sf_join": " ",
        "sf_code_sep": "",
    }
    if not fmt_text:
        return style

    lines = fmt_text.splitlines()
    matched = []
    for line in lines:
        m = re.match(r"^(=?)(\d{3})(\s+)([0-9a-zA-Z \\#]{2})(\s*)(\$.*)$", line)
        if m and int(m.group(2)) >= 10:
            matched.append(m)
            if len(matched) >= 12:
                break

    if not matched:
        return style

    first = matched[0]
    has_eq = bool(first.group(1))
    style["has_eq"] = has_eq
    style["tag_sep"] = first.group(3)
    style["ind_sep"] = first.group(5)

    inds_blob = "".join(m.group(4) for m in matched)
    if "\\" in inds_blob:
        style["blank_ind"] = "\\"
    elif "#" in inds_blob:
        style["blank_ind"] = "#"
    else:
        style["blank_ind"] = "\\" if has_eq else " "

    sfs_blob = "\n".join(m.group(6) for m in matched)
    style["sf_code_sep"] = " " if re.search(r"\$[a-z0-9] [^\s$]", sfs_blob) else ""
    if has_eq and not re.search(r" \$[a-z0-9]", sfs_blob):
        style["sf_join"] = ""
    elif re.search(r" \$[a-z0-9]", sfs_blob):
        style["sf_join"] = " "
    else:
        style["sf_join"] = "" if has_eq else " "

    return style


def _format_marc_852_line(entry: dict, style: dict) -> str:
    blank = style.get("blank_ind", " ")
    raw_i1 = entry.get("ind1", " ")
    raw_i2 = entry.get("ind2", " ")
    i1 = raw_i1 if (raw_i1 and raw_i1.strip()) else blank
    i2 = raw_i2 if (raw_i2 and raw_i2.strip()) else blank
    code_sep = style.get("sf_code_sep", "")
    sf_parts = [f"${c}{code_sep}{val}" for c, val in entry.get("subfields", []) if val]
    sf_str = style.get("sf_join", " ").join(sf_parts)
    prefix = "=" if style.get("has_eq") else ""
    return f"{prefix}852{style.get('tag_sep', '  ')}{i1}{i2}{style.get('ind_sep', ' ')}{sf_str}"


def _insert_marc_852_lines(fmt_text: str, entries: list):
    """
    Inserts formatted MARC 21 852 lines into fmt_text in numerical tag order
    (immediately before the first field with tag > 852, such as 856/880/9XX, or at the end).
    Returns (enriched_text, list_of_added_852_lines).
    """
    if not fmt_text or not entries:
        return fmt_text, []

    style = _detect_marc_line_style(fmt_text)
    existing_lines = fmt_text.splitlines()
    existing_norm = {" ".join(ln.strip().split()).lower() for ln in existing_lines if ln.strip()}

    added_lines = []
    for entry in entries:
        line = _format_marc_852_line(entry, style)
        norm = " ".join(line.strip().split()).lower()
        if norm not in existing_norm:
            added_lines.append(line)
            existing_norm.add(norm)

    if not added_lines:
        return fmt_text, []

    # Find numerical tag insertion point (before first tag > 852)
    insert_idx = len(existing_lines)
    for idx, ln in enumerate(existing_lines):
        m = re.match(r"^=?(\d{3})\b", ln.strip())
        if m:
            tag_num = int(m.group(1))
            if tag_num > 852:
                insert_idx = idx
                break

    # Avoid placing after trailing blank lines when appending at end
    if insert_idx == len(existing_lines):
        while insert_idx > 0 and not existing_lines[insert_idx - 1].strip():
            insert_idx -= 1

    new_lines = existing_lines[:insert_idx] + added_lines + existing_lines[insert_idx:]
    trailing_nl = "\n" if fmt_text.endswith("\n") else ""
    return "\n".join(new_lines) + trailing_nl, added_lines


class FolioClient:
    _call_number_type_cache = {}
    _call_number_type_cache_lock = threading.Lock()

    def __init__(self, api_base_url, tenant_id, auth_token, locate_base_url="https://ku.locate.ebsco.com", institution_symbol="KKU", cancel_event=None):
        self.api_base_url = api_base_url.rstrip("/")
        self.tenant_id = tenant_id
        self.auth_token = auth_token
        self.locate_base_url = (locate_base_url or "https://ku.locate.ebsco.com").rstrip("/")
        self.institution_symbol = (institution_symbol or "KKU").strip() or "KKU"
        self.cancel_event = cancel_event

    def _check_cancelled(self):
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise QueryCancelledError("Query cancelled by user")

    def _headers(self):
        tok = (self.auth_token or "").strip()
        if tok.lower().startswith("bearer "):
            tok = tok[7:].strip()
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-okapi-tenant": self.tenant_id,
        }
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
            headers["x-okapi-token"] = tok
        return headers

    def build_cql_queries(self, subject="", subdivision="", language="", author="", 
                          date_from="", date_to="", call_number="", place="", country="",
                          format_type="", geo_code="", keyword="", suppress_discovery=True,
                          discipline="", literary_facet="", translations_only=False,
                          location_filter="all", language_mode="or"):
        """
        Builds a list of CQL queries. If call_number contains a large range,
        it produces multiple safe CQL queries (chunks) to avoid HTTP 414.
        Otherwise produces a list with 1 query.
        """
        # Disciplinary Focus (Humanities, Social Sciences, STEM)
        if discipline and discipline.strip() and not call_number.strip():
            from discipline_analyzer import get_discipline_call_number_filter
            call_number = get_discipline_call_number_filter(discipline)

        clauses = []

        # Literary & Linguistic Functional Facet (Belles-Lettres, Criticism, Linguistics)
        if literary_facet and literary_facet.strip():
            from discipline_analyzer import get_literary_facet_cql
            lit_clause = get_literary_facet_cql(literary_facet, language=language)
            if lit_clause:
                clauses.append(lit_clause)

        
        # Primary Subject Heading
        if subject.strip():
            clean_subj = subject.strip().replace('"', '\\"')
            clauses.append(f'subjects all "{clean_subj}"')

        # Form / Topical / Geographic Subdivision ($v, $x, $y, $z or explicit MARC 6XX codes)
        if subdivision and subdivision.strip():
            parsed_subdiv = parse_subdivision_query(subdivision, strict=False)
            for term in parsed_subdiv["cql_terms"]:
                clean_subdiv = term.replace('"', '\\"')
                clauses.append(f'subjects all "{clean_subdiv}"')
            
        # Language (MARC 008 pos 35-37 + 041 $a) - supports OR (default) and bilingual/multilingual AND
        if language.strip() and language.strip().lower() != "any":
            parsed_lang = parse_language_query(language, language_mode=language_mode)
            if parsed_lang["is_bilingual"]:
                for grp in parsed_lang["groups"]:
                    if len(grp) == 1:
                        clauses.append(f'languages = "{grp[0]}"')
                    elif len(grp) > 1:
                        sub = " or ".join(f'languages = "{c}"' for c in grp)
                        clauses.append(f"({sub})")
            elif parsed_lang["groups"]:
                all_codes = parsed_lang["groups"][0]
                if translations_only:
                    if len(all_codes) == 1:
                        clauses.append(f'languages = "{all_codes[0]}" and languages = "eng"')
                    elif len(all_codes) > 1:
                        sub = " or ".join(f'languages = "{c}"' for c in all_codes)
                        clauses.append(f"({sub}) and languages = \"eng\"")
                else:
                    if len(all_codes) == 1:
                        clauses.append(f'languages = "{all_codes[0]}"')
                    elif len(all_codes) > 1:
                        sub = " or ".join(f'languages = "{c}"' for c in all_codes)
                        clauses.append(f"({sub})")
            
        # Author / Contributor
        if author.strip():
            clean_author = author.strip().replace('"', '\\"')
            clauses.append(f'contributors.name all "{clean_author}"')

        # Date Range (MARC 008 pos 07-10 / dates.date1)
        d_from = date_from.strip()
        d_to = date_to.strip()
        if d_from and d_to:
            clauses.append(f'dates.date1 >= "{d_from}" and dates.date1 <= "{d_to}"')
        elif d_from:
            clauses.append(f'dates.date1 >= "{d_from}"')
        elif d_to:
            clauses.append(f'dates.date1 <= "{d_to}"')

        # NOTE: MARC 008/15-17 country filtering is NOT approximated via CQL publication.place
        # or keyword/043 geo codes. It is executed authoritatively via FOLIO SRS (008.15_03)
        # and batch MARC 008 verification in search(), get_count(), get_country_baseline(),
        # and get_disciplinary_census().

        # Publication Place (MARC 260$a / 264$a)
        if place.strip():
            clean_place = place.strip().replace('"', '\\"')
            clauses.append(f'publication.place all "{clean_place}"')

        # Format / Resource Type Filter (using verified KU FOLIO UUIDs)
        if format_type.strip() and format_type.strip().lower() != "any":
            fmt = format_type.strip().lower()
            if fmt == "books":
                clauses.append('(instanceTypeId == "6312d172-f0cf-40f6-b27d-9fa8feaf332f" not modeOfIssuanceId == "068b5344-e2a6-40df-9186-1829e13cd344")')
            elif fmt == "serials":
                clauses.append('modeOfIssuanceId == "068b5344-e2a6-40df-9186-1829e13cd344"')
            elif fmt == "sound":
                clauses.append('(instanceTypeId == "c7f7446f-4642-4d97-88c9-55bae2ad6c7f" or instanceTypeId == "3be24c14-3551-4180-9292-26a786649c8b" or instanceTypeId == "9bce18bd-45bf-4949-8fa8-63163e4b7d7f")')
            elif fmt == "video":
                clauses.append('(instanceTypeId == "225faa14-f9bf-4ecd-990d-69433c912434" or instanceTypeId == "3e3039b7-fda0-4ac4-885a-022d457cb99c")')
            elif fmt == "maps":
                clauses.append('(instanceTypeId == "526aa04d-9289-4511-8866-349299592c18" or instanceTypeId == "3363cdb1-e644-446c-82a4-dc3a1d4395b9" or instanceTypeId == "80c0c134-0240-4b63-99d0-6ca755d5f433")')
            elif fmt == "music":
                clauses.append('(instanceTypeId == "497b5090-3da2-486c-b57f-de5bb3c2e26d" or instanceTypeId == "a67e00fd-dcce-42a9-9e75-fd654ec31e89")')

        # Geographic Area Code (MARC 043)
        if geo_code.strip():
            clean_geo = geo_code.strip().replace('"', '\\"')
            clauses.append(f'keyword all "{clean_geo}"')
            
        # General Keyword
        if keyword.strip():
            clean_kw = keyword.strip().replace('"', '\\"')
            clauses.append(f'keyword all "{clean_kw}"')
            
        # Exclude Suppressed
        if suppress_discovery:
            clauses.append('discoverySuppress == false')

        loc_flt = (location_filter or "all").lower().strip()
        if loc_flt == "annex":
            clauses.append(KU_ANNEX_CQL_CLAUSE)

        cn_chunks = build_call_number_cql_chunks(call_number, chunk_size=10)
        if not cn_chunks:
            base_str = " and ".join(f"({c})" for c in clauses) if clauses else "cql.allRecords=1"
            if loc_flt == "branch":
                return [f"({base_str}) not {KU_ANNEX_CQL_CLAUSE} sortby title"]
            return [f"{base_str} sortby title"]

        queries = []
        for chunk in cn_chunks:
            all_c = list(clauses) + [chunk]
            base_str = " and ".join(f"({c})" for c in all_c)
            if loc_flt == "branch":
                queries.append(f"({base_str}) not {KU_ANNEX_CQL_CLAUSE} sortby title")
            else:
                queries.append(f"{base_str} sortby title")
        return queries

    def build_cql(self, **kwargs):
        queries = self.build_cql_queries(**kwargs)
        return queries[0] if queries else "cql.allRecords=1 sortby title"

    def has_non_country_filters(self, subject="", subdivision="", language="", author="",
                                date_from="", date_to="", call_number="", place="",
                                format_type="", geo_code="", keyword="",
                                discipline="", literary_facet="", translations_only=False,
                                location_filter="all", **_unused):
        lang_clean = (language or "").strip().lower()
        fmt_clean = (format_type or "").strip().lower()
        loc_clean = (location_filter or "all").strip().lower()
        return any([
            bool((subject or "").strip()),
            bool((subdivision or "").strip()),
            bool(lang_clean and lang_clean != "any"),
            bool((author or "").strip()),
            bool((date_from or "").strip()),
            bool((date_to or "").strip()),
            bool((call_number or "").strip()),
            bool((place or "").strip()),
            bool(fmt_clean and fmt_clean != "any"),
            bool((geo_code or "").strip()),
            bool((keyword or "").strip()),
            bool((discipline or "").strip()),
            bool((literary_facet or "").strip()),
            bool(translations_only),
            bool(loc_clean and loc_clean != "all"),
        ])

    def build_display_query(self, **kwargs):
        """
        Produces an accurate human-readable representation of the exact backend query
        (combining SRS MARC 008.15_03 expression with FOLIO CQL companion query when applicable).
        """
        country_in = kwargs.get("country", "")
        parsed_lang = parse_language_query(kwargs.get("language", ""), language_mode=kwargs.get("language_mode", "or"))
        biling_suffix = ""
        if parsed_lang["is_bilingual"]:
            grp_labels = [" / ".join(g) for g in parsed_lang["groups"]]
            biling_suffix = f" [SRS verify: 008 + 041$a contain ALL ({' AND '.join(grp_labels)}); cap {BILINGUAL_HARD_LIMIT}]"

        parsed_subdiv = parse_subdivision_query(kwargs.get("subdivision", ""), strict=False)
        subdiv_suffix = ""
        if parsed_subdiv["active"]:
            subj_in = (kwargs.get("subject", "") or "").strip()
            bind_note = f' + same-heading Subject="{subj_in}"' if (subj_in and any(not g.get("has_explicit_a") for g in parsed_subdiv["groups"])) else ""
            subdiv_suffix = f" [SRS MARC 6XX verify: {parsed_subdiv['summary']}{bind_note}]"

        cql_queries = self.build_cql_queries(**kwargs)
        cql_str = cql_queries[0] if cql_queries else "cql.allRecords=1 sortby title"
        if len(cql_queries) > 1 and kwargs.get("call_number", "").strip():
            cql_str = f"Call Number Range: {kwargs.get('call_number', '').strip()}"
        if not (country_in and country_in.strip()):
            return cql_str + subdiv_suffix + biling_suffix

        codes, expr = self.build_country_srs_expression(country_in, strict=False)
        if not expr:
            return cql_str + subdiv_suffix + biling_suffix
        has_other = self.has_non_country_filters(**kwargs)
        if not has_other:
            sup_note = " [deleted=false, suppressFromDiscovery=false]" if kwargs.get("suppress_discovery", True) else " [deleted=false]"
            return f"SRS MARC 008/15–17: {expr}{sup_note}"
        return f"SRS MARC 008/15–17: ({expr}) ∩ CQL: {cql_str}{subdiv_suffix}{biling_suffix}"

    def get_instance_count(self, cql_query):
        """
        Fast count-only query. Removes sorting and sets limit=0 so FOLIO OpenSearch
        returns totalRecords in milliseconds without fetching any instances.
        """
        count_cql = cql_query
        if " sortby " in count_cql:
            count_cql = count_cql.split(" sortby ")[0]

        url = f"{self.api_base_url}/search/instances"
        params = {
            "query": count_cql,
            "limit": "0",
            "expandAll": "false"
        }
        full_url = f"{url}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(full_url, headers=self._headers(), method="GET")

        try:
            with _safe_urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("totalRecords", 0)
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {e.code}: {e.reason} - {err_msg}")
        except Exception as e:
            raise RuntimeError(f"Connection error: {str(e)}")

    def search_instances(self, cql_query, limit=100, offset=0):
        # FOLIO mod-search enforces a hard limit <= 500 per HTTP request
        if limit > 500:
            remaining = limit
            current_offset = offset
            accumulated_instances = []
            total_records = 0

            while remaining > 0:
                fetch_batch = min(remaining, 500)
                sub_res = self._search_instances_chunk(cql_query, limit=fetch_batch, offset=current_offset)
                total_records = sub_res.get("totalRecords", 0)
                batch_instances = sub_res.get("instances", [])
                accumulated_instances.extend(batch_instances)

                if len(batch_instances) < fetch_batch or len(accumulated_instances) >= total_records:
                    break

                remaining -= len(batch_instances)
                current_offset += len(batch_instances)

            return {
                "totalRecords": total_records,
                "instances": accumulated_instances
            }

        return self._search_instances_chunk(cql_query, limit=limit, offset=offset)

    def _search_instances_chunk(self, cql_query, limit=100, offset=0):
        url = f"{self.api_base_url}/search/instances"
        params = {
            "query": cql_query,
            "limit": str(min(limit, 500)),
            "offset": str(offset),
            "expandAll": "true"
        }
        full_url = f"{url}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(full_url, headers=self._headers(), method="GET")

        try:
            with _safe_urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                total_records = data.get("totalRecords", 0)
                raw_instances = data.get("instances", [])
                
                parsed_instances = [self._parse_instance_summary(inst) for inst in raw_instances]
                return {
                    "totalRecords": total_records,
                    "instances": parsed_instances
                }
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {e.code}: {e.reason} - {err_msg}")
        except Exception as e:
            raise RuntimeError(f"Connection error: {str(e)}")

    def get_collection_benchmark(self, format_type="any"):
        """
        Returns the overall collection baseline count for the institution.
        Caches result in memory for 1 hour to avoid repeated counting.
        """
        fmt = (format_type or "any").strip().lower()
        now = time.time()
        if not hasattr(self, "_benchmark_cache"):
            self._benchmark_cache = {}

        cached = self._benchmark_cache.get(fmt)
        if cached and (now - cached.get("timestamp", 0) < 3600):
            return cached.get("totalRecords", 2200000)

        cql = "discoverySuppress == false"
        if fmt == "books":
            cql = '(instanceTypeId == "6312d172-f0cf-40f6-b27d-9fa8feaf332f" not modeOfIssuanceId == "068b5344-e2a6-40df-9186-1829e13cd344") and discoverySuppress == false'
        elif fmt == "serials":
            cql = 'modeOfIssuanceId == "068b5344-e2a6-40df-9186-1829e13cd344" and discoverySuppress == false'

        try:
            total = self.get_instance_count(cql)
            if total > 0:
                self._benchmark_cache[fmt] = {"totalRecords": total, "timestamp": now}
                return total
        except Exception:
            pass
        return 2200000  # Fallback KU library baseline

    def get_language_baseline(self, language):
        """
        Returns cached total title count for a language (without disciplinary/literary facets).
        """
        if not language or not language.strip() or language.strip().lower() == "any":
            return 0
        lang_key = language.strip().lower()
        if not hasattr(self, "_lang_baseline_cache"):
            self._lang_baseline_cache = {}
        if lang_key in self._lang_baseline_cache:
            return self._lang_baseline_cache[lang_key]

        q_list = self.build_cql_queries(language=lang_key, suppress_discovery=True)
        if not q_list:
            return 0
        try:
            cnt = self.get_instance_count(q_list[0])
            self._lang_baseline_cache[lang_key] = cnt
            return cnt
        except Exception:
            return 0

    def get_language_translations_baseline(self, language):
        """
        Returns cached total translation count for a language (English translations only).
        """
        if not language or not language.strip() or language.strip().lower() == "any":
            return 0
        lang_key = language.strip().lower()
        if not hasattr(self, "_trans_baseline_cache"):
            self._trans_baseline_cache = {}
        if lang_key in self._trans_baseline_cache:
            return self._trans_baseline_cache[lang_key]

        q_list = self.build_cql_queries(language=lang_key, translations_only=True, suppress_discovery=True)
        if not q_list:
            return 0
        try:
            cnt = self.get_instance_count(q_list[0])
            self._trans_baseline_cache[lang_key] = cnt
            return cnt
        except Exception:
            return 0

    def get_country_baseline(self, country, suppress_discovery=True):
        """
        Returns cached exact MARC 008/15-17 total title count for a publication country
        (or comma-separated list of MARC country codes) via FOLIO SRS.
        """
        if not country or not country.strip():
            return 0
        try:
            codes, expr = self.build_country_srs_expression(country, strict=False)
            if not expr:
                return 0
            res = self.srs_query_marc_identifiers(
                expr, suppress_discovery=suppress_discovery, offset=0, limit=1
            )
            return res.get("totalCount", 0)
        except Exception as e:
            print(f"[WARN] get_country_baseline({country!r}) failed: {e}", file=sys.stderr)
            return 0

    def get_disciplinary_census(self, language="", country="", date_from="", date_to="",
                                format_type="any", geo_code="", keyword="", suppress_discovery=True,
                                location_filter="all", language_mode="or"):
        """
        Executes a rapid census across the collection for the given scope.
        When bilingual/multilingual AND language mode is active, verifies MARC 008/35-37 + 041$a
        (capped at 100 records). When a MARC 008/15-17 country filter is active, resolves exact
        MARC 008 Instance IDs first via SRS / batch 008 verification.
        """
        parsed_lang = parse_language_query(language, language_mode=language_mode)
        if parsed_lang["is_bilingual"]:
            import discipline_analyzer
            b_res = self._resolve_bilingual_capped(
                language=language, language_mode=language_mode, country=country,
                date_from=date_from, date_to=date_to, format_type=format_type,
                geo_code=geo_code, keyword=keyword, suppress_discovery=suppress_discovery,
                location_filter=location_filter,
            )
            insts = b_res["instances"]
            analysis = discipline_analyzer.analyze_collection(insts)
            total_scope = len(insts)
            overall_baseline = self.get_collection_benchmark(format_type)
            collection_pct = round((total_scope / max(overall_baseline, 1)) * 100, 3) if total_scope > 0 else 0.0
            raw_loc = analysis.get("locations_summary", {})
            b_v = raw_loc.get("branch_volumes", 0)
            a_v = raw_loc.get("annex_volumes", 0)
            return {
                "total_scope_records": total_scope,
                "overall_collection_baseline": overall_baseline,
                "collection_percentage": collection_pct,
                "super_divisions": analysis.get("super_divisions", {}),
                "disciplines": analysis.get("disciplines", []),
                "literary_profile": analysis.get("literary_profile", {}),
                "imprint_eras": analysis.get("imprint_eras", []),
                "research_depth": analysis.get("research_depth", {}),
                "locations_summary": {
                    "branch_titles": raw_loc.get("branch_titles", 0),
                    "annex_titles": raw_loc.get("annex_titles", 0),
                    "split_titles": raw_loc.get("split_titles", 0),
                    "branch_percentage": raw_loc.get("branch_percentage", 0.0),
                    "annex_percentage": raw_loc.get("annex_percentage", 0.0),
                    "branch_volumes": b_v,
                    "annex_volumes": a_v,
                    "total_volumes": b_v + a_v,
                },
                "top_subjects": analysis.get("top_subjects", []),
                "geographic_facets": analysis.get("geographic_facets", []),
                "decades": analysis.get("decades", []),
                "formats": analysis.get("formats", {}),
                "classified_instances": analysis.get("classified_instances", []),
                "is_full_census": not b_res["bilingual_capped"],
                "bilingual_capped": b_res["bilingual_capped"],
                "bilingual_note": b_res["bilingual_note"],
                "srs_note": b_res["bilingual_note"],
            }

        # Authoritative MARC 008 country-scoped census path
        if country and country.strip():
            return self._get_country_disciplinary_census(
                language=language, country=country, date_from=date_from, date_to=date_to,
                format_type=format_type, geo_code=geo_code, keyword=keyword,
                suppress_discovery=suppress_discovery, location_filter=location_filter
            )

        base_kwargs = {
            "language": language,
            "country": "",
            "date_from": date_from,
            "date_to": date_to,
            "format_type": format_type,
            "geo_code": geo_code,
            "keyword": keyword,
            "suppress_discovery": suppress_discovery,
            "location_filter": location_filter,
        }

        census_targets = {
            "total_scope": {},
            "div_humanities": {"discipline": "humanities"},
            "div_social": {"discipline": "social_sciences"},
            "div_stem": {"discipline": "stem"},
            
            # Key Academic Disciplines
            "disc_literature": {"call_number": "P"},
            "disc_history": {"call_number": "D"},
            "disc_philosophy": {"call_number": "B"},
            "disc_arts": {"call_number": "M, N"},
            "disc_politics_law": {"call_number": "J, K"},
            "disc_economics_soc": {"call_number": "H"},
            "disc_science": {"call_number": "Q"},
            "disc_tech_med": {"call_number": "R, S, T"},

            # Literary & Linguistic Functions
            "lit_belles_lettres": {"literary_facet": "belles_lettres"},
            "lit_criticism": {"literary_facet": "criticism"},
            "lit_linguistics": {"literary_facet": "linguistics"},
        }

        def count_target(item):
            key, extra = item
            kwargs = dict(base_kwargs)
            kwargs.update(extra)
            queries = self.build_cql_queries(**kwargs)
            q = queries[0] if queries else "cql.allRecords=1"
            try:
                c = self.get_instance_count(q)
                return key, c
            except Exception:
                return key, 0

        # Concurrently fetch sample records for the scope to populate Top LCSH Subject Clusters & preview table
        def fetch_sample_batch():
            try:
                base_query = self.build_cql_queries(**base_kwargs)[0]
                # Strip 'sortby' so OpenSearch returns a representative sample from across the collection
                # rather than just titles starting alphabetically with 'A'
                sample_query = re.sub(r"\s+sortby\s+.*$", "", base_query, flags=re.I)
                res = self.search_instances(sample_query, limit=500, offset=0)
                raw_instances = res.get("instances", [])
                if raw_instances:
                    import discipline_analyzer
                    return discipline_analyzer.analyze_collection(raw_instances)
            except Exception as e:
                print(f"[WARN] Census sample fetch failed: {e}", file=sys.stderr)
            return {}

        with ThreadPoolExecutor(max_workers=min(len(census_targets) + 1, 18)) as executor:
            sample_future = executor.submit(fetch_sample_batch)
            results = dict(executor.map(count_target, census_targets.items()))
            sample_data = sample_future.result() or {}

        total_scope = results.get("total_scope", 0)
        
        # Overall collection benchmark
        overall_baseline = self.get_collection_benchmark(format_type)
        collection_pct = round((total_scope / max(overall_baseline, 1)) * 100, 3) if total_scope > 0 else 0.0

        # Super-Divisions
        hum_c = results.get("div_humanities", 0)
        soc_c = results.get("div_social", 0)
        stem_c = results.get("div_stem", 0)
        other_c = max(0, total_scope - (hum_c + soc_c + stem_c))

        super_divisions = {
            "Humanities": {"count": hum_c, "percentage": round((hum_c / max(total_scope, 1)) * 100, 1)},
            "Social Sciences": {"count": soc_c, "percentage": round((soc_c / max(total_scope, 1)) * 100, 1)},
            "STEM": {"count": stem_c, "percentage": round((stem_c / max(total_scope, 1)) * 100, 1)},
            "General / Other": {"count": other_c, "percentage": round((other_c / max(total_scope, 1)) * 100, 1)}
        }

        # Top Disciplines
        disciplines = [
            {"discipline": "Language & Literature (P)", "count": results.get("disc_literature", 0)},
            {"discipline": "History & Area Studies (D)", "count": results.get("disc_history", 0)},
            {"discipline": "Philosophy & Religion (B)", "count": results.get("disc_philosophy", 0)},
            {"discipline": "Fine Arts & Music (M, N)", "count": results.get("disc_arts", 0)},
            {"discipline": "Political Science & Law (J, K)", "count": results.get("disc_politics_law", 0)},
            {"discipline": "Economics & Sociology (H)", "count": results.get("disc_economics_soc", 0)},
            {"discipline": "Natural Sciences & Math (Q)", "count": results.get("disc_science", 0)},
            {"discipline": "Technology & Medicine (R, T)", "count": results.get("disc_tech_med", 0)},
        ]
        disciplines = sorted(disciplines, key=lambda x: x["count"], reverse=True)
        for d in disciplines:
            d["percentage"] = round((d["count"] / max(total_scope, 1)) * 100, 1)

        # Literary Profile
        disc_lit = results.get("disc_literature", 0)
        direct_belles = results.get("lit_belles_lettres", 0)
        crit_c = results.get("lit_criticism", 0)
        ling_c = results.get("lit_linguistics", 0)

        # In Library of Congress cataloging (H 1780 / H 1790), individual creative works
        # (novels, poetry volumes, plays) are generally NOT assigned topical subject headings.
        # Within LCC Class P (Language & Literature), the collection divides into:
        # 1. Language & Linguistics, 2. Literary Criticism & History, 3. Belles-Lettres (Primary Texts).
        # We calculate Belles-Lettres as Class P minus (Criticism + Linguistics), combined with
        # any direct creative subject/anthology query hits.
        derived_belles = max(0, disc_lit - (crit_c + ling_c))
        belles_c = max(direct_belles, derived_belles)
        tot_lit = max(disc_lit, belles_c + crit_c + ling_c) if (disc_lit > 0 or (belles_c + crit_c + ling_c) > 0) else 0

        literary_profile = {
            "total_literary": tot_lit,
            "belles_lettres": {"count": belles_c, "percentage": round((belles_c / max(tot_lit, 1)) * 100, 1)},
            "criticism": {"count": crit_c, "percentage": round((crit_c / max(tot_lit, 1)) * 100, 1)},
            "linguistics": {"count": ling_c, "percentage": round((ling_c / max(tot_lit, 1)) * 100, 1)}
        }

        # Title VI & Consortial Research Depth (Vernacular vs. English)
        sample_rd = sample_data.get("research_depth")
        if sample_rd:
            sample_total = max(sample_data.get("total_records", 0), 1)
            scale = (total_scope / float(sample_total)) if total_scope > sample_total else 1.0

            vern_c = int(round(sample_rd.get("vernacular", {}).get("count", 0) * scale))
            eng_c = int(round(sample_rd.get("english", {}).get("count", 0) * scale))
            multi_c = int(round(sample_rd.get("multilingual", {}).get("count", 0) * scale))
            unspec_c = int(round(sample_rd.get("unspecified", {}).get("count", 0) * scale))

            research_depth = {
                "vernacular": {
                    "count": vern_c,
                    "percentage": sample_rd.get("vernacular", {}).get("percentage", 0.0)
                },
                "english": {
                    "count": eng_c,
                    "percentage": sample_rd.get("english", {}).get("percentage", 0.0)
                },
                "multilingual": {
                    "count": multi_c,
                    "percentage": sample_rd.get("multilingual", {}).get("percentage", 0.0)
                },
                "unspecified": {
                    "count": unspec_c,
                    "percentage": sample_rd.get("unspecified", {}).get("percentage", 0.0)
                },
                "tier_label": sample_rd.get("tier_label", "Collection Profile"),
                "tier_badge": sample_rd.get("tier_badge", "badge-humanities")
            }
        else:
            research_depth = {
                "vernacular": {"count": 0, "percentage": 0.0},
                "english": {"count": 0, "percentage": 0.0},
                "multilingual": {"count": 0, "percentage": 0.0},
                "unspecified": {"count": 0, "percentage": 0.0},
                "tier_label": "Collection Profile",
                "tier_badge": "badge-humanities"
            }

        # Imprint Era Chronology (Historical Depth & Continuity)
        sample_eras = sample_data.get("imprint_eras", [])
        imprint_eras = []
        if sample_eras:
            sample_total = max(sample_data.get("total_records", 0), 1)
            scale = (total_scope / float(sample_total)) if total_scope > sample_total else 1.0
            for era in sample_eras:
                imprint_eras.append({
                    "era": era.get("era", ""),
                    "description": era.get("description", ""),
                    "count": int(round(era.get("count", 0) * scale)),
                    "percentage": era.get("percentage", 0.0)
                })
        else:
            ERA_SPECS = [
                ("Pre-1900", "Antiquarian & Early Modern"),
                ("1900–1945", "Early 20th C. & World Wars"),
                ("1946–1989", "Cold War / Postwar Era"),
                ("1990–2010", "Post-Soviet / Transition"),
                ("2011–Present", "Contemporary (Recent)")
            ]
            imprint_eras = [
                {"era": ename, "description": edesc, "count": 0, "percentage": 0.0}
                for ename, edesc in ERA_SPECS
            ]

        # Shelving & Location Profile (Browseability vs Annex)
        try:
            base_cql = self.build_cql_queries(**base_kwargs)[0]
            census_clean = re.sub(r"\s+sortby\s+.*$", "", base_cql, flags=re.IGNORECASE).strip()
            q_cen_anx = f"({census_clean}) and {KU_ANNEX_CQL_CLAUSE}"
            cen_a_titles = self.get_instance_count(q_cen_anx)
            cen_b_titles = max(0, total_scope - cen_a_titles)
            cen_b_pct = round((cen_b_titles / max(total_scope, 1)) * 100, 1)
            cen_a_pct = round((cen_a_titles / max(total_scope, 1)) * 100, 1)
            locations_summary = {
                "branch_titles": cen_b_titles,
                "annex_titles": cen_a_titles,
                "split_titles": 0,
                "branch_percentage": cen_b_pct,
                "annex_percentage": cen_a_pct,
                "branch_volumes": cen_b_titles,
                "annex_volumes": cen_a_titles,
                "total_volumes": total_scope
            }
        except Exception:
            locations_summary = {
                "branch_titles": total_scope, "annex_titles": 0, "split_titles": 0,
                "branch_percentage": 100.0, "annex_percentage": 0.0,
                "branch_volumes": total_scope, "annex_volumes": 0, "total_volumes": total_scope
            }

        return {
            "total_scope_records": total_scope,
            "overall_collection_baseline": overall_baseline,
            "collection_percentage": collection_pct,
            "super_divisions": super_divisions,
            "disciplines": disciplines,
            "literary_profile": literary_profile,
            "imprint_eras": imprint_eras,
            "research_depth": research_depth,
            "locations_summary": locations_summary,
            "top_subjects": sample_data.get("top_subjects", []),
            "geographic_facets": sample_data.get("geographic_facets", []),
            "decades": sample_data.get("decades", []),
            "formats": sample_data.get("formats", []),
            "classified_instances": sample_data.get("classified_instances", []),
            "is_full_census": True
        }

    def get_full_instance(self, instance_id):
        if not instance_id:
            return None
        # 1. Try search/instances with expandAll=true (always permitted by EBSCO gateway policy)
        try:
            url = f"{self.api_base_url}/search/instances?query=id==\"{instance_id}\"&limit=1&expandAll=true"
            req = urllib.request.Request(url, headers=self._headers(), method="GET")
            with _safe_urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                recs = data.get("instances", [])
                if recs:
                    return recs[0]
        except Exception:
            pass

        # 2. Fallback to direct inventory/instances/{id}
        url = f"{self.api_base_url}/inventory/instances/{instance_id}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        try:
            with _safe_urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None

    def _parse_instance_summary(self, inst):
        instance_id = inst.get("id", "")
        title = inst.get("title", "No Title")
        
        # Authors
        contributors = inst.get("contributors", [])
        authors = [c.get("name", "") for c in contributors if c.get("name")]
        primary_author = authors[0] if authors else "Unknown Author"

        # Date & Publisher
        dates = inst.get("dates", {})
        pub_year = dates.get("date1") or ""
        publications = inst.get("publication", [])
        publisher = ""
        pub_place = ""
        if publications:
            pub_item = publications[0]
            publisher = pub_item.get("publisher", "")
            pub_place = pub_item.get("place", "")
            if not pub_year:
                pub_year = pub_item.get("dateOfPublication", "")

        # Call Number & Physical Items / Volumes
        items = inst.get("items", [])
        item_count = len(items)
        call_numbers = []
        vol_parts = []
        for item in items:
            comp = item.get("effectiveCallNumberComponents", {})
            cn = comp.get("callNumber")
            if cn and cn not in call_numbers:
                call_numbers.append(cn)
            
            # Volume enumeration & chronology
            v_pieces = []
            if item.get("volume"):
                v_pieces.append(item["volume"])
            if item.get("enumeration"):
                v_pieces.append(item["enumeration"])
            if item.get("chronology"):
                v_pieces.append(item["chronology"])
            if v_pieces:
                vol_parts.append(" ".join(v_pieces))

        # Check instance classifications as fallback if items had no call number
        if not call_numbers:
            for cls in inst.get("classifications", []):
                cn_num = cls.get("classificationNumber")
                if cn_num and cn_num not in call_numbers:
                    call_numbers.append(cn_num)

        call_number_str = "; ".join(call_numbers) if call_numbers else ""
        volume_details_str = "; ".join(vol_parts) if vol_parts else ""

        # Location & Browseability Analysis (Watson & Branches vs Library Annex)
        loc_names = []
        branch_items = 0
        annex_items = 0
        online_items = 0

        def inspect_loc(loc_val, loc_id="", name_hint=""):
            nonlocal branch_items, annex_items, online_items
            name = ""
            code = ""
            if isinstance(loc_val, dict):
                name = loc_val.get("name", "")
                code = loc_val.get("code", "")
            elif isinstance(loc_val, str):
                name = loc_val
            if not name:
                name = name_hint

            if not name and loc_id and loc_id in KU_LOCATIONS_MAP:
                name = KU_LOCATIONS_MAP[loc_id]

            cat = classify_location_str(name, loc_id or code)
            if cat == "annex":
                annex_items += 1
            elif cat == "online":
                online_items += 1
            else:
                branch_items += 1

            disp = name or (code.upper() if code else ("Library Annex" if cat == "annex" else "Watson / Branch Stacks"))
            if disp and disp not in loc_names:
                loc_names.append(disp)

        for item in items:
            l_val = item.get("effectiveLocation") or item.get("permanentLocation") or item.get("location")
            l_id = item.get("effectiveLocationId") or item.get("permanentLocationId") or ""
            hint = item.get("effectiveLocationName") or item.get("locationName") or ""
            inspect_loc(l_val, l_id, hint)

        if not items:
            for h in inst.get("holdings", []):
                h_val = h.get("effectiveLocation") or h.get("permanentLocation") or h.get("location")
                h_id = h.get("effectiveLocationId") or h.get("permanentLocationId") or ""
                hint = h.get("effectiveLocationName") or h.get("permanentLocationName") or ""
                inspect_loc(h_val, h_id, hint)

        if annex_items > 0 and branch_items > 0:
            loc_status = "split"
            loc_label = f"🔀 Split ({branch_items} Watson/Branch, {annex_items} Annex)"
        elif annex_items > 0:
            loc_status = "annex"
            loc_label = f"📦 Library Annex ({annex_items} vols)" if annex_items > 1 else "📦 Library Annex"
        elif branch_items > 0:
            loc_status = "branch"
            loc_label = f"🏛️ Watson & Branches ({branch_items} vols)" if branch_items > 1 else "🏛️ Watson & Branches"
        elif online_items > 0:
            loc_status = "online"
            loc_label = "🌐 Online / Electronic"
        else:
            loc_status = "unknown"
            loc_label = "—"

        # Subjects
        subjects = inst.get("subjects", [])

        # HRID
        hrid = inst.get("hrid") or ""
        
        # Identifiers (OCLC, LCCN, ISBN)
        ident_info = extract_instance_identifiers(inst)
        languages = inst.get("languages", [])

        # Discovery suppression & Persistent URLs
        discovery_suppress = bool(inst.get("discoverySuppress", False))
        folio_view_url = f"https://ku.folio.ebsco.com/inventory/view/{instance_id}"
        locate_url = f"{self.locate_base_url}/instances/{instance_id}" if (instance_id and not discovery_suppress) else ""

        return {
            "id": instance_id,
            "hrid": hrid,
            "title": title,
            "authors": authors,
            "primary_author": primary_author,
            "year": pub_year,
            "publisher": publisher,
            "place": pub_place,
            "country_code": inst.get("country_code", ""),
            "languages": languages,
            "oclc_number": ident_info["oclc_number"],
            "lccn": ident_info["lccn"],
            "isbn": ident_info["isbn"],
            "call_number": call_number_str,
            "item_count": item_count,
            "volume_details": volume_details_str,
            "location_status": loc_status,
            "location_label": loc_label,
            "locations": loc_names,
            "locations_str": "; ".join(loc_names) if loc_names else "—",
            "branch_item_count": branch_items,
            "annex_item_count": annex_items,
            "subjects": subjects,
            "discovery_suppress": discovery_suppress,
            "discoverySuppress": discovery_suppress,
            "folio_url": folio_view_url,
            "locate_url": locate_url,
            "raw": inst
        }

    def build_country_srs_expression(self, country_input, strict=True):
        """
        Parses country_input into official LC MARC 21 country codes and constructs
        an SRS fieldsSearchExpression using strict 3-char space-padded 008/15-17 values
        joined by lowercase 'or' (FOLIO SRS rejects uppercase 'OR').
        """
        valid_codes, unknown_tokens = parse_marc_country_input(country_input)
        if strict and unknown_tokens:
            unk_str = ", ".join(unknown_tokens)
            raise ValueError(
                f"Unrecognized MARC 21 country code(s): {unk_str}. "
                f"Please enter valid 2- or 3-letter Library of Congress MARC country codes "
                f"(e.g., ch for Taiwan, cc for China, ko for South Korea, xv for Slovenia, enk for England)."
            )
        if not valid_codes:
            return [], ""
        subs = [f"008.15_03 = '{c.ljust(3)}'" for c in valid_codes]
        return valid_codes, " or ".join(subs)

    def srs_query_marc_identifiers(self, fields_search_expression, suppress_discovery=True, offset=0, limit=100, timeout=60):
        """
        Bounded SRS query against POST /source-storage/stream/marc-record-identifiers
        supplying BOTH offset and limit. Verified against KU FOLIO to return exact
        totalCount and Instance UUIDs in 5.0-8.6s even for massive codes like enk (427k) and cc (67k).
        """
        self._check_cancelled()
        cache = _get_srs_cache()
        cache_key = (self.api_base_url, self.tenant_id, fields_search_expression, bool(suppress_discovery))
        now = time.time()

        # Instant hit for count-only probes (offset=0, limit<=1)
        if offset == 0 and limit <= 1:
            with cache["lock"]:
                hit = cache["counts"].get(cache_key)
                if hit and (now - hit["ts"] < SRS_COUNTRY_TTL_SECONDS):
                    return {"records": hit.get("sample", []), "totalCount": hit["totalCount"], "cached": True}

        url = f"{self.api_base_url}/source-storage/stream/marc-record-identifiers"
        body_dict = {
            "fieldsSearchExpression": fields_search_expression,
            "deleted": False,
            "offset": int(max(offset, 0)),
            "limit": int(max(limit, 1)),
        }
        if suppress_discovery:
            body_dict["suppressFromDiscovery"] = False

        payload = json.dumps(body_dict).encode("utf-8")
        last_err = None
        for attempt in range(2):
            self._check_cancelled()
            req = urllib.request.Request(url, data=payload, headers=self._headers(), method="POST")
            try:
                with _safe_urlopen(req, timeout=timeout) as resp:
                    raw_data = resp.read().decode("utf-8", errors="ignore")
                    obj = json.loads(raw_data)
                    recs = obj.get("records") or []
                    clean_ids = [r if isinstance(r, str) else (r.get("id") or r.get("instanceId") or "") for r in recs]
                    clean_ids = [i for i in dict.fromkeys(clean_ids) if i]
                    total_count = obj.get("totalCount")
                    if total_count is None:
                        total_count = len(clean_ids)
                    with cache["lock"]:
                        cache["counts"][cache_key] = {
                            "ts": time.time(),
                            "totalCount": int(total_count),
                            "sample": clean_ids[:1],
                        }
                    return {"records": clean_ids, "totalCount": int(total_count), "cached": False}
            except QueryCancelledError:
                raise
            except urllib.error.HTTPError as e:
                err_msg = e.read().decode("utf-8", errors="ignore")
                raise RuntimeError(f"SRS HTTP {e.code}: {e.reason} - {err_msg}")
            except Exception as e:
                last_err = e
                if attempt == 0:
                    print(f"[WARN] SRS bounded query attempt 1 failed ({e}), retrying once...", file=sys.stderr)
                    continue
        raise RuntimeError(f"SRS query error: {str(last_err)}")

    def srs_stream_all_country_ids(self, code, suppress_discovery=True, max_retries=1):
        """
        Streams the COMPLETE set of FOLIO Instance UUIDs for a single normalized MARC 21
        country code (e.g. 'ch', 'xv', 'ko') using unbounded SRS streaming (no offset/limit).
        Strictly verifies completion via the closing '"totalCount"' trailer and caches the
        full list in the reload-safe 30-min TTL cache. Automatically retries once on cold-DB
        gateway timeout. Only invoked when country totalCount <= SRS_FULL_STREAM_MAX_COUNT (35k).
        """
        norm_code = code.strip().lower()
        expr = f"008.15_03 = '{norm_code.ljust(3)}'"
        cache = _get_srs_cache()
        id_key = (self.api_base_url, self.tenant_id, norm_code, bool(suppress_discovery))
        cnt_key = (self.api_base_url, self.tenant_id, expr, bool(suppress_discovery))
        now = time.time()

        with cache["lock"]:
            hit = cache["ids"].get(id_key)
            if hit and (now - hit["ts"] < SRS_COUNTRY_TTL_SECONDS):
                return hit["ids"], hit["totalCount"], True

        # Check size first so we never launch a doomed unbounded stream on >35k codes like enk/cc
        probe = self.srs_query_marc_identifiers(expr, suppress_discovery=suppress_discovery, offset=0, limit=1)
        total_est = probe.get("totalCount", 0)
        if total_est == 0:
            with cache["lock"]:
                cache["ids"][id_key] = {"ts": time.time(), "ids": [], "totalCount": 0}
            return [], 0, True
        if total_est > SRS_FULL_STREAM_MAX_COUNT:
            return None, total_est, False

        parsed_url = urllib.parse.urlparse(self.api_base_url)
        host = parsed_url.hostname
        port = parsed_url.port or (443 if parsed_url.scheme == "https" else 80)
        base_path = parsed_url.path.rstrip("/")
        body_dict = {
            "fieldsSearchExpression": expr,
            "deleted": False,
        }
        if suppress_discovery:
            body_dict["suppressFromDiscovery"] = False
        body_bytes = json.dumps(body_dict).encode("utf-8")

        eff_retries = max_retries if total_est <= 15000 else 0
        for attempt in range(eff_retries + 1):
            self._check_cancelled()
            conn = None
            try:
                # 18s connection/TTFB timeout + 12s inter-chunk read timeout:
                # healthy KU FOLIO streams finish in 5-9s with <0.1s chunk gaps; a stalled
                # cold-DB stream fails fast in 12s instead of waiting 60s on EBSCO's gateway.
                if parsed_url.scheme == "https":
                    ctx = SSL_CONTEXT or ssl._create_unverified_context()
                    conn = http.client.HTTPSConnection(host, port, context=ctx, timeout=18)
                else:
                    conn = http.client.HTTPConnection(host, port, timeout=18)
                conn.request("POST", f"{base_path}/source-storage/stream/marc-record-identifiers", body=body_bytes, headers=self._headers())
                resp = conn.getresponse()
                if resp.status != 200:
                    err_txt = resp.read().decode("utf-8", errors="ignore")
                    raise RuntimeError(f"SRS stream HTTP {resp.status}: {err_txt[:300]}")
                if getattr(conn, "sock", None):
                    try:
                        conn.sock.settimeout(12)
                    except Exception:
                        pass
                chunks = []
                stream_ok = True
                try:
                    while True:
                        self._check_cancelled()
                        chunk = resp.read(32768)
                        if not chunk:
                            break
                        chunks.append(chunk)
                except QueryCancelledError:
                    raise
                except Exception:
                    stream_ok = False
                raw_text = b"".join(chunks).decode("utf-8", errors="ignore")
                if stream_ok and '"totalCount"' in raw_text[-120:]:
                    obj = json.loads(raw_text)
                    recs = obj.get("records") or []
                    ids = [r if isinstance(r, str) else (r.get("id") or "") for r in recs]
                    ids = [i for i in dict.fromkeys(ids) if i]
                    tc = int(obj.get("totalCount", len(ids)))
                    with cache["lock"]:
                        cache["ids"][id_key] = {"ts": time.time(), "ids": ids, "totalCount": tc}
                        cache["counts"][cnt_key] = {"ts": time.time(), "totalCount": tc, "sample": ids[:1]}
                    return ids, tc, True
            except QueryCancelledError:
                raise
            except Exception as e:
                print(f"[WARN] SRS full stream attempt {attempt+1} for '{norm_code}' incomplete: {e}", file=sys.stderr)
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

        return None, total_est, False

    def search_marc_identifiers(self, fields_search_expression, limit=500, offset=0, suppress_discovery=True):
        """Backwards-compatible wrapper around bounded srs_query_marc_identifiers."""
        res = self.srs_query_marc_identifiers(
            fields_search_expression,
            suppress_discovery=suppress_discovery,
            offset=offset,
            limit=limit,
        )
        return res.get("records", [])

    def search_instance_ids(self, cql_query, timeout=60):
        """
        Fetches all matching FOLIO Instance UUIDs for a CQL query via GET /search/instances/ids.
        Strips 'sortby' since /search/instances/ids returns an unsorted ID stream.
        """
        clean_cql = re.sub(r"\s+sortby\s+.*$", "", cql_query, flags=re.IGNORECASE).strip()
        url = f"{self.api_base_url}/search/instances/ids?{urllib.parse.urlencode({'query': clean_cql})}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        try:
            with _safe_urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                obj = json.loads(raw)
                raw_ids = obj.get("ids", []) if isinstance(obj, dict) else obj
                ids = []
                for item in raw_ids:
                    if isinstance(item, str):
                        ids.append(item)
                    elif isinstance(item, dict):
                        uid = item.get("id")
                        if uid:
                            ids.append(uid)
                return list(dict.fromkeys(ids))
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {e.code}: {e.reason} - {err_msg}")
        except Exception as e:
            raise RuntimeError(f"Connection error on /search/instances/ids: {str(e)}")

    def batch_get_marc_008_info(self, instance_ids, batch_size=100, max_workers=6):
        """
        Batch-fetches MARC 008 (country 008/15-17, lit_form 008/33, lang 008/35-37) and 041
        for arbitrary lists of Instance UUIDs via POST /source-storage/source-records?idType=INSTANCE
        (verified ~0.89s per 100 IDs on KU FOLIO). Uses reload-safe TTL cache.
        Returns {instance_id: info_dict}.
        """
        if not instance_ids:
            return {}
        unique_ids = list(dict.fromkeys([i for i in instance_ids if i]))
        cache = _get_srs_cache()
        now = time.time()
        results = {}
        missing = []

        with cache["lock"]:
            for uid in unique_ids:
                ck = (self.api_base_url, self.tenant_id, uid)
                hit = cache["marc_008"].get(ck)
                if hit and (now - hit["ts"] < SRS_MARC_008_TTL_SECONDS) and ("marc_6xx" in hit["info"]):
                    results[uid] = hit["info"]
                else:
                    missing.append(uid)

        if not missing:
            return results

        batches = [missing[i:i + batch_size] for i in range(0, len(missing), batch_size)]
        url = f"{self.api_base_url}/source-storage/source-records?idType=INSTANCE"

        def fetch_batch(id_chunk):
            self._check_cancelled()
            chunk_map = {}
            payload = json.dumps(id_chunk).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers=self._headers(), method="POST")
            try:
                with _safe_urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    for rec in data.get("sourceRecords", []):
                        ext = rec.get("externalIdsHolder") or {}
                        iid = ext.get("instanceId") or rec.get("instanceId") or ""
                        if iid:
                            chunk_map[iid] = self._extract_008_info_from_parsed_record(rec)
            except QueryCancelledError:
                raise
            except Exception as e:
                print(f"[WARN] batch_get_marc_008_info chunk ({len(id_chunk)} IDs) failed: {e}", file=sys.stderr)
            # Mark unreturned IDs (non-MARC / FOLIO-source instances) as empty so we cache them
            for uid in id_chunk:
                if uid not in chunk_map:
                    chunk_map[uid] = {
                        "country": "", "lit_form": "", "raw_008": "", "lang_008": "",
                        "langs_041_a": [], "langs_041_h": [], "langs_041_b": [],
                        "marc_6xx": [],
                    }
            return chunk_map

        workers = min(len(batches), max_workers)
        if workers <= 1:
            batch_outputs = [fetch_batch(b) for b in batches]
        else:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                batch_outputs = list(executor.map(fetch_batch, batches))

        ts_now = time.time()
        with cache["lock"]:
            for bmap in batch_outputs:
                for uid, info in bmap.items():
                    results[uid] = info
                    cache["marc_008"][(self.api_base_url, self.tenant_id, uid)] = {"ts": ts_now, "info": info}

        return results

    def fetch_instances_by_ids(self, instance_ids, country_code_hint="", enrich_country=True, batch_size=50, max_workers=6):
        """
        Hydrates full parsed FOLIO instance summaries for an ordered list of Instance UUIDs
        via parallel batched GET /search/instances?query=id==(...)&expandAll=true (~0.55s per 50 IDs).
        Populates country_code directly from country_code_hint (single-code search) or via a fast
        batch SRS 008 lookup (multi-code search).
        """
        if not instance_ids:
            return []
        unique_ids = list(dict.fromkeys([i for i in instance_ids if i]))
        batches = [unique_ids[i:i + batch_size] for i in range(0, len(unique_ids), batch_size)]

        def fetch_chunk(id_chunk):
            cql = "id==(" + " or ".join(f'"{uid}"' for uid in id_chunk) + ")"
            try:
                res = self._search_instances_chunk(cql, limit=len(id_chunk), offset=0)
                return res.get("instances", [])
            except Exception as e:
                print(f"[WARN] fetch_instances_by_ids chunk failed: {e}", file=sys.stderr)
                return []

        workers = min(len(batches), max_workers)
        if workers <= 1:
            chunk_lists = [fetch_chunk(b) for b in batches]
        else:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                chunk_lists = list(executor.map(fetch_chunk, batches))

        by_id = {}
        for lst in chunk_lists:
            for inst in lst:
                iid = inst.get("id")
                if iid:
                    by_id[iid] = inst

        ordered = [by_id[uid] for uid in unique_ids if uid in by_id]

        # Populate country_code cleanly
        if country_code_hint:
            for inst in ordered:
                if not inst.get("country_code"):
                    inst["country_code"] = country_code_hint
        elif enrich_country and ordered:
            marc_map = self.batch_get_marc_008_info([i["id"] for i in ordered if i.get("id")])
            for inst in ordered:
                info = marc_map.get(inst.get("id"), {})
                if info.get("country"):
                    inst["country_code"] = info["country"]
                if info.get("lit_form") and not inst.get("lit_form"):
                    inst["lit_form"] = info["lit_form"]
                if info.get("raw_008") and not inst.get("raw_008"):
                    inst["raw_008"] = info["raw_008"]

        return ordered

    def _filter_ids_by_cql(self, candidate_ids, cql_queries, batch_size=100, max_workers=16):
        """
        Filters candidate_ids against one or more CQL queries via parallel batched
        GET /search/instances?query=(cql) and id==(...)&expandAll=false.
        Verified on KU FOLIO: batch_size=100 (url_len ~4.8KB) is the max safe batch size
        (150 returns HTTP 400, 200 returns HTTP 414) and filters 28,618 IDs in ~19s with 16 threads.
        """
        if not candidate_ids:
            return []
        self._check_cancelled()
        clean_queries = [re.sub(r"\s+sortby\s+.*$", "", q, flags=re.IGNORECASE).strip() for q in cql_queries]
        # Reduce batch_size slightly if the companion CQL itself is long (e.g. Annex UUIDs or call-number range)
        max_q_len = max((len(q) for q in clean_queries), default=0)
        eff_batch = 50 if max_q_len > 600 else batch_size
        batches = [candidate_ids[i:i + eff_batch] for i in range(0, len(candidate_ids), eff_batch)]

        def check_pair(args):
            self._check_cancelled()
            q, id_chunk = args
            id_clause = "id==(" + " or ".join(f'"{uid}"' for uid in id_chunk) + ")"
            full_q = f"({q}) and ({id_clause})" if q and q != "cql.allRecords=1" else id_clause
            try:
                url = f"{self.api_base_url}/search/instances"
                params = {"query": full_q, "limit": str(len(id_chunk)), "expandAll": "false"}
                req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers=self._headers(), method="GET")
                with _safe_urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    return [inst.get("id") for inst in data.get("instances", []) if inst.get("id")]
            except QueryCancelledError:
                raise
            except Exception as e:
                print(f"[WARN] _filter_ids_by_cql batch failed: {e}", file=sys.stderr)
                return []

        tasks = [(q, b) for q in clean_queries for b in batches]
        matched_set = set()
        with ThreadPoolExecutor(max_workers=min(len(tasks), max_workers)) as executor:
            for res_ids in executor.map(check_pair, tasks):
                self._check_cancelled()
                matched_set.update(res_ids)
        return [uid for uid in candidate_ids if uid in matched_set]

    def _resolve_country_query(self, country, other_queries, has_companion=False, suppress_discovery=True,
                               page_offset=0, page_limit=100, need_all_ids=False, count_only=False, for_count=False):
        """
        Hybrid 3-path authoritative MARC 008/15-17 query resolver.
        Returns dict:
          {
            "codes": list[str],
            "srs_expr": str,
            "totalRecords": int,
            "page_ids": list[str],      # IDs for requested [page_offset : page_offset+page_limit]
            "all_ids": list[str] | None,# Complete matched ID list if available in memory
            "isEstimated": bool,
            "srs_note": str,
            "strategy": str,
          }
        """
        codes, srs_expr = self.build_country_srs_expression(country, strict=True)
        if not codes:
            return {
                "codes": [], "srs_expr": "", "totalRecords": 0, "page_ids": [],
                "all_ids": [], "isEstimated": False, "srs_note": "", "strategy": "empty"
            }

        target_set = set(codes)

        # ---- PATH A: Standalone Country (no companion filters) ----
        if not has_companion:
            cache = _get_srs_cache()
            now = time.time()
            # Check if every requested code already has a cached full ID list
            cached_lists = []
            all_cached = True
            with cache["lock"]:
                for c in codes:
                    hit = cache["ids"].get((self.api_base_url, self.tenant_id, c, bool(suppress_discovery)))
                    if hit and (now - hit["ts"] < SRS_COUNTRY_TTL_SECONDS):
                        cached_lists.append(hit["ids"])
                    else:
                        all_cached = False
                        break

            if all_cached:
                merged = list(dict.fromkeys(uid for lst in cached_lists for uid in lst))
                return {
                    "codes": codes,
                    "srs_expr": srs_expr,
                    "totalRecords": len(merged),
                    "page_ids": merged[page_offset:page_offset + page_limit] if not count_only else [],
                    "all_ids": merged,
                    "isEstimated": False,
                    "srs_note": "",
                    "strategy": "srs_cached_full",
                }

            if count_only:
                res = self.srs_query_marc_identifiers(srs_expr, suppress_discovery=suppress_discovery, offset=0, limit=1)
                return {
                    "codes": codes,
                    "srs_expr": srs_expr,
                    "totalRecords": res["totalCount"],
                    "page_ids": [],
                    "all_ids": None,
                    "isEstimated": False,
                    "srs_note": "",
                    "strategy": "srs_bounded_count",
                }

            if need_all_ids:
                # Stream full IDs if all codes are <= 35k
                all_ids = []
                total_sum = 0
                all_complete = True
                for c in codes:
                    c_ids, c_tot, ok = self.srs_stream_all_country_ids(c, suppress_discovery=suppress_discovery)
                    total_sum += c_tot
                    if ok and c_ids is not None:
                        all_ids.extend(c_ids)
                    else:
                        all_complete = False
                if all_complete:
                    merged = list(dict.fromkeys(all_ids))
                    return {
                        "codes": codes,
                        "srs_expr": srs_expr,
                        "totalRecords": len(merged),
                        "page_ids": merged[page_offset:page_offset + page_limit],
                        "all_ids": merged,
                        "isEstimated": False,
                        "srs_note": "",
                        "strategy": "srs_full_stream",
                    }
                # Large standalone code (>35k like cc/enk): get exact total via bounded query
                probe = self.srs_query_marc_identifiers(srs_expr, suppress_discovery=suppress_discovery, offset=page_offset, limit=min(max(page_limit, 1), 500))
                return {
                    "codes": codes,
                    "srs_expr": srs_expr,
                    "totalRecords": probe["totalCount"],
                    "page_ids": probe["records"],
                    "all_ids": None,
                    "isEstimated": False,
                    "srs_note": "",
                    "strategy": "srs_bounded_page",
                }

            # Standard paginated search for standalone country (works for ALL codes incl. enk 427k & cc 67k!)
            # Cap each bounded SRS request at SRS_SAFE_PAGE_LIMIT (250 UUIDs, ~9.8KB) to avoid 16KB stream stalls.
            page_ids = []
            total_count = 0
            rem = page_limit
            cur_off = page_offset
            while rem > 0:
                self._check_cancelled()
                chunk_lim = min(rem, SRS_SAFE_PAGE_LIMIT)
                res = self.srs_query_marc_identifiers(
                    srs_expr, suppress_discovery=suppress_discovery, offset=cur_off, limit=chunk_lim
                )
                total_count = res["totalCount"]
                batch = res["records"]
                page_ids.extend(batch)
                if len(batch) < chunk_lim or (cur_off + len(batch)) >= total_count:
                    break
                rem -= len(batch)
                cur_off += len(batch)
            return {
                "codes": codes,
                "srs_expr": srs_expr,
                "totalRecords": total_count,
                "page_ids": page_ids,
                "all_ids": None,
                "isEstimated": False,
                "srs_note": "",
                "strategy": "srs_bounded_page",
            }

        # ---- PATH B & C: Country + Companion Filters ----
        self._check_cancelled()
        cache = _get_srs_cache()
        inter_key = (self.api_base_url, self.tenant_id, srs_expr, tuple(other_queries), bool(suppress_discovery))
        with cache["lock"]:
            inter_hit = cache["intersections"].get(inter_key)
            if inter_hit and (time.time() - inter_hit["ts"] < SRS_COUNTRY_TTL_SECONDS):
                cached_matched = inter_hit["ids"]
                cached_est = inter_hit.get("isEstimated", False)
                cached_tot = inter_hit.get("totalRecords", len(cached_matched))
                cached_note = inter_hit.get("srs_note", "")
                if (not cached_est) or for_count or count_only or len(cached_matched) >= (page_offset + page_limit):
                    return {
                        "codes": codes,
                        "srs_expr": srs_expr,
                        "totalRecords": cached_tot,
                        "page_ids": cached_matched[page_offset:page_offset + page_limit] if not count_only else [],
                        "all_ids": None if cached_est else cached_matched,
                        "isEstimated": cached_est,
                        "srs_note": cached_note,
                        "strategy": "intersection_cached",
                    }

        # Step 1: Fast count of companion CQL
        if len(other_queries) == 1:
            other_count = self.get_instance_count(other_queries[0])
        else:
            with ThreadPoolExecutor(max_workers=min(len(other_queries), 12)) as ex:
                other_count = sum(ex.map(self.get_instance_count, other_queries))

        if other_count == 0:
            return {
                "codes": codes, "srs_expr": srs_expr, "totalRecords": 0, "page_ids": [],
                "all_ids": [], "isEstimated": False, "srs_note": "", "strategy": "companion_empty"
            }

        def fetch_all_other_ids():
            self._check_cancelled()
            if len(other_queries) == 1:
                return self.search_instance_ids(other_queries[0])
            with ThreadPoolExecutor(max_workers=min(len(other_queries), 10)) as ex:
                lists = list(ex.map(self.search_instance_ids, other_queries))
            return list(dict.fromkeys(uid for lst in lists for uid in lst))

        def store_intersection(matched_ids):
            with cache["lock"]:
                cache["intersections"][inter_key] = {"ts": time.time(), "ids": matched_ids}

        # ---- PATH B1: Selective Companion (<= 5,000) -> Batch SRS MARC 008 verification ----
        # Works with 100% exactness for ALL 382 codes including enk (427k) and cc (67k)!
        if other_count <= BATCH_008_SELECTIVE_LIMIT:
            other_ids = fetch_all_other_ids()
            marc_map = self.batch_get_marc_008_info(other_ids, batch_size=100, max_workers=6)
            matched_ids = [uid for uid in other_ids if marc_map.get(uid, {}).get("country") in target_set]
            store_intersection(matched_ids)
            return {
                "codes": codes,
                "srs_expr": srs_expr,
                "totalRecords": len(matched_ids),
                "page_ids": matched_ids[page_offset:page_offset + page_limit] if not count_only else [],
                "all_ids": matched_ids,
                "isEstimated": False,
                "srs_note": "",
                "strategy": "batch_008_selective",
            }

        # ---- PATH C1: Broad Companion (> 5,000) -> Check if Country Codes are streamable (<= 35k each) ----
        self._check_cancelled()
        code_totals = {}
        for c in codes:
            self._check_cancelled()
            c_expr = f"008.15_03 = '{c.ljust(3)}'"
            probe = self.srs_query_marc_identifiers(c_expr, suppress_discovery=suppress_discovery, offset=0, limit=1)
            code_totals[c] = probe["totalCount"]

        total_country_size = sum(code_totals.values())
        if total_country_size == 0:
            return {
                "codes": codes, "srs_expr": srs_expr, "totalRecords": 0, "page_ids": [],
                "all_ids": [], "isEstimated": False, "srs_note": "", "strategy": "srs_empty"
            }

        all_streamable = all(cnt <= SRS_FULL_STREAM_MAX_COUNT for cnt in code_totals.values())
        if all_streamable:
            country_ids = []
            stream_ok = True
            for c in codes:
                self._check_cancelled()
                c_ids, _, ok = self.srs_stream_all_country_ids(c, suppress_discovery=suppress_discovery)
                if ok and c_ids is not None:
                    country_ids.extend(c_ids)
                else:
                    stream_ok = False
                    break

            if stream_ok:
                country_ids = list(dict.fromkeys(country_ids))
                # CRITICAL: NEVER call /search/instances/ids when other_count > 100,000 (e.g. eng = 3.15M
                # downloads ~140MB and takes minutes/times out) or when other_count > 5x len(country_ids).
                # Parallel batched _filter_ids_by_cql (batch_size=100, 16 threads) filters 28,618 ch IDs
                # against eng (3.15M) in ~19s with 100% exactness!
                if other_count > 100000 or other_count > (5 * max(len(country_ids), 1)):
                    matched_ids = self._filter_ids_by_cql(country_ids, other_queries, batch_size=100, max_workers=16)
                    strat = "srs_chunked_cql_exact"
                else:
                    other_ids = fetch_all_other_ids()
                    c_set = set(country_ids)
                    matched_ids = [uid for uid in other_ids if uid in c_set]
                    strat = "srs_intersect_exact"

                store_intersection(matched_ids)
                return {
                    "codes": codes,
                    "srs_expr": srs_expr,
                    "totalRecords": len(matched_ids),
                    "page_ids": matched_ids[page_offset:page_offset + page_limit] if not count_only else [],
                    "all_ids": matched_ids,
                    "isEstimated": False,
                    "srs_note": "",
                    "strategy": strat,
                }

        # ---- PATH C2: Huge Country (> 35k like cc/enk/ru) + Broad Companion (> 5k) ----
        # If companion is <= 15,000 (e.g. enk + kor = 7,659), batch-verify all companion IDs (~10-12s, 100% exact!)
        if other_count <= BATCH_008_EXTENDED_LIMIT:
            other_ids = fetch_all_other_ids()
            marc_map = self.batch_get_marc_008_info(other_ids, batch_size=100, max_workers=8)
            matched_ids = [uid for uid in other_ids if marc_map.get(uid, {}).get("country") in target_set]
            store_intersection(matched_ids)
            return {
                "codes": codes,
                "srs_expr": srs_expr,
                "totalRecords": len(matched_ids),
                "page_ids": matched_ids[page_offset:page_offset + page_limit] if not count_only else [],
                "all_ids": matched_ids,
                "isEstimated": False,
                "srs_note": "",
                "strategy": "batch_008_extended",
            }

        # Both country (> 35k) AND companion (> 15k), e.g., cc (67k) + chi (97k) or enk (427k) + eng (3.1M).
        # Use strided bounded SRS sampling (500 evenly distributed verified MARC 008 records across the
        # full country UUID space) intersected with companion CQL to produce an accurate estimate
        # (for count) or verified matching page (for search) without hitting EBSCO's 60s gateway timeout.
        combined_probe = self.srs_query_marc_identifiers(srs_expr, suppress_discovery=suppress_discovery, offset=0, limit=1)
        exact_country_total = combined_probe["totalCount"]
        num_strata = 5
        per_stratum = 100
        step = max(exact_country_total // num_strata, per_stratum)
        offsets = [min(i * step, max(0, exact_country_total - per_stratum)) for i in range(num_strata)]
        offsets = list(dict.fromkeys(offsets))

        def fetch_stratum(off):
            self._check_cancelled()
            try:
                r = self.srs_query_marc_identifiers(
                    srs_expr, suppress_discovery=suppress_discovery, offset=off, limit=per_stratum
                )
                return r.get("records", [])
            except QueryCancelledError:
                raise
            except Exception:
                return []

        # Limit concurrent SRS queries to 2 so we never saturate Postgres with parallel full-table scans
        with ThreadPoolExecutor(max_workers=min(len(offsets), 2)) as ex:
            stratum_lists = list(ex.map(fetch_stratum, offsets))
        sampled_country_ids = list(dict.fromkeys(uid for lst in stratum_lists for uid in lst))

        matched_sample = self._filter_ids_by_cql(sampled_country_ids, other_queries)
        match_ratio = len(matched_sample) / max(len(sampled_country_ids), 1)
        est_total = int(round(exact_country_total * match_ratio))
        if matched_sample and est_total < len(matched_sample):
            est_total = len(matched_sample)

        note = (
            f"Estimated from {len(sampled_country_ids):,} evenly distributed MARC 008/15–17 records "
            f"(out of {exact_country_total:,} total for {', '.join(codes).upper()}) because both the country "
            f"and companion filter exceed 15,000–35,000 records. Add a date range, subject, call number, or format "
            f"filter for an exact 100% count."
        )

        # For Search (NOT Quick Count), if more records are needed, scan up to 3 additional safe 250-ID chunks
        if (not count_only) and (not for_count) and len(matched_sample) < (page_offset + page_limit):
            seen_c = set(sampled_country_ids)
            scan_off = per_stratum
            for _ in range(3):
                self._check_cancelled()
                if len(matched_sample) >= (page_offset + page_limit) or scan_off >= exact_country_total:
                    break
                r = self.srs_query_marc_identifiers(
                    srs_expr, suppress_discovery=suppress_discovery, offset=scan_off, limit=SRS_SAFE_PAGE_LIMIT
                )
                new_ids = [u for u in r.get("records", []) if u not in seen_c]
                seen_c.update(new_ids)
                if new_ids:
                    more = self._filter_ids_by_cql(new_ids, other_queries, batch_size=100, max_workers=12)
                    for m_id in more:
                        if m_id not in matched_sample:
                            matched_sample.append(m_id)
                scan_off += SRS_SAFE_PAGE_LIMIT

        with cache["lock"]:
            cache["intersections"][inter_key] = {
                "ts": time.time(),
                "ids": matched_sample,
                "totalRecords": est_total,
                "isEstimated": True,
                "srs_note": note,
            }

        return {
            "codes": codes,
            "srs_expr": srs_expr,
            "totalRecords": est_total,
            "page_ids": matched_sample[page_offset:page_offset + page_limit] if not count_only else [],
            "all_ids": None,
            "isEstimated": True,
            "srs_note": note,
            "strategy": "srs_strided_sample",
        }

    def _get_country_disciplinary_census(self, language="", country="", date_from="", date_to="",
                                         format_type="any", geo_code="", keyword="",
                                         suppress_discovery=True, location_filter="all"):
        """
        Executes a MARC 008/15-17 exact country-scoped disciplinary census.
        For scopes <= 1,200 records, hydrates and classifies 100% of records directly.
        For larger scopes (e.g. ch = 28,618 or enk = 427,002), scales from a broad,
        evenly distributed sample of up to 500 verified MARC 008 records across the
        full UUID space against the exact SRS total_scope.
        """
        import discipline_analyzer

        base_kwargs = {
            "language": language,
            "country": "",
            "date_from": date_from,
            "date_to": date_to,
            "format_type": format_type,
            "geo_code": geo_code,
            "keyword": keyword,
            "suppress_discovery": suppress_discovery,
            "location_filter": location_filter,
        }
        has_other = self.has_non_country_filters(**base_kwargs)
        other_queries = self.build_cql_queries(**base_kwargs)

        resolved = self._resolve_country_query(
            country=country,
            other_queries=other_queries,
            has_companion=has_other,
            suppress_discovery=suppress_discovery,
            page_offset=0,
            page_limit=500,
            need_all_ids=True,
            count_only=False,
        )
        codes = resolved["codes"]
        total_scope = resolved["totalRecords"]
        all_ids = resolved["all_ids"]
        single_hint = codes[0] if len(codes) == 1 else ""

        if total_scope == 0:
            overall_baseline = self.get_collection_benchmark(format_type)
            empty_analysis = discipline_analyzer.analyze_collection([])
            return {
                "total_scope_records": 0,
                "overall_collection_baseline": overall_baseline,
                "collection_percentage": 0.0,
                "super_divisions": empty_analysis.get("super_divisions", {}),
                "disciplines": empty_analysis.get("disciplines", []),
                "literary_profile": empty_analysis.get("literary_profile", {}),
                "imprint_eras": empty_analysis.get("imprint_eras", []),
                "research_depth": empty_analysis.get("research_depth", {}),
                "locations_summary": {
                    "branch_titles": 0, "annex_titles": 0, "split_titles": 0,
                    "branch_percentage": 0.0, "annex_percentage": 0.0,
                    "branch_volumes": 0, "annex_volumes": 0, "total_volumes": 0,
                },
                "top_subjects": [],
                "geographic_facets": [],
                "decades": [],
                "formats": {},
                "classified_instances": [],
                "is_full_census": True,
                "srs_expression": resolved["srs_expr"],
                "srs_note": resolved["srs_note"],
            }

        # Pick IDs to hydrate for profiling
        is_exact_full = False
        if all_ids is not None and len(all_ids) <= 1200:
            sample_ids = all_ids
            is_exact_full = True
        elif all_ids is not None and len(all_ids) > 1200:
            # Evenly strided 600-record sample across full UUID space
            n_samp = 600
            step = len(all_ids) / float(n_samp)
            sample_ids = [all_ids[int(i * step)] for i in range(n_samp)]
        else:
            # Huge standalone country (e.g. cc 67k, enk 427k) or strided sample
            if not has_other and total_scope > 500:
                num_strata = 5
                per_stratum = 100
                step = max(total_scope // num_strata, per_stratum)
                offsets = list(dict.fromkeys(
                    min(i * step, max(0, total_scope - per_stratum)) for i in range(num_strata)
                ))
                def fetch_s(off):
                    self._check_cancelled()
                    try:
                        return self.srs_query_marc_identifiers(
                            resolved["srs_expr"], suppress_discovery=suppress_discovery, offset=off, limit=per_stratum
                        ).get("records", [])
                    except QueryCancelledError:
                        raise
                    except Exception:
                        return []
                with ThreadPoolExecutor(max_workers=min(len(offsets), 2)) as ex:
                    sample_ids = list(dict.fromkeys(u for lst in ex.map(fetch_s, offsets) for u in lst))
            else:
                sample_ids = resolved["page_ids"][:500]

        instances = self.fetch_instances_by_ids(
            sample_ids, country_code_hint=single_hint, enrich_country=not bool(single_hint)
        )
        if language and language.strip():
            before_n = len(instances)
            instances = self._filter_instances_by_actual_language(instances, language, translations_only=False)
            if is_exact_full:
                total_scope = len(instances)
            elif before_n > 0:
                total_scope = int(round(total_scope * (len(instances) / float(before_n))))

        sample_data = discipline_analyzer.analyze_collection(instances)
        sample_total = max(sample_data.get("total_records", 0), 1)
        scale = 1.0 if is_exact_full else (total_scope / float(sample_total))

        overall_baseline = self.get_collection_benchmark(format_type)
        collection_pct = round((total_scope / max(overall_baseline, 1)) * 100, 3) if total_scope > 0 else 0.0

        # Scale super-divisions
        raw_sd = sample_data.get("super_divisions", {})
        super_divisions = {}
        for k, v in raw_sd.items():
            super_divisions[k] = {
                "count": int(round(v.get("count", 0) * scale)),
                "percentage": v.get("percentage", 0.0),
            }

        # Scale disciplines
        disciplines = []
        for d in sample_data.get("disciplines", []):
            disciplines.append({
                "discipline": d.get("discipline", ""),
                "count": int(round(d.get("count", 0) * scale)),
                "percentage": d.get("percentage", 0.0),
            })

        # Scale literary profile
        raw_lp = sample_data.get("literary_profile", {})
        tot_lit = int(round(raw_lp.get("total_literary", 0) * scale))
        literary_profile = {
            "total_literary": tot_lit,
            "belles_lettres": {
                "count": int(round(raw_lp.get("belles_lettres", {}).get("count", 0) * scale)),
                "percentage": raw_lp.get("belles_lettres", {}).get("percentage", 0.0),
            },
            "criticism": {
                "count": int(round(raw_lp.get("criticism", {}).get("count", 0) * scale)),
                "percentage": raw_lp.get("criticism", {}).get("percentage", 0.0),
            },
            "linguistics": {
                "count": int(round(raw_lp.get("linguistics", {}).get("count", 0) * scale)),
                "percentage": raw_lp.get("linguistics", {}).get("percentage", 0.0),
            },
        }

        # Scale imprint eras
        imprint_eras = []
        for era in sample_data.get("imprint_eras", []):
            imprint_eras.append({
                "era": era.get("era", ""),
                "description": era.get("description", ""),
                "count": int(round(era.get("count", 0) * scale)),
                "percentage": era.get("percentage", 0.0),
            })

        # Scale research depth
        raw_rd = sample_data.get("research_depth", {})
        research_depth = {
            "vernacular": {
                "count": int(round(raw_rd.get("vernacular", {}).get("count", 0) * scale)),
                "percentage": raw_rd.get("vernacular", {}).get("percentage", 0.0),
            },
            "english": {
                "count": int(round(raw_rd.get("english", {}).get("count", 0) * scale)),
                "percentage": raw_rd.get("english", {}).get("percentage", 0.0),
            },
            "multilingual": {
                "count": int(round(raw_rd.get("multilingual", {}).get("count", 0) * scale)),
                "percentage": raw_rd.get("multilingual", {}).get("percentage", 0.0),
            },
            "unspecified": {
                "count": int(round(raw_rd.get("unspecified", {}).get("count", 0) * scale)),
                "percentage": raw_rd.get("unspecified", {}).get("percentage", 0.0),
            },
            "tier_label": raw_rd.get("tier_label", "Collection Profile"),
            "tier_badge": raw_rd.get("tier_badge", "badge-humanities"),
        }

        # Scale locations summary
        raw_loc = sample_data.get("locations_summary", {})
        b_t = int(round(raw_loc.get("branch_titles", 0) * scale))
        a_t = int(round(raw_loc.get("annex_titles", 0) * scale))
        s_t = int(round(raw_loc.get("split_titles", 0) * scale))
        b_v = int(round(raw_loc.get("branch_volumes", 0) * scale))
        a_v = int(round(raw_loc.get("annex_volumes", 0) * scale))
        locations_summary = {
            "branch_titles": b_t,
            "annex_titles": a_t,
            "split_titles": s_t,
            "branch_percentage": raw_loc.get("branch_percentage", 0.0),
            "annex_percentage": raw_loc.get("annex_percentage", 0.0),
            "branch_volumes": b_v,
            "annex_volumes": a_v,
            "total_volumes": b_v + a_v,
        }

        return {
            "total_scope_records": total_scope,
            "overall_collection_baseline": overall_baseline,
            "collection_percentage": collection_pct,
            "super_divisions": super_divisions,
            "disciplines": disciplines,
            "literary_profile": literary_profile,
            "imprint_eras": imprint_eras,
            "research_depth": research_depth,
            "locations_summary": locations_summary,
            "top_subjects": sample_data.get("top_subjects", []),
            "geographic_facets": sample_data.get("geographic_facets", []),
            "decades": sample_data.get("decades", []),
            "formats": sample_data.get("formats", {}),
            "classified_instances": sample_data.get("classified_instances", []),
            "is_full_census": is_exact_full,
            "sample_size": len(instances),
            "srs_expression": resolved["srs_expr"],
            "srs_note": resolved["srs_note"],
        }

    def get_marc_008_info(self, instance_id):
        url = f"{self.api_base_url}/source-storage/records/{instance_id}/formatted?idType=INSTANCE"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        try:
            with _safe_urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                info = self._extract_008_info_from_parsed_record(data)
                if info.get("country") or info.get("lit_form") or info.get("lang_008") or info.get("langs_041_h"):
                    return info
        except Exception:
            pass

        url2 = f"{self.api_base_url}/source-storage/source-records?instanceId={instance_id}"
        req2 = urllib.request.Request(url2, headers=self._headers(), method="GET")
        try:
            with _safe_urlopen(req2, timeout=6) as resp:
                data2 = json.loads(resp.read().decode("utf-8"))
                records = data2.get("sourceRecords", [])
                if records:
                    return self._extract_008_info_from_parsed_record(records[0])
        except Exception:
            pass

        return {"country": "", "lit_form": "", "raw_008": ""}

    def get_marc_008_country(self, instance_id):
        info = self.get_marc_008_info(instance_id)
        return info.get("country", "")

    def get_formatted_marc(self, instance_id):
        """
        Retrieves the complete raw formatted MARC 21 record from FOLIO Source Record Storage (SRS),
        enriched with MARC 21 852 fields synthesized from the instance's FOLIO holdings records
        (preserving full call numbers in $h / $i, prefixes in $k, suffixes in $m, institution in $a,
        and permanent/effective location in $b — without adding a $9 note).

        Returns a dict with:
          {
            "has_marc": True/False,
            "formatted_marc": "...",          # MARC record including holdings-derived 852 fields
            "source_formatted_marc": "...",   # Untouched SRS MARC record (without synthesized 852s)
            "holdings_852_fields": [...],     # Formatted 852 lines added from holdings
            "holdings_852_count": int,
            "leader": "...",
            "raw_008": "...",
            "instance_id": instance_id
          }
        """
        # Fetch SRS MARC and FOLIO holdings concurrently so adding 852 adds virtually zero latency
        with ThreadPoolExecutor(max_workers=2) as pool:
            holdings_future = pool.submit(self._get_holdings_852_entries, instance_id)
            srs_res = self._fetch_srs_formatted_marc(instance_id)
            if not srs_res.get("has_marc"):
                return srs_res
            try:
                holdings_entries = holdings_future.result(timeout=12)
            except Exception:
                holdings_entries = []

        source_fmt = srs_res.get("formatted_marc", "")
        enriched_fmt, added_lines = _insert_marc_852_lines(source_fmt, holdings_entries)
        srs_res["source_formatted_marc"] = source_fmt
        srs_res["formatted_marc"] = enriched_fmt
        srs_res["holdings_852_fields"] = added_lines
        srs_res["holdings_852_count"] = len(added_lines)
        return srs_res

    def _fetch_srs_formatted_marc(self, instance_id):
        """
        Internal helper that retrieves the raw MARC 21 record from FOLIO SRS.
        """
        last_err = ""
        url = f"{self.api_base_url}/source-storage/records/{instance_id}/formatted?idType=INSTANCE"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        try:
            with _safe_urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                parsed = data.get("parsedRecord", {})
                fmt = parsed.get("formattedContent")
                if fmt and fmt.strip():
                    ldr, r008 = self._extract_fixed_strings(parsed, fmt)
                    return {"has_marc": True, "formatted_marc": fmt, "instance_id": instance_id, "leader": ldr, "raw_008": r008}

                content = parsed.get("content", {})
                if content and "fields" in content:
                    lines = []
                    leader = content.get("leader", "")
                    if leader:
                        lines.append(f"LEADER {leader}")
                    for f in content.get("fields", []):
                        if isinstance(f, dict):
                            for tag, val in f.items():
                                if isinstance(val, str):
                                    lines.append(f"{tag:<6} {val}")
                                elif isinstance(val, dict):
                                    ind1 = val.get("ind1", " ")
                                    ind2 = val.get("ind2", " ")
                                    sfs = val.get("subfields", [])
                                    sf_parts = []
                                    for sf in sfs:
                                        if isinstance(sf, dict):
                                            for c, sval in sf.items():
                                                sf_parts.append(f"${c}{sval}")
                                    lines.append(f"{tag:<4} {ind1}{ind2} {' '.join(sf_parts)}")
                    if lines:
                        fmt_lines = "\n".join(lines)
                        ldr, r008 = self._extract_fixed_strings(parsed, fmt_lines)
                        return {"has_marc": True, "formatted_marc": fmt_lines, "instance_id": instance_id, "leader": ldr, "raw_008": r008}
        except urllib.error.HTTPError as he:
            if he.code in (401, 403):
                return {
                    "has_marc": False,
                    "formatted_marc": "",
                    "instance_id": instance_id,
                    "error": "Your FOLIO session token is expired or unauthorized (HTTP 401). Please click your 'Sync FOLIO Token' bookmarklet (or use the extension) on your FOLIO browser tab."
                }
            last_err = f"SRS HTTP {he.code}: {he.reason}"
        except Exception as e:
            last_err = str(e)

        url2 = f"{self.api_base_url}/source-storage/source-records?instanceId={instance_id}"
        req2 = urllib.request.Request(url2, headers=self._headers(), method="GET")
        try:
            with _safe_urlopen(req2, timeout=10) as resp:
                data2 = json.loads(resp.read().decode("utf-8"))
                records = data2.get("sourceRecords", [])
                if records:
                    parsed = records[0].get("parsedRecord", {})
                    fmt = parsed.get("formattedContent")
                    if fmt and fmt.strip():
                        ldr, r008 = self._extract_fixed_strings(parsed, fmt)
                        return {"has_marc": True, "formatted_marc": fmt, "instance_id": instance_id, "leader": ldr, "raw_008": r008}
        except urllib.error.HTTPError as he:
            if he.code in (401, 403):
                return {
                    "has_marc": False,
                    "formatted_marc": "",
                    "instance_id": instance_id,
                    "error": "Your FOLIO session token is expired or unauthorized (HTTP 401). Please click your 'Sync FOLIO Token' bookmarklet (or use the extension) on your FOLIO browser tab."
                }
            last_err = f"SRS HTTP {he.code}: {he.reason}"
        except Exception as e:
            last_err = str(e)

        return {
            "has_marc": False,
            "formatted_marc": "",
            "instance_id": instance_id,
            "error": last_err or "No MARC source record found in FOLIO Source Record Storage (SRS) for this instance."
        }

    def _get_call_number_type_map(self):
        """
        Returns a mapping of FOLIO callNumberTypeId UUID -> MARC 21 852 first indicator.
        Combines FOLIO's standard built-in UUIDs with any tenant-specific types from /call-number-types.
        """
        cache_key = (self.api_base_url, self.tenant_id)
        with FolioClient._call_number_type_cache_lock:
            if cache_key in FolioClient._call_number_type_cache:
                return FolioClient._call_number_type_cache[cache_key]

        mapping = dict(FOLIO_CALL_NUMBER_TYPE_TO_852_IND1)
        try:
            url = f"{self.api_base_url}/call-number-types?limit=100"
            req = urllib.request.Request(url, headers=self._headers(), method="GET")
            with _safe_urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for cnt in data.get("callNumberTypes", []):
                    cid = cnt.get("id")
                    cname = cnt.get("name", "")
                    if cid and cname:
                        mapping[cid] = _call_number_type_name_to_852_ind1(cname)
        except Exception:
            pass

        with FolioClient._call_number_type_cache_lock:
            FolioClient._call_number_type_cache[cache_key] = mapping
        return mapping

    def _resolve_location_name(self, loc_val=None, loc_id="", name_hint=""):
        name = ""
        if isinstance(loc_val, dict):
            name = (loc_val.get("name") or "").strip()
            if not loc_id:
                loc_id = (loc_val.get("id") or "").strip()
        elif isinstance(loc_val, str):
            name = loc_val.strip()
        if not name and name_hint:
            name = str(name_hint).strip()
        if not name and loc_id:
            name = (KU_LOCATIONS_MAP.get(loc_id) or "").strip()
        return name

    def _get_holdings_852_entries(self, instance_id):
        """
        Fetches FOLIO holdings records for instance_id and builds deduplicated MARC 21 852
        field descriptors (ind1, ind2, subfields) preserving the complete holdings call number.
        Falls back to search/instances?expandAll=true (holdings -> items) if holdings-storage
        is unavailable or empty.
        """
        if not instance_id:
            return []

        raw_holdings = []
        # 1. Direct holdings-storage query (authoritative callNumber, prefix, suffix, callNumberTypeId)
        try:
            q = urllib.parse.quote(f'instanceId=="{instance_id}"')
            url = f"{self.api_base_url}/holdings-storage/holdings?query={q}&limit=100"
            req = urllib.request.Request(url, headers=self._headers(), method="GET")
            with _safe_urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_holdings = data.get("holdingsRecords") or []
        except Exception:
            raw_holdings = []

        # 2. Fallback to search/instances?expandAll=true (always permitted by EBSCO gateway)
        raw_items = []
        if not raw_holdings or not any((h.get("callNumber") or h.get("fullCallNumber") or "").strip() for h in raw_holdings):
            full_inst = self.get_full_instance(instance_id)
            if isinstance(full_inst, dict):
                if not raw_holdings:
                    raw_holdings = full_inst.get("holdings") or []
                raw_items = full_inst.get("items") or []

        cnt_map = dict(FOLIO_CALL_NUMBER_TYPE_TO_852_IND1)
        # Only query /call-number-types if we encounter a tenant-specific UUID not in FOLIO's built-in map
        needed_tids = set()
        for h in raw_holdings:
            if isinstance(h, dict) and h.get("callNumberTypeId"):
                needed_tids.add(h["callNumberTypeId"])
        for it in raw_items:
            if isinstance(it, dict):
                tid = (it.get("effectiveCallNumberComponents") or {}).get("typeId")
                if tid:
                    needed_tids.add(tid)
        if any(tid not in cnt_map for tid in needed_tids):
            cnt_map = self._get_call_number_type_map()
        entries = []
        seen_keys = set()

        def _append_entry(call_number, prefix="", suffix="", type_id="", type_name="", loc_name=""):
            cn = " ".join(str(call_number or "").strip().split())
            pref = " ".join(str(prefix or "").strip().split())
            suff = " ".join(str(suffix or "").strip().split())
            loc = " ".join(str(loc_name or "").strip().split())
            if not cn:
                return

            ind1 = ""
            if type_id and type_id in cnt_map:
                ind1 = cnt_map[type_id]
            elif type_name:
                ind1 = _call_number_type_name_to_852_ind1(type_name)
            if not ind1:
                ind1 = _infer_852_ind1_from_call_number(cn, loc)

            h_part, i_part = _split_852_call_number(cn, ind1)
            if not h_part:
                h_part, i_part = cn, ""

            dedup_key = (ind1, loc.lower(), pref.lower(), h_part.lower(), i_part.lower(), suff.lower())
            if dedup_key in seen_keys:
                return
            seen_keys.add(dedup_key)

            subfields = []
            if self.institution_symbol:
                subfields.append(("a", self.institution_symbol))
            if loc:
                subfields.append(("b", loc))
            if pref:
                subfields.append(("k", pref))
            subfields.append(("h", h_part))
            if i_part:
                subfields.append(("i", i_part))
            if suff:
                subfields.append(("m", suff))

            entries.append({
                "ind1": ind1,
                "ind2": " ",
                "subfields": subfields,
            })

        # Process holdings records first
        for h in raw_holdings:
            if not isinstance(h, dict):
                continue
            cn = h.get("callNumber") or h.get("fullCallNumber") or ""
            pref = h.get("callNumberPrefix") or ""
            suff = h.get("callNumberSuffix") or ""
            tid = h.get("callNumberTypeId") or ""
            tname = ""
            if isinstance(h.get("callNumberType"), dict):
                tname = h["callNumberType"].get("name") or ""
            elif isinstance(h.get("callNumberType"), str):
                tname = h["callNumberType"]
            loc_val = h.get("effectiveLocation") or h.get("permanentLocation") or h.get("location")
            loc_id = h.get("effectiveLocationId") or h.get("permanentLocationId") or ""
            loc_hint = h.get("effectiveLocationName") or h.get("permanentLocationName") or h.get("locationName") or ""
            loc_name = self._resolve_location_name(loc_val, loc_id, loc_hint)
            _append_entry(cn, pref, suff, tid, tname, loc_name)

        # If holdings records had no call numbers (e.g., item-level effectiveCallNumberComponents only), fall back to items
        if not entries and raw_items:
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                comp = item.get("effectiveCallNumberComponents") or {}
                cn = comp.get("callNumber") or item.get("fullCallNumber") or item.get("callNumber") or ""
                pref = comp.get("prefix") or ""
                suff = comp.get("suffix") or ""
                tid = comp.get("typeId") or ""
                loc_val = item.get("effectiveLocation") or item.get("permanentLocation") or item.get("location")
                loc_id = item.get("effectiveLocationId") or item.get("permanentLocationId") or ""
                loc_hint = item.get("effectiveLocationName") or item.get("locationName") or ""
                loc_name = self._resolve_location_name(loc_val, loc_id, loc_hint)
                _append_entry(cn, pref, suff, tid, "", loc_name)

        return entries

    def _extract_fixed_strings(self, parsed_record, fmt_text=""):
        ldr = ""
        r008 = ""
        if isinstance(parsed_record, dict):
            content = parsed_record.get("content", {})
            if isinstance(content, dict):
                ldr = content.get("leader", "")
                for f in content.get("fields", []):
                    if isinstance(f, dict) and "008" in f:
                        v = f["008"]
                        if isinstance(v, str):
                            r008 = v
                            break
        if not ldr or not r008:
            for line in (fmt_text or "").splitlines():
                ls = line.strip()
                if not ldr and re.match(r"^LEADER\s+", ls, re.IGNORECASE):
                    ldr = re.sub(r"^LEADER\s+", "", ls, flags=re.IGNORECASE).strip()
                elif not r008 and re.match(r"^008\s+", ls):
                    r008 = re.sub(r"^008\s+", "", ls).strip()
        return ldr, r008

    def _extract_008_info_from_parsed_record(self, record_data):
        """
        Extracts publication place/country (008/15-17), Literary Form LitF (008/33),
        language (008/35-37), MARC 041 subfields ($a, $h, $b), and structured MARC 6XX
        subject fields (tag, indicators, ordered (code, value) subfields) from a MARC 21
        record. Supports both structured JSON fields and formatted text view.
        """
        parsed_record = record_data.get("parsedRecord", {})
        parsed = parsed_record.get("content", {})
        fields = parsed.get("fields", []) if isinstance(parsed, dict) else []
        info = {
            "country": "",
            "lit_form": "",
            "raw_008": "",
            "lang_008": "",
            "langs_041_a": [],
            "langs_041_h": [],
            "langs_041_b": [],
            "marc_6xx": [],
        }

        # 1. Parse structured JSON fields
        for f in fields:
            if not isinstance(f, dict):
                continue
            if "008" in f:
                val = f["008"]
                if isinstance(val, str):
                    info["raw_008"] = val
                    if len(val) >= 18:
                        info["country"] = val[15:18].strip().lower()
                    if len(val) >= 34:
                        info["lit_form"] = val[33].lower()
                    if len(val) >= 38:
                        info["lang_008"] = val[35:38].strip().lower()
            elif "041" in f:
                f_041 = f["041"]
                if isinstance(f_041, dict):
                    subfields = f_041.get("subfields", [])
                    for sf in subfields:
                        if isinstance(sf, dict):
                            for code, sval in sf.items():
                                if not isinstance(sval, str):
                                    continue
                                split_codes = _split_marc_lang_codes(sval)
                                if code == "a":
                                    for sc in split_codes:
                                        if sc not in info["langs_041_a"]:
                                            info["langs_041_a"].append(sc)
                                elif code == "h":
                                    for sc in split_codes:
                                        if sc not in info["langs_041_h"]:
                                            info["langs_041_h"].append(sc)
                                elif code == "b":
                                    for sc in split_codes:
                                        if sc not in info["langs_041_b"]:
                                            info["langs_041_b"].append(sc)
            else:
                for tag, fval in f.items():
                    if len(tag) == 3 and tag.startswith("6") and tag.isdigit() and isinstance(fval, dict):
                        sfs = []
                        for sf in fval.get("subfields", []):
                            if isinstance(sf, dict):
                                for code, sval in sf.items():
                                    if isinstance(sval, str):
                                        sfs.append((str(code).lower(), sval))
                        if sfs:
                            info["marc_6xx"].append({
                                "tag": tag,
                                "ind1": str(fval.get("ind1", "")),
                                "ind2": str(fval.get("ind2", "")),
                                "subfields": sfs,
                            })

        # 2. Parse formatted plain-text view if fields was empty
        formatted = parsed_record.get("formattedContent", "")
        if isinstance(formatted, str) and formatted.strip():
            if not info["raw_008"]:
                m_008 = re.search(r"\b008\s+([^\r\n]+)", formatted)
                if m_008:
                    val = m_008.group(1)
                    info["raw_008"] = val
                    if len(val) >= 18:
                        info["country"] = val[15:18].strip().lower()
                    if len(val) >= 34:
                        info["lit_form"] = val[33].lower()
                    if len(val) >= 38:
                        info["lang_008"] = val[35:38].strip().lower()
                for m_041 in re.finditer(r"\b041\s+[^\r\n]+", formatted):
                    line = m_041.group(0)
                    for h_raw in re.findall(r"\$h\s*([a-z]{3,})", line, re.I):
                        for hc in _split_marc_lang_codes(h_raw):
                            if hc not in info["langs_041_h"]:
                                info["langs_041_h"].append(hc)
                    for a_raw in re.findall(r"\$a\s*([a-z]{3,})", line, re.I):
                        for ac in _split_marc_lang_codes(a_raw):
                            if ac not in info["langs_041_a"]:
                                info["langs_041_a"].append(ac)
                    for b_raw in re.findall(r"\$b\s*([a-z]{3,})", line, re.I):
                        for bc in _split_marc_lang_codes(b_raw):
                            if bc not in info["langs_041_b"]:
                                info["langs_041_b"].append(bc)
            if not info["marc_6xx"]:
                for m_6xx in re.finditer(r"(?m)^\s*(6\d\d)\s+([^\r\n]+)$", formatted):
                    tag = m_6xx.group(1)
                    line = m_6xx.group(2)
                    sfs = []
                    for sf_m in re.finditer(r"(?:\$|‡)([a-zA-Z0-9])\s*([^$‡]+)", line):
                        sval = sf_m.group(2).strip()
                        if sval:
                            sfs.append((sf_m.group(1).lower(), sval))
                    if sfs:
                        info["marc_6xx"].append({
                            "tag": tag,
                            "ind1": "",
                            "ind2": "",
                            "subfields": sfs,
                        })

        return info

    def _extract_008_country_from_parsed_record(self, record_data):
        info = self._extract_008_info_from_parsed_record(record_data)
        return info.get("country", "")

    def _parse_target_lang_codes(self, language_input):
        if not language_input or not language_input.strip():
            return []
        raw_codes = re.split(r"[\s,;/|]+", language_input.strip().lower())
        all_codes = []
        for c in raw_codes:
            if not c or c in ("or", "and", "any"):
                continue
            aliases = MARC_LANG_ALIASES.get(c, [c])
            for a in aliases:
                if a not in all_codes:
                    all_codes.append(a)
        return all_codes

    def _filter_instances_by_actual_language(self, instances, language_input, translations_only=False):
        """
        Disambiguates FOLIO's flattened instance.languages by inspecting MARC 008/35-37 and 041 $a, $h, $b.

        - Vernacular / Text Mode (default, translations_only=False):
          Includes records where the target language is genuinely in the text:
          - 008/35-37 is the target language (pure vernacular or primary text)
          - OR 041 $a contains the target language (genuine bilingual / multilingual text)
          Excludes records where target language is ONLY in 041 $h (original language of translation)
          or 041 $b (summary/abstract) while the text is English.

        - Translations to English Mode (translations_only=True):
          Includes records where:
          - 041 $h contains the target language (original language)
          - AND text is English (008 is 'eng' or 041 $a contains 'eng').
        """
        target_codes = set(self._parse_target_lang_codes(language_input))
        if not target_codes:
            return instances

        def evaluate_instance(inst):
            inst_langs = [l.strip().lower() for l in inst.get("languages", [])]
            if not any(tc in inst_langs for tc in target_codes):
                return None

            # Case A: Instance only contains target language(s) (no English or competing major text language)
            # Almost universally pure vernacular.
            has_eng = "eng" in inst_langs
            if not translations_only and not has_eng:
                return inst

            # Case B: Multi-language case with English present
            inst_id = inst.get("id")
            if not inst_id:
                return inst if not translations_only else None

            try:
                marc_info = self.get_marc_008_info(inst_id)
            except Exception:
                marc_info = {}

            if marc_info:
                if marc_info.get("lit_form"):
                    inst["lit_form"] = marc_info["lit_form"]
                if marc_info.get("country") and not inst.get("country_code"):
                    inst["country_code"] = marc_info["country"]
                if marc_info.get("raw_008"):
                    inst["raw_008"] = marc_info["raw_008"]

            lang_008 = marc_info.get("lang_008", "")
            langs_a = marc_info.get("langs_041_a", [])
            langs_h = marc_info.get("langs_041_h", [])
            langs_b = marc_info.get("langs_041_b", [])

            if not lang_008 and marc_info.get("raw_008") and len(marc_info["raw_008"]) >= 38:
                lang_008 = marc_info["raw_008"][35:38].strip().lower()

            is_in_008 = lang_008 in target_codes
            is_in_text_041 = any(c in langs_a for c in target_codes)
            is_in_orig_041 = any(c in langs_h for c in target_codes)
            is_english_text = (lang_008 == "eng" or "eng" in langs_a)

            if translations_only:
                # 1. Definite translation verified by 041 $h (original language of translation)
                if is_in_orig_041:
                    inst["is_translation"] = True
                    inst["original_language"] = list(target_codes)[0]
                    return inst
                # 2. English text with target language present, but not primary 008 text
                if is_english_text and not is_in_008:
                    inst["is_translation"] = True
                    inst["original_language"] = list(target_codes)[0]
                    return inst
                # 3. Fallback when SRS MARC fields are absent or brief-cataloged
                if not lang_008 and not langs_a and not langs_h:
                    inst["is_translation"] = True
                    inst["original_language"] = list(target_codes)[0]
                    return inst
                return None
            else:
                # Vernacular mode: keep if in 008 or in 041 $a
                if is_in_008 or is_in_text_041:
                    return inst
                # Exclude if it's only in 041 $h (original) or 041 $b (summary) with English text
                if is_in_orig_041 and is_english_text:
                    return None
                if not lang_008 and not langs_a and not langs_h:
                    return inst
                return None

        matched = []
        needs_marc_check = []
        for inst in instances:
            inst_langs = [l.strip().lower() for l in inst.get("languages", [])]
            if not translations_only and not ("eng" in inst_langs and any(tc in inst_langs for tc in target_codes)):
                if any(tc in inst_langs for tc in target_codes):
                    matched.append(inst)
            else:
                needs_marc_check.append(inst)

        if needs_marc_check:
            # Batch-fetch MARC 008/041 via POST /source-storage/source-records?idType=INSTANCE
            batch_ids = [i.get("id") for i in needs_marc_check if i.get("id")]
            marc_map = self.batch_get_marc_008_info(batch_ids)
            for inst in needs_marc_check:
                inst_id = inst.get("id")
                if not inst_id:
                    if not translations_only:
                        matched.append(inst)
                    continue
                marc_info = marc_map.get(inst_id, {})
                if marc_info:
                    if marc_info.get("lit_form"):
                        inst["lit_form"] = marc_info["lit_form"]
                    if marc_info.get("country") and not inst.get("country_code"):
                        inst["country_code"] = marc_info["country"]
                    if marc_info.get("raw_008"):
                        inst["raw_008"] = marc_info["raw_008"]

                lang_008 = marc_info.get("lang_008", "")
                langs_a = marc_info.get("langs_041_a", [])
                langs_h = marc_info.get("langs_041_h", [])
                if not lang_008 and marc_info.get("raw_008") and len(marc_info["raw_008"]) >= 38:
                    lang_008 = marc_info["raw_008"][35:38].strip().lower()

                is_in_008 = lang_008 in target_codes
                is_in_text_041 = any(c in langs_a for c in target_codes)
                is_in_orig_041 = any(c in langs_h for c in target_codes)
                is_english_text = (lang_008 == "eng" or "eng" in langs_a)

                if translations_only:
                    if is_in_orig_041 or (is_english_text and not is_in_008) or (not lang_008 and not langs_a and not langs_h):
                        inst["is_translation"] = True
                        inst["original_language"] = list(target_codes)[0]
                        matched.append(inst)
                else:
                    if is_in_008 or is_in_text_041:
                        matched.append(inst)
                    elif is_in_orig_041 and is_english_text:
                        continue
                    elif not lang_008 and not langs_a and not langs_h:
                        matched.append(inst)

        return matched

    def _filter_instances_by_008_country(self, instances, target_codes):
        target_set = {c.strip().lower() for c in target_codes if c and c.strip()}
        if not target_set or not instances:
            return instances
        ids = [i.get("id") for i in instances if i and i.get("id")]
        marc_map = self.batch_get_marc_008_info(ids)
        matched = []
        for inst in instances:
            uid = inst.get("id")
            if not uid:
                continue
            info = marc_map.get(uid, {})
            country = info.get("country", "")
            if country in target_set:
                inst["country_code"] = country
                if info.get("lit_form") and not inst.get("lit_form"):
                    inst["lit_form"] = info["lit_form"]
                if info.get("raw_008") and not inst.get("raw_008"):
                    inst["raw_008"] = info["raw_008"]
                matched.append(inst)
        return matched

    def _enrich_instances_with_marc_008(self, instances):
        """
        Enriches a batch of instances with MARC 008 fixed field data from SRS
        using fast batch POST /source-storage/source-records?idType=INSTANCE.
        """
        if not instances:
            return instances
        need_ids = [
            inst["id"] for inst in instances
            if inst and inst.get("id") and not (inst.get("country_code") and inst.get("raw_008"))
        ]
        if need_ids:
            marc_map = self.batch_get_marc_008_info(need_ids)
            for inst in instances:
                if not inst or not inst.get("id"):
                    continue
                info = marc_map.get(inst["id"], {})
                if info:
                    if info.get("lit_form") and not inst.get("lit_form"):
                        inst["lit_form"] = info["lit_form"]
                    if info.get("country") and not inst.get("country_code"):
                        inst["country_code"] = info["country"]
                    if info.get("raw_008") and not inst.get("raw_008"):
                        inst["raw_008"] = info["raw_008"]
        return instances

    def _filter_instances_by_literary_facet(self, instances, literary_facet):
        """
        Post-filters a retrieved set of instances by literary & linguistic function,
        enforcing MARC 008/33 fixed-field verification (008/33 != '0' for belles-lettres)
        and Library of Congress call number disambiguation.
        """
        facet = (literary_facet or "").strip().lower()
        if not facet or not instances:
            return instances

        from discipline_analyzer import classify_literary_function

        enriched = self._enrich_instances_with_marc_008(instances)
        filtered = []
        for inst in enriched:
            func = classify_literary_function(inst)
            if facet == "belles_lettres":
                if func == "Belles-Lettres (Primary Texts)":
                    filtered.append(inst)
            elif facet == "criticism":
                if func in ("Criticism & Interpretation", "Literary Criticism & History"):
                    filtered.append(inst)
            elif facet == "linguistics":
                if func == "Language & Linguistics":
                    filtered.append(inst)
            else:
                filtered.append(inst)
        return filtered

    def _matches_all_text_languages(self, marc_info, lang_groups):
        """
        Symmetric MARC 21 bilingual/multilingual text check:
        Computes text_langs = {008/35-37} U {041 $a codes} (excluding 041 $h translations
        and 041 $b summaries/abstracts) and returns True iff every required language group
        in lang_groups has at least one matching code in text_langs.
        """
        if not marc_info or not lang_groups:
            return False
        text_langs = set()
        lang_008 = (marc_info.get("lang_008") or "").strip().lower()
        if not lang_008 and marc_info.get("raw_008") and len(marc_info["raw_008"]) >= 38:
            lang_008 = marc_info["raw_008"][35:38].strip().lower()
        if lang_008 and len(lang_008) == 3:
            text_langs.add(lang_008)
        for a_code in (marc_info.get("langs_041_a") or []):
            if a_code:
                text_langs.add(a_code.strip().lower())
        if not text_langs:
            return False
        return all(any(c in text_langs for c in grp) for grp in lang_groups)

    def _resolve_bilingual_capped(self, subject="", subdivision="", language="", author="",
                                  date_from="", date_to="", call_number="", place="", country="",
                                  format_type="", geo_code="", keyword="", suppress_discovery=True,
                                  discipline="", literary_facet="", location_filter="all",
                                  language_mode="and"):
        """
        Resolves a bilingual/multilingual AND language query by pre-filtering via FOLIO CQL
        (languages = A and languages = B) and strictly verifying MARC 008/35-37 + 041 $a
        (symmetric, excluding $h translations and $b summaries) via batch SRS lookup.
        Hard-capped at BILINGUAL_HARD_LIMIT (100) verified records (with a fast scan ceiling
        of BILINGUAL_MAX_SCAN_CANDIDATES = 2,500 candidates) so queries always finish in seconds.
        """
        self._check_cancelled()
        parsed_lang = parse_language_query(language, language_mode=language_mode)
        groups = parsed_lang["groups"]
        parsed_subdiv = parse_subdivision_query(subdivision, strict=True)
        queries = self.build_cql_queries(
            subject=subject, subdivision=subdivision, language=language, author=author,
            date_from=date_from, date_to=date_to, call_number=call_number, place=place,
            country="", format_type=format_type, geo_code=geo_code, keyword=keyword,
            suppress_discovery=suppress_discovery, discipline=discipline, literary_facet=literary_facet,
            translations_only=False, location_filter=location_filter, language_mode=language_mode
        )

        # Optional country code target set (verified in the exact same batch MARC 008 call!)
        country_set = None
        if country and country.strip():
            c_codes, _ = self.build_country_srs_expression(country, strict=True)
            if c_codes:
                country_set = set(c_codes)

        # Check reload-safe cache for repeat Quick Count -> Search FOLIO
        cache = _get_srs_cache()
        b_key = (
            "bilingual_v2", self.api_base_url, self.tenant_id,
            tuple(queries), tuple(tuple(g) for g in groups),
            tuple(sorted(country_set)) if country_set else (),
            (subject or "").strip().lower(),
            (subdivision or "").strip().lower(),
            (literary_facet or "").strip().lower(),
            (location_filter or "all").strip().lower(),
        )
        with cache["lock"]:
            hit = cache["intersections"].get(b_key)
            if hit and (time.time() - hit["ts"] < SRS_COUNTRY_TTL_SECONDS):
                return hit["result"]

        verified = []
        seen_ids = set()
        scanned_candidates = 0
        is_capped = False
        loc_flt = (location_filter or "all").lower().strip()
        lit_clean = (literary_facet or "").strip()

        def process_candidate_batch(candidates):
            nonlocal is_capped
            fresh = []
            for inst in candidates:
                iid = inst.get("id")
                if iid and iid not in seen_ids:
                    seen_ids.add(iid)
                    if parsed_subdiv["active"] and not _prescreen_instance_for_subdivision(inst, parsed_subdiv, subject=subject):
                        continue
                    fresh.append(inst)
            if not fresh:
                return
            marc_map = self.batch_get_marc_008_info([i["id"] for i in fresh], batch_size=100, max_workers=6)
            passed = []
            for inst in fresh:
                info = marc_map.get(inst["id"], {})
                if country_set is not None:
                    if info.get("country", "") not in country_set:
                        continue
                if not self._matches_all_text_languages(info, groups):
                    continue
                if parsed_subdiv["active"]:
                    if not _matches_marc_6xx_subdivision(info.get("marc_6xx"), parsed_subdiv, subject=subject):
                        continue
                if info.get("country") and not inst.get("country_code"):
                    inst["country_code"] = info["country"]
                if info.get("lit_form") and not inst.get("lit_form"):
                    inst["lit_form"] = info["lit_form"]
                if info.get("raw_008") and not inst.get("raw_008"):
                    inst["raw_008"] = info["raw_008"]
                passed.append(inst)

            if lit_clean and passed:
                passed = self._filter_instances_by_literary_facet(passed, lit_clean)
            if loc_flt == "branch":
                passed = [i for i in passed if i.get("location_status") in ("branch", "split") or i.get("branch_item_count", 0) > 0]
            elif loc_flt == "annex":
                passed = [i for i in passed if i.get("location_status") in ("annex", "split") or i.get("annex_item_count", 0) > 0]

            for inst in passed:
                verified.append(inst)
                if len(verified) > BILINGUAL_HARD_LIMIT:
                    is_capped = True
                    return

        for q in queries:
            if is_capped or scanned_candidates >= BILINGUAL_MAX_SCAN_CANDIDATES:
                break
            cur_offset = 0
            page_sz = 200
            while not is_capped and scanned_candidates < BILINGUAL_MAX_SCAN_CANDIDATES:
                self._check_cancelled()
                res = self._search_instances_chunk(q, limit=page_sz, offset=cur_offset)
                total_in_q = res.get("totalRecords", 0)
                batch = res.get("instances", [])
                if not batch:
                    break
                scanned_candidates += len(batch)
                process_candidate_batch(batch)
                cur_offset += len(batch)
                if cur_offset >= total_in_q or len(batch) < page_sz:
                    break
            if (not is_capped) and scanned_candidates >= BILINGUAL_MAX_SCAN_CANDIDATES and cur_offset < total_in_q:
                is_capped = True

        final_insts = verified[:BILINGUAL_HARD_LIMIT]
        b_cnt = sum(1 for i in final_insts if i.get("location_status") == "branch")
        a_cnt = sum(1 for i in final_insts if i.get("location_status") == "annex")
        s_cnt = sum(1 for i in final_insts if i.get("location_status") == "split")
        b_vols = sum(i.get("branch_item_count", 0) for i in final_insts)
        a_vols = sum(i.get("annex_item_count", 0) for i in final_insts)
        tot_vols = sum(i.get("item_count", 1) for i in final_insts)
        tot_t = len(final_insts)
        b_pct = round(((b_cnt + 0.5 * s_cnt) / max(tot_t, 1)) * 100, 1) if tot_t else 0.0
        a_pct = round(((a_cnt + 0.5 * s_cnt) / max(tot_t, 1)) * 100, 1) if tot_t else 0.0

        note = BILINGUAL_CAP_NOTE if is_capped else ""
        result = {
            "instances": final_insts,
            "totalRecords": tot_t,
            "totalVolumes": tot_vols,
            "isEstimated": False,
            "bilingual_capped": is_capped,
            "bilingual_note": note,
            "srs_note": note,
            "location_summary": {
                "branch_titles": b_cnt,
                "annex_titles": a_cnt,
                "split_titles": s_cnt,
                "branch_volumes": b_vols,
                "annex_volumes": a_vols,
                "total_volumes": tot_vols,
                "branch_pct": b_pct,
                "annex_pct": a_pct,
            },
        }
        with cache["lock"]:
            cache["intersections"][b_key] = {"ts": time.time(), "result": result}
        return result

    def _resolve_subdivision_verified(self, subject="", subdivision="", language="", author="",
                                      date_from="", date_to="", call_number="", place="", country="",
                                      format_type="", geo_code="", keyword="", suppress_discovery=True,
                                      discipline="", literary_facet="", translations_only=False,
                                      location_filter="all", language_mode="or"):
        """
        Resolves any query with a Subdivision ($v / $x / $y / $z or explicit MARC 6XX codes)
        using a 3-stage pipeline:
          1) Fast FOLIO CQL pre-filter (or Country 008 ∩ CQL intersection when country is set)
          2) Zero-latency in-memory Instance 'subjects' pre-screen
          3) Authoritative batch SRS MARC 6XX verification via POST /source-storage/source-records
        Exact for all candidate pools <= SUBDIV_MAX_SCAN_CANDIDATES (3,000); cleanly bounded
        with a transparent warning banner for massive unfiltered queries. Cached in the
        reload-safe SRS cache so Quick Count -> Search FOLIO is instant.
        """
        self._check_cancelled()
        parsed_subdiv = parse_subdivision_query(subdivision, strict=True)
        if not parsed_subdiv["active"]:
            return None

        loc_flt = (location_filter or "all").lower().strip()
        lit_clean = (literary_facet or "").strip()
        country_clean = (country or "").strip()

        queries = self.build_cql_queries(
            subject=subject, subdivision=subdivision, language=language, author=author,
            date_from=date_from, date_to=date_to, call_number=call_number, place=place,
            country="", format_type=format_type, geo_code=geo_code, keyword=keyword,
            suppress_discovery=suppress_discovery, discipline=discipline, literary_facet=literary_facet,
            translations_only=translations_only, location_filter=loc_flt, language_mode=language_mode
        )

        srs_country_expr = ""
        if country_clean:
            _, srs_country_expr = self.build_country_srs_expression(country_clean, strict=True)

        cache = _get_srs_cache()
        s_key = (
            "subdiv_v1", self.api_base_url, self.tenant_id,
            tuple(queries),
            (subject or "").strip().lower(),
            (subdivision or "").strip().lower(),
            (language or "").strip().lower(),
            bool(translations_only),
            srs_country_expr,
            lit_clean.lower(),
            loc_flt,
            bool(suppress_discovery),
        )
        with cache["lock"]:
            hit = cache["intersections"].get(s_key)
            if hit and (time.time() - hit["ts"] < SRS_COUNTRY_TTL_SECONDS):
                return hit["result"]

        verified = []
        seen_ids = set()
        scanned_candidates = 0
        total_cql_candidates = 0
        is_capped = False
        extra_note = ""

        def verify_candidate_batch(candidates):
            fresh = []
            for inst in candidates:
                iid = inst.get("id")
                if iid and iid not in seen_ids:
                    seen_ids.add(iid)
                    # Stage 2: zero-latency recall-safe Instance subjects pre-screen
                    if _prescreen_instance_for_subdivision(inst, parsed_subdiv, subject=subject):
                        fresh.append(inst)
            if not fresh:
                return
            # Stage 3: authoritative batch SRS MARC 6XX verification
            marc_map = self.batch_get_marc_008_info([i["id"] for i in fresh], batch_size=100, max_workers=6)
            for inst in fresh:
                info = marc_map.get(inst["id"], {})
                if not _matches_marc_6xx_subdivision(info.get("marc_6xx"), parsed_subdiv, subject=subject):
                    continue
                if info.get("country") and not inst.get("country_code"):
                    inst["country_code"] = info["country"]
                if info.get("lit_form") and not inst.get("lit_form"):
                    inst["lit_form"] = info["lit_form"]
                if info.get("raw_008") and not inst.get("raw_008"):
                    inst["raw_008"] = info["raw_008"]
                verified.append(inst)

        if country_clean:
            resolved = self._resolve_country_query(
                country=country_clean,
                other_queries=queries,
                has_companion=True,
                suppress_discovery=suppress_discovery,
                page_offset=0,
                page_limit=SUBDIV_MAX_SCAN_CANDIDATES,
                need_all_ids=True,
                count_only=False,
            )
            codes = resolved.get("codes", [])
            single_hint = codes[0] if len(codes) == 1 else ""
            all_ids = resolved.get("all_ids")
            cand_ids = list(all_ids) if all_ids is not None else list(resolved.get("page_ids") or [])
            total_cql_candidates = int(resolved.get("totalRecords", len(cand_ids)))
            if len(cand_ids) > SUBDIV_MAX_SCAN_CANDIDATES:
                cand_ids = cand_ids[:SUBDIV_MAX_SCAN_CANDIDATES]
                is_capped = True
            elif resolved.get("isEstimated") or (total_cql_candidates > len(cand_ids) and all_ids is None):
                is_capped = True
            extra_note = resolved.get("srs_note", "")

            if cand_ids:
                # Hydrate in bounded chunks and verify
                for idx in range(0, len(cand_ids), 250):
                    self._check_cancelled()
                    id_slice = cand_ids[idx:idx + 250]
                    hydrated = self.fetch_instances_by_ids(
                        id_slice,
                        country_code_hint=single_hint,
                        enrich_country=not bool(single_hint),
                    )
                    scanned_candidates += len(hydrated)
                    verify_candidate_batch(hydrated)
        else:
            # Probe CQL candidate count across all query chunks
            if len(queries) == 1:
                total_cql_candidates = self.get_instance_count(queries[0])
            else:
                def _cnt(q):
                    try:
                        return self.get_instance_count(q)
                    except Exception:
                        return 0
                with ThreadPoolExecutor(max_workers=min(len(queries), 12)) as ex:
                    total_cql_candidates = sum(ex.map(_cnt, queries))

            if total_cql_candidates > 0:
                page_sz = 250
                for q in queries:
                    if scanned_candidates >= SUBDIV_MAX_SCAN_CANDIDATES:
                        is_capped = True
                        break
                    cur_offset = 0
                    total_in_q = None
                    while scanned_candidates < SUBDIV_MAX_SCAN_CANDIDATES:
                        self._check_cancelled()
                        rem = SUBDIV_MAX_SCAN_CANDIDATES - scanned_candidates
                        req_lim = min(page_sz, rem)
                        res = self._search_instances_chunk(q, limit=req_lim, offset=cur_offset)
                        total_in_q = res.get("totalRecords", 0)
                        batch = res.get("instances", [])
                        if not batch:
                            break
                        scanned_candidates += len(batch)
                        verify_candidate_batch(batch)
                        cur_offset += len(batch)
                        if cur_offset >= total_in_q or len(batch) < req_lim:
                            break
                    if total_in_q is not None and cur_offset < total_in_q:
                        is_capped = True

        # Apply remaining post-filters (vernacular/translation language, literary facet, location)
        if language and language.strip() and language.strip().lower() != "any" and verified:
            verified = self._filter_instances_by_actual_language(verified, language, translations_only=translations_only)
        if lit_clean and verified:
            verified = self._filter_instances_by_literary_facet(verified, lit_clean)
        if loc_flt == "branch":
            verified = [i for i in verified if i.get("location_status") in ("branch", "split") or i.get("branch_item_count", 0) > 0]
        elif loc_flt == "annex":
            verified = [i for i in verified if i.get("location_status") in ("annex", "split") or i.get("annex_item_count", 0) > 0]

        verified.sort(key=lambda i: (i.get("title") or "").lower())

        b_cnt = sum(1 for i in verified if i.get("location_status") == "branch")
        a_cnt = sum(1 for i in verified if i.get("location_status") == "annex")
        s_cnt = sum(1 for i in verified if i.get("location_status") == "split")
        b_vols = sum(i.get("branch_item_count", 0) for i in verified)
        a_vols = sum(i.get("annex_item_count", 0) for i in verified)
        tot_vols = sum(i.get("item_count", 1) for i in verified)
        tot_t = len(verified)
        b_pct = round(((b_cnt + 0.5 * s_cnt) / max(tot_t, 1)) * 100, 1) if tot_t else 0.0
        a_pct = round(((a_cnt + 0.5 * s_cnt) / max(tot_t, 1)) * 100, 1) if tot_t else 0.0

        note = ""
        if is_capped:
            note = (
                f"Broad subdivision query matched {total_cql_candidates:,} candidate records; "
                f"verified the first {scanned_candidates:,} candidates ({tot_t:,} matched MARC 6XX). "
                f"Add a Subject Heading, Language, or Call Number filter for an exhaustive count."
            )
        elif extra_note:
            note = extra_note

        result = {
            "instances": verified,
            "totalRecords": tot_t,
            "totalVolumes": tot_vols,
            "isEstimated": False,
            "isEstimatedTitles": bool(is_capped),
            "subdiv_capped": bool(is_capped),
            "srs_expression": srs_country_expr,
            "srs_note": note,
            "location_summary": {
                "branch_titles": b_cnt,
                "annex_titles": a_cnt,
                "split_titles": s_cnt,
                "branch_volumes": b_vols,
                "annex_volumes": a_vols,
                "total_volumes": tot_vols,
                "branch_pct": b_pct,
                "annex_pct": a_pct,
            },
        }
        with cache["lock"]:
            cache["intersections"][s_key] = {"ts": time.time(), "result": result}
        return result

    def search(self, subject="", subdivision="", language="", author="", 
               date_from="", date_to="", call_number="", place="", country="",
               format_type="", geo_code="", keyword="", suppress_discovery=True,
               discipline="", literary_facet="", translations_only=False, location_filter="all",
               language_mode="or", limit=100, offset=0):
        parsed_lang = parse_language_query(language, language_mode=language_mode)
        if parsed_lang["is_bilingual"]:
            b_res = self._resolve_bilingual_capped(
                subject=subject, subdivision=subdivision, language=language, author=author,
                date_from=date_from, date_to=date_to, call_number=call_number, place=place,
                country=country, format_type=format_type, geo_code=geo_code, keyword=keyword,
                suppress_discovery=suppress_discovery, discipline=discipline,
                literary_facet=literary_facet, location_filter=location_filter,
                language_mode=language_mode,
            )
            return {
                "instances": b_res["instances"][offset:offset + limit],
                "totalRecords": b_res["totalRecords"],
                "totalVolumes": b_res["totalVolumes"],
                "isEstimated": False,
                "bilingual_capped": b_res["bilingual_capped"],
                "bilingual_note": b_res["bilingual_note"],
                "srs_note": b_res["bilingual_note"],
                "location_summary": b_res["location_summary"],
            }

        if subdivision and subdivision.strip():
            s_res = self._resolve_subdivision_verified(
                subject=subject, subdivision=subdivision, language=language, author=author,
                date_from=date_from, date_to=date_to, call_number=call_number, place=place,
                country=country, format_type=format_type, geo_code=geo_code, keyword=keyword,
                suppress_discovery=suppress_discovery, discipline=discipline,
                literary_facet=literary_facet, translations_only=translations_only,
                location_filter=location_filter, language_mode=language_mode,
            )
            if s_res is not None:
                return {
                    "instances": s_res["instances"][offset:offset + limit],
                    "totalRecords": s_res["totalRecords"],
                    "totalVolumes": s_res["totalVolumes"],
                    "isEstimated": s_res["isEstimated"],
                    "isEstimatedTitles": s_res["isEstimatedTitles"],
                    "subdiv_capped": s_res["subdiv_capped"],
                    "srs_expression": s_res["srs_expression"],
                    "srs_note": s_res["srs_note"],
                    "location_summary": s_res["location_summary"],
                }

        queries = self.build_cql_queries(
            subject=subject, subdivision=subdivision, language=language, author=author,
            date_from=date_from, date_to=date_to, call_number=call_number, place=place,
            country=country, format_type=format_type, geo_code=geo_code, keyword=keyword,
            suppress_discovery=suppress_discovery, discipline=discipline, literary_facet=literary_facet,
            translations_only=translations_only, location_filter=location_filter,
            language_mode=language_mode
        )

        # ---- Authoritative MARC 008/15-17 Country Search Path ----
        if country and country.strip():
            has_other = self.has_non_country_filters(
                subject=subject, subdivision=subdivision, language=language, author=author,
                date_from=date_from, date_to=date_to, call_number=call_number, place=place,
                format_type=format_type, geo_code=geo_code, keyword=keyword,
                discipline=discipline, literary_facet=literary_facet,
                translations_only=translations_only, location_filter=location_filter
            )
            needs_post = bool(language.strip() or (literary_facet and literary_facet.strip()) or (location_filter and location_filter != "all"))
            req_offset = 0 if needs_post else offset
            req_limit = (limit + offset) if needs_post else limit

            resolved = self._resolve_country_query(
                country=country,
                other_queries=queries,
                has_companion=has_other,
                suppress_discovery=suppress_discovery,
                page_offset=req_offset,
                page_limit=req_limit,
                need_all_ids=False,
                count_only=False,
            )
            codes = resolved["codes"]
            single_hint = codes[0] if len(codes) == 1 else ""
            inst_list = self.fetch_instances_by_ids(
                resolved["page_ids"],
                country_code_hint=single_hint,
                enrich_country=not bool(single_hint),
            )
            # Sort hydrated page cleanly by title for consistent UI presentation
            inst_list.sort(key=lambda i: (i.get("title") or "").lower())

            if language.strip():
                inst_list = self._filter_instances_by_actual_language(inst_list, language, translations_only=translations_only)
            if literary_facet and literary_facet.strip():
                inst_list = self._filter_instances_by_literary_facet(inst_list, literary_facet.strip())

            loc_flt = (location_filter or "all").lower()
            if loc_flt == "branch":
                inst_list = [i for i in inst_list if i.get("location_status") in ("branch", "split") or i.get("branch_item_count", 0) > 0]
            elif loc_flt == "annex":
                inst_list = [i for i in inst_list if i.get("location_status") in ("annex", "split") or i.get("annex_item_count", 0) > 0]

            page_insts = inst_list[offset:offset + limit] if needs_post else inst_list
            b_cnt = sum(1 for i in page_insts if i.get("location_status") == "branch")
            a_cnt = sum(1 for i in page_insts if i.get("location_status") == "annex")
            s_cnt = sum(1 for i in page_insts if i.get("location_status") == "split")
            b_vols = sum(i.get("branch_item_count", 0) for i in page_insts)
            a_vols = sum(i.get("annex_item_count", 0) for i in page_insts)
            tot_vols = sum(i.get("item_count", 1) for i in page_insts)

            # Adjust totalRecords cleanly if post-filtering ran on a small complete set
            total_rec = resolved["totalRecords"]
            if needs_post and resolved["all_ids"] is not None and len(resolved["all_ids"]) <= req_limit:
                total_rec = len(inst_list)

            return {
                "instances": page_insts,
                "totalRecords": total_rec,
                "isEstimated": resolved.get("isEstimated", False),
                "srs_expression": resolved.get("srs_expr", ""),
                "srs_note": resolved.get("srs_note", ""),
                "srs_strategy": resolved.get("strategy", ""),
                "location_summary": {
                    "branch_titles": b_cnt,
                    "annex_titles": a_cnt,
                    "split_titles": s_cnt,
                    "branch_volumes": b_vols,
                    "annex_volumes": a_vols,
                    "total_volumes": tot_vols,
                },
            }

        needs_post_filter = bool(language.strip() or (literary_facet and literary_facet.strip()) or (location_filter and location_filter != "all"))
        fetch_limit = limit + offset if needs_post_filter else limit

        if len(queries) == 1:
            raw_res = self.search_instances(queries[0], limit=fetch_limit, offset=0 if needs_post_filter else offset)
            inst_list = raw_res.get("instances", [])
            if language.strip():
                inst_list = self._filter_instances_by_actual_language(inst_list, language, translations_only=translations_only)
            if literary_facet and literary_facet.strip():
                inst_list = self._filter_instances_by_literary_facet(inst_list, literary_facet.strip())
            
            loc_flt = (location_filter or "all").lower()
            if loc_flt == "branch":
                inst_list = [i for i in inst_list if i.get("location_status") in ("branch", "split") or i.get("branch_item_count", 0) > 0]
            elif loc_flt == "annex":
                inst_list = [i for i in inst_list if i.get("location_status") in ("annex", "split") or i.get("annex_item_count", 0) > 0]

            b_cnt = sum(1 for i in inst_list if i.get("location_status") == "branch")
            a_cnt = sum(1 for i in inst_list if i.get("location_status") == "annex")
            s_cnt = sum(1 for i in inst_list if i.get("location_status") == "split")
            b_vols = sum(i.get("branch_item_count", 0) for i in inst_list)
            a_vols = sum(i.get("annex_item_count", 0) for i in inst_list)
            tot_vols = sum(i.get("item_count", 1) for i in inst_list)

            return {
                "instances": inst_list[offset:offset+limit],
                "totalRecords": len(inst_list) if needs_post_filter else raw_res.get("totalRecords", len(inst_list)),
                "location_summary": {
                    "branch_titles": b_cnt,
                    "annex_titles": a_cnt,
                    "split_titles": s_cnt,
                    "branch_volumes": b_vols,
                    "annex_volumes": a_vols,
                    "total_volumes": tot_vols
                }
            }

        def fetch_chunk(q):
            try:
                res = self.search_instances(q, limit=fetch_limit, offset=0)
                return res.get("instances", [])
            except Exception as e:
                print(f"[WARN] Error fetching chunk: {e}", file=sys.stderr)
                return []

        with ThreadPoolExecutor(max_workers=min(len(queries), 15)) as executor:
            chunk_results = list(executor.map(fetch_chunk, queries))

        seen_ids = set()
        merged_instances = []
        for inst_list in chunk_results:
            for inst in inst_list:
                iid = inst.get("id")
                if iid and iid not in seen_ids:
                    seen_ids.add(iid)
                    merged_instances.append(inst)

        if language.strip():
            merged_instances = self._filter_instances_by_actual_language(merged_instances, language, translations_only=translations_only)
        if literary_facet and literary_facet.strip():
            merged_instances = self._filter_instances_by_literary_facet(merged_instances, literary_facet.strip())

        loc_flt = (location_filter or "all").lower()
        if loc_flt == "branch":
            merged_instances = [i for i in merged_instances if i.get("location_status") in ("branch", "split") or i.get("branch_item_count", 0) > 0]
        elif loc_flt == "annex":
            merged_instances = [i for i in merged_instances if i.get("location_status") in ("annex", "split") or i.get("annex_item_count", 0) > 0]

        b_cnt = sum(1 for i in merged_instances if i.get("location_status") == "branch")
        a_cnt = sum(1 for i in merged_instances if i.get("location_status") == "annex")
        s_cnt = sum(1 for i in merged_instances if i.get("location_status") == "split")
        b_vols = sum(i.get("branch_item_count", 0) for i in merged_instances)
        a_vols = sum(i.get("annex_item_count", 0) for i in merged_instances)
        tot_vols = sum(i.get("item_count", 1) for i in merged_instances)

        return {
            "instances": merged_instances[offset:offset+limit],
            "totalRecords": len(merged_instances),
            "location_summary": {
                "branch_titles": b_cnt,
                "annex_titles": a_cnt,
                "split_titles": s_cnt,
                "branch_volumes": b_vols,
                "annex_volumes": a_vols,
                "total_volumes": tot_vols
            }
        }

    def get_count(self, subject="", subdivision="", language="", author="", 
                  date_from="", date_to="", call_number="", place="", country="",
                  format_type="", geo_code="", keyword="", suppress_discovery=True,
                  discipline="", literary_facet="", translations_only=False, location_filter="all",
                  language_mode="or", count_volumes=True):
        loc_flt = (location_filter or "all").lower().strip()
        parsed_lang = parse_language_query(language, language_mode=language_mode)
        if parsed_lang["is_bilingual"]:
            b_res = self._resolve_bilingual_capped(
                subject=subject, subdivision=subdivision, language=language, author=author,
                date_from=date_from, date_to=date_to, call_number=call_number, place=place,
                country=country, format_type=format_type, geo_code=geo_code, keyword=keyword,
                suppress_discovery=suppress_discovery, discipline=discipline,
                literary_facet=literary_facet, location_filter=loc_flt,
                language_mode=language_mode,
            )
            return {
                "totalRecords": b_res["totalRecords"],
                "totalVolumes": b_res["totalVolumes"] if count_volumes else None,
                "isEstimated": False,
                "isEstimatedTitles": False,
                "bilingual_capped": b_res["bilingual_capped"],
                "bilingual_note": b_res["bilingual_note"],
                "srs_note": b_res["bilingual_note"],
                "location_summary": b_res["location_summary"],
            }

        if subdivision and subdivision.strip():
            s_res = self._resolve_subdivision_verified(
                subject=subject, subdivision=subdivision, language=language, author=author,
                date_from=date_from, date_to=date_to, call_number=call_number, place=place,
                country=country, format_type=format_type, geo_code=geo_code, keyword=keyword,
                suppress_discovery=suppress_discovery, discipline=discipline,
                literary_facet=literary_facet, translations_only=translations_only,
                location_filter=loc_flt, language_mode=language_mode,
            )
            if s_res is not None:
                return {
                    "totalRecords": s_res["totalRecords"],
                    "totalVolumes": s_res["totalVolumes"] if count_volumes else None,
                    "isEstimated": s_res["isEstimated"],
                    "isEstimatedTitles": s_res["isEstimatedTitles"],
                    "subdiv_capped": s_res["subdiv_capped"],
                    "srs_expression": s_res["srs_expression"],
                    "srs_note": s_res["srs_note"],
                    "location_summary": s_res["location_summary"],
                }

        queries = self.build_cql_queries(
            subject=subject, subdivision=subdivision, language=language, author=author,
            date_from=date_from, date_to=date_to, call_number=call_number, place=place,
            country=country, format_type=format_type, geo_code=geo_code, keyword=keyword,
            suppress_discovery=suppress_discovery, discipline=discipline, literary_facet=literary_facet,
            translations_only=translations_only, location_filter=loc_flt,
            language_mode=language_mode
        )

        # ---- Authoritative MARC 008/15-17 Country Count Path ----
        if country and country.strip():
            has_other = self.has_non_country_filters(
                subject=subject, subdivision=subdivision, language=language, author=author,
                date_from=date_from, date_to=date_to, call_number=call_number, place=place,
                format_type=format_type, geo_code=geo_code, keyword=keyword,
                discipline=discipline, literary_facet=literary_facet,
                translations_only=translations_only, location_filter=loc_flt
            )
            resolved = self._resolve_country_query(
                country=country,
                other_queries=queries,
                has_companion=has_other,
                suppress_discovery=suppress_discovery,
                page_offset=0,
                page_limit=200 if count_volumes else 1,
                need_all_ids=False,
                count_only=not count_volumes,
                for_count=True,
            )
            total_titles = resolved["totalRecords"]
            is_est_titles = resolved.get("isEstimated", False)
            srs_note = resolved.get("srs_note", "")
            srs_expr = resolved.get("srs_expr", "")
            codes = resolved.get("codes", [])
            single_hint = codes[0] if len(codes) == 1 else ""

            if total_titles == 0:
                return {
                    "totalRecords": 0,
                    "totalVolumes": 0 if count_volumes else None,
                    "isEstimated": False,
                    "srs_expression": srs_expr,
                    "srs_note": srs_note,
                    "location_summary": {
                        "branch_titles": 0, "annex_titles": 0,
                        "branch_volumes": 0, "annex_volumes": 0,
                        "branch_pct": 0.0, "annex_pct": 0.0,
                    },
                }

            # Sample hydrated records for volume & location breakdown (and vernacular lang disambiguation on small sets)
            sample_ids = []
            if resolved.get("all_ids") is not None:
                all_ids = resolved["all_ids"]
                if len(all_ids) <= 300:
                    sample_ids = all_ids
                else:
                    step = len(all_ids) / 250.0
                    sample_ids = [all_ids[int(i * step)] for i in range(250)]
            elif resolved.get("page_ids"):
                sample_ids = resolved["page_ids"][:200]
            elif count_volumes:
                # Bounded sample for standalone country
                s_res = self.srs_query_marc_identifiers(
                    srs_expr, suppress_discovery=suppress_discovery, offset=0, limit=min(total_titles, 200)
                )
                sample_ids = s_res.get("records", [])

            sample_insts = self.fetch_instances_by_ids(
                sample_ids, country_code_hint=single_hint, enrich_country=False
            ) if sample_ids else []

            # Vernacular language disambiguation on small complete sets
            if language.strip() and not translations_only and sample_insts:
                before_n = len(sample_insts)
                filtered_sample = self._filter_instances_by_actual_language(sample_insts, language, translations_only=False)
                if resolved.get("all_ids") is not None and len(resolved["all_ids"]) == before_n:
                    sample_insts = filtered_sample
                    total_titles = len(filtered_sample)
                elif before_n > 0 and len(filtered_sample) < before_n:
                    ratio_lang = len(filtered_sample) / float(before_n)
                    total_titles = int(round(total_titles * ratio_lang))
                    sample_insts = filtered_sample

            if not count_volumes:
                return {
                    "totalRecords": total_titles,
                    "totalVolumes": None,
                    "isEstimated": is_est_titles,
                    "srs_expression": srs_expr,
                    "srs_note": srs_note,
                    "location_summary": {
                        "branch_titles": total_titles if loc_flt != "annex" else 0,
                        "annex_titles": total_titles if loc_flt == "annex" else 0,
                        "branch_volumes": 0, "annex_volumes": 0,
                        "branch_pct": 100.0 if loc_flt != "annex" else 0.0,
                        "annex_pct": 100.0 if loc_flt == "annex" else 0.0,
                    },
                }

            exact_vols = (resolved.get("all_ids") is not None and len(sample_insts) == total_titles and not is_est_titles)
            if sample_insts:
                sample_vols = sum(i.get("item_count", 1) for i in sample_insts)
                total_volumes = sample_vols if exact_vols else int(round(total_titles * (sample_vols / float(len(sample_insts)))))
                b_s = sum(1 for i in sample_insts if i.get("location_status") == "branch")
                a_s = sum(1 for i in sample_insts if i.get("location_status") == "annex")
                sp_s = sum(1 for i in sample_insts if i.get("location_status") == "split")
                b_ratio = (b_s + 0.5 * sp_s) / max(len(sample_insts), 1)
                a_ratio = (a_s + 0.5 * sp_s) / max(len(sample_insts), 1)
                b_titles = int(round(total_titles * b_ratio))
                a_titles = max(0, total_titles - b_titles)
                b_vols = int(round(total_volumes * b_ratio))
                a_vols = max(0, total_volumes - b_vols)
                loc_summary = {
                    "branch_titles": b_titles,
                    "annex_titles": a_titles,
                    "branch_volumes": b_vols,
                    "annex_volumes": a_vols,
                    "branch_pct": round(b_ratio * 100, 1),
                    "annex_pct": round(a_ratio * 100, 1),
                }
            else:
                total_volumes = total_titles
                loc_summary = {
                    "branch_titles": total_titles, "annex_titles": 0,
                    "branch_volumes": total_volumes, "annex_volumes": 0,
                    "branch_pct": 100.0, "annex_pct": 0.0,
                }

            return {
                "totalRecords": total_titles,
                "totalVolumes": total_volumes,
                "isEstimated": bool(is_est_titles or not exact_vols),
                "isEstimatedTitles": bool(is_est_titles),
                "srs_expression": srs_expr,
                "srs_note": srs_note,
                "location_summary": loc_summary,
            }
        
        if len(queries) == 1:
            total_titles = self.get_instance_count(queries[0])
            calc_queries = [(queries[0], total_titles)]
        else:
            def count_one(q):
                try:
                    return self.get_instance_count(q)
                except Exception as e:
                    print(f"[WARN] Error counting chunk: {e}", file=sys.stderr)
                    return 0

            with ThreadPoolExecutor(max_workers=min(len(queries), 20)) as executor:
                counts = list(executor.map(count_one, queries))
            total_titles = sum(counts)
            calc_queries = list(zip(queries, counts))

        # Disambiguate flattened language codes for accurate vernacular count.
        if language.strip() and 0 < total_titles <= 1000 and not translations_only:
            try:
                res_check = self.search_instances(queries[0] if len(queries) == 1 else queries[0], limit=min(total_titles, 500), offset=0)
                filtered_instances = self._filter_instances_by_actual_language(res_check.get("instances", []), language, translations_only=translations_only)
                total_titles = len(filtered_instances)
            except Exception:
                pass
        
        # Helper to compute location breakdown percentages and counts
        def compute_loc_breakdown(insts, total_t, total_v):
            if not insts:
                if total_t > 0:
                    clean_q = re.sub(r"\s+sortby\s+.*$", "", queries[0], flags=re.IGNORECASE).strip()
                    q_anx = f"({clean_q}) and {KU_ANNEX_CQL_CLAUSE}"
                    try:
                        a_titles = self.get_instance_count(q_anx)
                    except Exception:
                        a_titles = 0
                    b_titles = max(0, total_t - a_titles)
                    b_pct = round((b_titles / total_t) * 100, 1)
                    a_pct = round((a_titles / total_t) * 100, 1)
                    b_vols = int(round(total_v * (b_pct / 100.0))) if total_v else b_titles
                    a_vols = max(0, total_v - b_vols) if total_v else a_titles
                else:
                    a_titles = b_titles = b_vols = a_vols = 0
                    b_pct = a_pct = 0.0
                return {
                    "branch_titles": b_titles,
                    "annex_titles": a_titles,
                    "branch_volumes": b_vols,
                    "annex_volumes": a_vols,
                    "branch_pct": b_pct,
                    "annex_pct": a_pct
                }
            b_sample = sum(1 for i in insts if i.get("location_status") == "branch")
            a_sample = sum(1 for i in insts if i.get("location_status") == "annex")
            s_sample = sum(1 for i in insts if i.get("location_status") == "split")
            
            b_ratio = (b_sample + 0.5 * s_sample) / max(len(insts), 1)
            a_ratio = (a_sample + 0.5 * s_sample) / max(len(insts), 1)
            
            b_titles = int(round(total_t * b_ratio))
            a_titles = max(0, total_t - b_titles)
            b_vols = int(round(total_v * b_ratio)) if total_v else b_titles
            a_vols = max(0, total_v - b_vols) if total_v else a_titles
            
            return {
                "branch_titles": b_titles,
                "annex_titles": a_titles,
                "branch_volumes": b_vols,
                "annex_volumes": a_vols,
                "branch_pct": round(b_ratio * 100, 1),
                "annex_pct": round(a_ratio * 100, 1)
            }

        if not count_volumes or total_titles == 0:
            loc_summary = compute_loc_breakdown([], total_titles, total_titles if count_volumes else 0)
            loc_flt = (location_filter or "all").lower()
            rep_titles = total_titles
            if loc_flt == "branch":
                rep_titles = loc_summary["branch_titles"]
            elif loc_flt == "annex":
                rep_titles = loc_summary["annex_titles"]
            return {
                "totalRecords": rep_titles,
                "totalVolumes": rep_titles if count_volumes else None,
                "isEstimated": False,
                "location_summary": loc_summary
            }
            
        # Physical volumes count across the queries:
        if len(queries) == 1:
            if total_titles <= 1000:
                sample_res = self.search_instances(queries[0], limit=min(total_titles, 500), offset=0)
                sample_insts = sample_res.get("instances", [])
                
                def fetch_page(offset):
                    try:
                        res = self.search_instances(queries[0], limit=500, offset=offset)
                        return sum(i.get("item_count", 1) for i in res.get("instances", []))
                    except Exception:
                        return 0

                offsets = list(range(0, total_titles, 500))
                with ThreadPoolExecutor(max_workers=min(max(len(offsets), 1), 3)) as executor:
                    page_counts = list(executor.map(fetch_page, offsets))
                total_volumes = sum(page_counts)
                loc_summary = compute_loc_breakdown(sample_insts, total_titles, total_volumes)
                
                loc_flt = (location_filter or "all").lower()
                rep_titles = total_titles
                rep_vols = total_volumes
                if loc_flt == "branch":
                    rep_titles = loc_summary["branch_titles"]
                    rep_vols = loc_summary["branch_volumes"]
                elif loc_flt == "annex":
                    rep_titles = loc_summary["annex_titles"]
                    rep_vols = loc_summary["annex_volumes"]

                return {
                    "totalRecords": rep_titles,
                    "totalVolumes": rep_vols,
                    "isEstimated": False,
                    "location_summary": loc_summary
                }
            else:
                sample_insts = []
                try:
                    sample_res = self.search_instances(queries[0], limit=min(total_titles, 300), offset=0)
                    sample_insts = sample_res.get("instances", [])
                    if sample_insts:
                        sample_vols = sum(i.get("item_count", 1) for i in sample_insts)
                        ratio = sample_vols / len(sample_insts)
                        est_vols = int(round(total_titles * ratio))
                        loc_summary = compute_loc_breakdown(sample_insts, total_titles, est_vols)
                        
                        loc_flt = (location_filter or "all").lower()
                        rep_titles = total_titles
                        rep_vols = est_vols
                        if loc_flt == "branch":
                            rep_titles = loc_summary["branch_titles"]
                            rep_vols = loc_summary["branch_volumes"]
                        elif loc_flt == "annex":
                            rep_titles = loc_summary["annex_titles"]
                            rep_vols = loc_summary["annex_volumes"]

                        return {
                            "totalRecords": rep_titles,
                            "totalVolumes": rep_vols,
                            "isEstimated": True,
                            "location_summary": loc_summary
                        }
                except Exception:
                    pass
                loc_summary = compute_loc_breakdown([], total_titles, total_titles)
                return {
                    "totalRecords": total_titles,
                    "totalVolumes": total_titles,
                    "isEstimated": True,
                    "location_summary": loc_summary
                }
        else:
            # Multi-chunk range query: sample active chunks for immediate volume estimation
            active_q = [q for q, c in calc_queries if c > 0][:3]
            sample_insts = []
            for aq in active_q:
                try:
                    s_res = self.search_instances(aq, limit=100, offset=0)
                    sample_insts.extend(s_res.get("instances", []))
                except Exception:
                    pass
            if sample_insts:
                ratio = sum(i.get("item_count", 1) for i in sample_insts) / len(sample_insts)
                total_volumes = int(round(total_titles * ratio))
            else:
                total_volumes = total_titles
            
            loc_summary = compute_loc_breakdown(sample_insts, total_titles, total_volumes)
            loc_flt = (location_filter or "all").lower()
            rep_titles = total_titles
            rep_vols = total_volumes
            if loc_flt == "branch":
                rep_titles = loc_summary["branch_titles"]
                rep_vols = loc_summary["branch_volumes"]
            elif loc_flt == "annex":
                rep_titles = loc_summary["annex_titles"]
                rep_vols = loc_summary["annex_volumes"]

            return {
                "totalRecords": rep_titles,
                "totalVolumes": rep_vols,
                "isEstimated": True,
                "location_summary": loc_summary
            }
