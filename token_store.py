import os
import requests
import streamlit as st

def _get_secret(key: str) -> str:
    if key in st.secrets:
        return str(st.secrets[key]).strip()
    val = os.environ.get(key, "").strip()
    if not val:
        available = list(st.secrets.keys()) if hasattr(st, "secrets") else []
        raise RuntimeError(
            f"Missing secret '{key}'. Keys found in Streamlit Secrets: {available}"
        )
    return val

def _headers() -> dict:
    secret_key = _get_secret("SUPABASE_SECRET_KEY")
    return {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }

def load_tokens(provider: str = "strava") -> dict:
    supabase_url = _get_secret("SUPABASE_URL").rstrip("/")
    url = f"{supabase_url}/rest/v1/api_tokens?provider=eq.{provider}&select=*"
    resp = requests.get(url, headers=_headers(), timeout=15)
    resp.raise_for_status()
    rows = resp.json()
    if rows:
        return rows[0]
    return {
        "provider": provider,
        "access_token": "",
        "refresh_token": _get_secret("STRAVA_REFRESH_TOKEN"),
        "expires_at": 0,
    }

def save_tokens(data: dict, provider: str = "strava") -> None:
    supabase_url = _get_secret("SUPABASE_URL").rstrip("/")
    url = f"{supabase_url}/rest/v1/api_tokens"
    headers = {**_headers(), "Prefer": "resolution=merge-duplicates"}
    payload = {
        "provider": provider,
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "expires_at": data["expires_at"],
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
