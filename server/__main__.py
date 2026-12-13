"""`python -m server` - run the optional Rakez Cloud sync server."""
from __future__ import annotations
import argparse
from pathlib import Path

from .app import run_server
from .config import Config


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rakez Cloud - optional self-hosted sync server for Rakez.")
    parser.add_argument("--host", default=None,
                        help="bind address (default: RAKEZ_CLOUD_HOST or 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None,
                        help="port (default: RAKEZ_CLOUD_PORT or 8080)")
    parser.add_argument("--data", default=None,
                        help="data directory (default: RAKEZ_CLOUD_DATA or ./cloud-data)")
    args = parser.parse_args()

    cfg = Config()
    if args.host:
        cfg.host = args.host
    if args.port:
        cfg.port = args.port
    if args.data:
        cfg.data_dir = Path(args.data)

    providers = cfg.provider_ids()
    print(f"Rakez Cloud listening on http://{cfg.host}:{cfg.port}")
    print(f"Public URL: {cfg.base_url()}")
    print(f"Data: {cfg.data_dir.resolve()}")
    print("Sign-in providers: " + (", ".join(providers) if providers else "none configured"))
    if not providers:
        print("\nSet GOOGLE_CLIENT_ID/SECRET or GITHUB_CLIENT_ID/SECRET to enable login.")
    if not cfg.public_url:
        print("\nNote: RAKEZ_CLOUD_PUBLIC_URL is unset, so OAuth redirects point at "
              "localhost. Set it to your https:// domain in production.")
    print()
    run_server(block=True, cfg=cfg)


if __name__ == "__main__":
    main()
