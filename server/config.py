"""Server configuration (environment driven, no secrets in the repo)."""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


@dataclass
class Config:
    data_dir: Path = field(default_factory=lambda: Path(_env("RAKEZ_CLOUD_DATA", "cloud-data")))
    host: str = field(default_factory=lambda: _env("RAKEZ_CLOUD_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(_env("RAKEZ_CLOUD_PORT", "8080") or 8080))
    public_url: str = field(default_factory=lambda: _env("RAKEZ_CLOUD_PUBLIC_URL", ""))
    google_client_id: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_ID"))
    google_client_secret: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_SECRET"))
    github_client_id: str = field(default_factory=lambda: _env("GITHUB_CLIENT_ID"))
    github_client_secret: str = field(default_factory=lambda: _env("GITHUB_CLIENT_SECRET"))
    ticket_ttl: int = field(default_factory=lambda: int(_env("RAKEZ_CLOUD_TICKET_TTL", "900") or 900))
    session_days: int = field(default_factory=lambda: int(_env("RAKEZ_CLOUD_SESSION_DAYS", "180") or 180))
    #: Extra origins allowed to call the API from a browser (comma separated).
    cors_origins: str = field(default_factory=lambda: _env("RAKEZ_CLOUD_CORS_ORIGINS"))

    def base_url(self) -> str:
        """Public base URL used for OAuth redirects (never a trailing slash)."""
        if self.public_url:
            return self.public_url.rstrip("/")
        return f"http://localhost:{self.port}"

    def provider_ids(self) -> list[str]:
        out = []
        if self.google_client_id and self.google_client_secret:
            out.append("google")
        if self.github_client_id and self.github_client_secret:
            out.append("github")
        return out

    def redirect_uri(self, provider: str) -> str:
        return f"{self.base_url()}/auth/oauth/{provider}/callback"
