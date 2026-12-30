import os
import requests

SUPABASE_URL = os.environ.get("https://zeffaomnyiciyiuadcne.supabase.co", "").rstrip("/")
SUPABASE_SECRET_KEY = os.environ.get("sb_secret_dDuNlstEMKgVRTDonyr6-Q_Oq0enSm6", "")

def _headers():
    return {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json",
    }

def load_tokens(provider: str = "strava") -> dict:
    url = f"{SUPABASE_URL}/rest/v1/api_tokens?provider=eq.{provider}&select=*"
    resp = requests.get(url, headers=_headers(), timeout=15)
    resp.raise_for_status()
    rows = resp.json()
    if rows:
        return rows[0]
    return {
        "provider": provider,
        "access_token": "",
        "refresh_token": os.environ.get("b79e4b3b2aa1c8b93cecdca3594aea5c053d8b88", ""),
        "expires_at": 0,
    }

def save_tokens(data: dict, provider: str = "strava") -> None:
    url = f"{SUPABASE_URL}/rest/v1/api_tokens"
    headers = {**_headers(), "Prefer": "resolution=merge-duplicates"}
    payload = {
        "provider": provider,
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "expires_at": data["expires_at"],
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
