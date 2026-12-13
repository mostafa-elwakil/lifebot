"""OAuth 2.0 sign-in with Google and GitHub (authorization-code flow).

The desktop app never holds a client secret: it opens the server's login URL in
the browser and the server exchanges the code itself.
"""
from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request

from .config import Config

TIMEOUT = 20
USER_AGENT = "RakezCloud/1.0"

PROVIDERS = {
    "google": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "userinfo": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
    "github": {
        "authorize": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",
        "userinfo": "https://api.github.com/user",
        "emails": "https://api.github.com/user/emails",
        "scope": "read:user user:email",
    },
}


class OAuthError(Exception):
    """A friendly, non-sensitive failure from the provider."""


def _client(cfg: Config, provider: str) -> tuple[str, str]:
    if provider == "google":
        return cfg.google_client_id, cfg.google_client_secret
    if provider == "github":
        return cfg.github_client_id, cfg.github_client_secret
    raise OAuthError(f"unknown provider '{provider}'")


def provider_available(cfg: Config, provider: str) -> bool:
    client_id, secret = _client(cfg, provider)
    return bool(client_id and secret)


def authorize_url(cfg: Config, provider: str, state: str) -> str:
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise OAuthError(f"unknown provider '{provider}'")
    client_id, _ = _client(cfg, provider)
    params = {
        "client_id": client_id,
        "redirect_uri": cfg.redirect_uri(provider),
        "response_type": "code",
        "scope": spec["scope"],
        "state": state,
    }
    if provider == "google":
        params["access_type"] = "online"
        params["prompt"] = "select_account"
    return f"{spec['authorize']}?{urllib.parse.urlencode(params)}"


def _post_form(url: str, data: dict, headers: dict | None = None) -> dict:
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", USER_AGENT)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:200]
        raise OAuthError(f"provider rejected the request ({e.code}): {detail}") from None
    except Exception as e:
        raise OAuthError(f"could not reach the provider: {e}") from None
    try:
        return json.loads(raw)
    except Exception:
        # GitHub falls back to form encoding when no Accept header is honoured
        return dict(urllib.parse.parse_qsl(raw))


def _get_json(url: str, token: str, headers: dict | None = None) -> dict | list:
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", USER_AGENT)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raise OAuthError(f"provider profile request failed ({e.code})") from None
    except Exception as e:
        raise OAuthError(f"could not read the provider profile: {e}") from None


def exchange(cfg: Config, provider: str, code: str) -> dict:
    """Trade the authorization code for a normalized identity profile."""
    if provider not in PROVIDERS:
        raise OAuthError(f"unknown provider '{provider}'")
    client_id, client_secret = _client(cfg, provider)
    if not (client_id and client_secret):
        raise OAuthError(f"{provider} sign-in is not configured on this server")
    payload = _post_form(PROVIDERS[provider]["token"], {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": cfg.redirect_uri(provider),
    })
    access_token = payload.get("access_token")
    if not access_token:
        raise OAuthError(payload.get("error_description") or "no access token returned")

    if provider == "google":
        info = _get_json(PROVIDERS[provider]["userinfo"], access_token)
        return {
            "provider": "google",
            "subject": str(info.get("sub") or ""),
            "email": str(info.get("email") or ""),
            "name": str(info.get("name") or info.get("email") or ""),
            "avatar": str(info.get("picture") or ""),
        }

    info = _get_json(PROVIDERS[provider]["userinfo"], access_token)
    email = str(info.get("email") or "")
    if not email:
        try:
            emails = _get_json(PROVIDERS[provider]["emails"], access_token)
            if isinstance(emails, list):
                primary = next((e for e in emails if e.get("primary")), None)
                chosen = primary or next((e for e in emails if e.get("verified")), None)
                if chosen:
                    email = str(chosen.get("email") or "")
        except OAuthError:
            pass  # public email is optional
    return {
        "provider": "github",
        "subject": str(info.get("id") or ""),
        "email": email,
        "name": str(info.get("name") or info.get("login") or ""),
        "avatar": str(info.get("avatar_url") or ""),
    }
