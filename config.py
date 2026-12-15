import json
import os
import re

CONFIG_FILE = os.path.expanduser("~/.folio_harvester_config.json")

DEFAULT_CONFIG = {
    "api_base_url": "https://api-ku.folio.ebsco.com",
    "tenant_id": "fs00001272",
    "locate_base_url": "https://ku.locate.ebsco.com",
    "auth_token": "",
    "worldcat_api_key": "",
    "worldcat_api_secret": "",
    "institution_symbol": "KKU",
    "consortium_symbols": ["KKU", "IUL", "UIU", "EYM", "GZM", "MNU", "OSU", "UPM", "JNA", "CGU", "NUI", "EEM", "IPL", "NJR", "UMC", "LDL"]
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                cfg = DEFAULT_CONFIG.copy()
                cfg.update(data)
                # Auto-migrate legacy KU Locate domain to verified KU EBSCO Locate host
                loc_url = (cfg.get("locate_base_url") or "").strip().rstrip("/")
                if not loc_url or loc_url in ("https://locate.ku.edu", "http://locate.ku.edu"):
                    cfg["locate_base_url"] = DEFAULT_CONFIG["locate_base_url"]
                return cfg
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()

def save_config(config_dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config_dict, f, indent=2)
        return True
    except Exception as e:
        print(f"Error saving config: {e}")
        return False

def is_refresh_jwt(tok: str) -> bool:
    try:
        parts = tok.split(".")
        if len(parts) >= 2:
            import base64
            p = parts[1] + "=" * (-len(parts[1]) % 4)
            data = json.loads(base64.urlsafe_b64decode(p))
            return data.get("typ") == "Refresh"
    except Exception:
        pass
    return False

def parse_curl_snippet(curl_text):
    """
    Parses a curl command copied from Chrome DevTools (or direct token text)
    to automatically extract:
    - api_base_url
    - tenant_id (x-okapi-tenant)
    - auth_token (Bearer token, x-okapi-token, cookie, or raw JWT)
    """
    result = {}
    if not curl_text or not curl_text.strip():
        return result

    text = curl_text.strip()
    
    # Extract URL base
    url_match = re.search(r"curl\s+(?:--url\s+)?['\"]?(https?://[^/'\"\s?]+)", text)
    if url_match:
        result["api_base_url"] = url_match.group(1)
        
    # Extract x-okapi-tenant
    tenant_match = re.search(r"['\"]?x-okapi-tenant['\"]?:\s*['\"]?([a-zA-Z0-9_\-]+)", text, re.IGNORECASE)
    if tenant_match:
        result["tenant_id"] = tenant_match.group(1)
        
    # Extract token using multi-pattern matching, prioritizing ACCESS tokens over refresh tokens
    candidates = []

    # 1. Bearer token in header
    for m in re.finditer(r"Authorization[\'\"]?:\s*[\'\"]?Bearer\s+([a-zA-Z0-9_\-\.]+)", text, re.IGNORECASE):
        if len(m.group(1)) > 50:
            candidates.append(m.group(1))

    # 2. x-okapi-token in header
    for m in re.finditer(r"x-okapi-token[\'\"]?:\s*[\'\"]?([a-zA-Z0-9_\-\.]+)", text, re.IGNORECASE):
        if len(m.group(1)) > 50:
            candidates.append(m.group(1))

    # 3. Cookie folioAccessToken
    for m in re.finditer(r"folioAccessToken=([a-zA-Z0-9_\-\.]+)", text):
        if len(m.group(1)) > 50:
            candidates.append(m.group(1))

    # 4. Raw JWT directly pasted
    if text.startswith("eyJ") and len(text) > 50:
        candidates.append(text)

    # 5. Any JWT (eyJ...) anywhere in text
    for m in re.finditer(r"(eyJ[a-zA-Z0-9_\-]{10,}\.[a-zA-Z0-9_\-]{10,}\.[a-zA-Z0-9_\-]+)", text):
        candidates.append(m.group(1))

    # Pick first candidate that is NOT a refresh token
    access_token = next((c for c in candidates if not is_refresh_jwt(c)), None)
    if access_token:
        result["auth_token"] = access_token
    elif candidates:
        result["auth_token"] = candidates[0]
            
    return result
