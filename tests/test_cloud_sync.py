"""Cloud account + sync tests: local merge rules, server flow, two devices."""
from __future__ import annotations
import socket
import time
from pathlib import Path

import pytest

from core import cloud
from core.storage import SqliteStorage


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def server_cfg(tmp_path, monkeypatch):
    from server.config import Config
    from server import oauth

    port = _free_port()
    cfg = Config(data_dir=tmp_path / "cloud", host="127.0.0.1", port=port,
                 public_url=f"http://127.0.0.1:{port}")
    cfg.google_client_id = "google-id"
    cfg.google_client_secret = "google-secret"
    cfg.github_client_id = "github-id"
    cfg.github_client_secret = "github-secret"
    monkeypatch.setattr(oauth, "exchange", lambda cfg, provider, code: {
        "provider": provider, "subject": "user-1", "email": "me@example.com",
        "name": "Mostafa", "avatar": "",
    })
    return cfg


@pytest.fixture()
def cloud_server(server_cfg):
    from server.app import run_server

    server, thread = run_server(block=False, cfg=server_cfg)
    try:
        yield server_cfg
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _sign_in(cfg, provider: str = "google") -> dict:
    client = cloud.CloudClient(cfg.base_url())
    started = client.start_login(provider)
    assert started["ok"], started
    ticket = started["ticket"]

    # the browser leg: provider redirects back to the server's callback
    import urllib.request
    url = f"{cfg.base_url()}/auth/oauth/{provider}/callback?code=abc&state={ticket}"
    with urllib.request.urlopen(url, timeout=10) as resp:
        body = resp.read().decode("utf-8")
        assert resp.status == 200
    assert "Signed in" in body

    for _ in range(20):
        poll = client.poll_login(ticket)
        if poll.get("status") == "ready":
            return poll
        time.sleep(0.05)
    raise AssertionError("login never completed")


# --- storage merge rules ---------------------------------------------------

def test_delete_writes_a_tombstone(tmp_path):
    store = SqliteStorage(data_dir=tmp_path)
    try:
        todo = store.add_todo("Ship it")
        assert todo["updated_at"]
        assert store.delete_todo(todo["id"])
        state = store.sync_state()
        assert all(t["id"] != todo["id"] for t in state["todos"])
        assert {"kind": "todo", "id": todo["id"]}.items() <= next(
            t for t in state["tombstones"] if t["id"] == todo["id"]).items()
    finally:
        store.close()


def test_apply_remote_imports_and_skips_older(tmp_path):
    store = SqliteStorage(data_dir=tmp_path)
    try:
        remote = {"id": "abc12345", "title": "From the cloud", "category": "Admin",
                  "completed": False, "priority": "high", "estimate_pomodoros": 2,
                  "done_pomodoros": 0, "project_id": "", "created_at": "2026-01-01T00:00:00",
                  "completed_at": "", "google_id": "", "joplin_id": "",
                  "notion_id": "", "updated_at": "2030-01-01T00:00:00.000000"}
        changed = store.apply_remote({"todos": [remote], "projects": [], "tombstones": []})
        assert changed["todos"] == 1
        assert store.get_todo("abc12345")["title"] == "From the cloud"

        older = dict(remote, title="STALE", updated_at="2000-01-01T00:00:00.000000")
        store.apply_remote({"todos": [older], "projects": [], "tombstones": []})
        assert store.get_todo("abc12345")["title"] == "From the cloud"
    finally:
        store.close()


def test_apply_remote_removes_deleted_task(tmp_path):
    store = SqliteStorage(data_dir=tmp_path)
    try:
        todo = store.add_todo("Delete me")
        store.apply_remote({"todos": [], "projects": [], "tombstones": [{
            "kind": "todo", "id": todo["id"],
            "updated_at": "2999-01-01T00:00:00.000000"}]})
        assert store.get_todo(todo["id"]) is None
    finally:
        store.close()


def test_stale_remote_record_cannot_resurrect_a_local_delete(tmp_path):
    store = SqliteStorage(data_dir=tmp_path)
    try:
        todo = store.add_todo("Delete me here")
        assert store.delete_todo(todo["id"])
        record = dict(todo, updated_at="2000-01-01T00:00:00.000000")
        store.apply_remote({"todos": [record], "projects": [], "tombstones": []})
        assert store.get_todo(todo["id"]) is None
    finally:
        store.close()


def test_stale_remote_tombstone_keeps_a_newer_local_edit(tmp_path):
    store = SqliteStorage(data_dir=tmp_path)
    try:
        todo = store.add_todo("Still relevant")
        store.update_todo(todo["id"], {"title": "Edited after the delete"})
        store.apply_remote({"todos": [], "projects": [], "tombstones": [{
            "kind": "todo", "id": todo["id"],
            "updated_at": "2000-01-01T00:00:00.000000"}]})
        row = store.get_todo(todo["id"])
        assert row is not None and row["title"] == "Edited after the delete"
    finally:
        store.close()


# --- account persistence ---------------------------------------------------

def test_account_file_roundtrip(tmp_path):
    assert cloud.load_account(tmp_path) == {}
    assert cloud.save_account(tmp_path, "example.com/", "tok", {"email": "a@b.c"})
    account = cloud.load_account(tmp_path)
    assert account["url"] == "https://example.com"
    assert account["token"] == "tok"
    assert account["user"]["email"] == "a@b.c"
    cloud.clear_account(tmp_path)
    assert cloud.load_account(tmp_path) == {}


def test_normalize_url_defaults():
    assert cloud.normalize_url("cloud.example.com/") == "https://cloud.example.com"
    assert cloud.normalize_url("http://localhost:8080/") == "http://localhost:8080"
    assert cloud.normalize_url("") == ""


# --- server + client -------------------------------------------------------

def test_health_and_providers(cloud_server):
    client = cloud.CloudClient(cloud_server.base_url())
    health = client.health()
    assert health["ok"] and health["app"] == "Rakez Cloud"
    assert set(health["providers"]) == {"google", "github"}


def test_oauth_ticket_flow_issues_a_token(cloud_server):
    poll = _sign_in(cloud_server)
    assert poll["status"] == "ready"
    assert poll["token"]
    assert poll["user"]["email"] == "me@example.com"

    client = cloud.CloudClient(cloud_server.base_url(), poll["token"])
    me = client.me()
    assert me["ok"] and me["user"]["email"] == "me@example.com"
    assert client.logout()["ok"]
    assert cloud.CloudClient(cloud_server.base_url(), poll["token"]).me()["ok"] is False


def test_unknown_provider_is_rejected(cloud_server):
    client = cloud.CloudClient(cloud_server.base_url())
    res = client.start_login("myspace")
    assert res["ok"] is False


def test_two_devices_sync_both_ways(cloud_server):
    token = _sign_in(cloud_server)["token"]
    client = cloud.CloudClient(cloud_server.base_url(), token)

    phone = tmp_path = Path(cloud_server.data_dir).parent / "phone"
    laptop = Path(cloud_server.data_dir).parent / "laptop"
    a = SqliteStorage(data_dir=phone)
    b = SqliteStorage(data_dir=laptop)
    try:
        todo = a.add_todo("Buy milk", category="Admin")
        first = cloud.sync_with_storage(client, a)
        assert first["ok"], first

        second = cloud.sync_with_storage(client, b)
        assert second["ok"], second
        assert b.get_todo(todo["id"])["title"] == "Buy milk"

        b.set_completed(todo["id"], True)
        cloud.sync_with_storage(client, b)

        cloud.sync_with_storage(client, a)
        assert a.get_todo(todo["id"])["completed"] is True

        a.delete_todo(todo["id"])
        cloud.sync_with_storage(client, a)
        cloud.sync_with_storage(client, b)
        assert b.get_todo(todo["id"]) is None
    finally:
        a.close()
        b.close()


def test_resync_is_cheap_and_idempotent(cloud_server):
    """A repeat sync must not rewrite every row (keeps the UI responsive)."""
    token = _sign_in(cloud_server)["token"]
    client = cloud.CloudClient(cloud_server.base_url(), token)
    store = SqliteStorage(data_dir=Path(cloud_server.data_dir).parent / "idem")
    try:
        store.add_todo("Only once", category="Admin")
        first = cloud.sync_with_storage(client, store)
        assert first["ok"], first
        assert first["applied"]["todos"] == 0  # pushed only, nothing new
        second = cloud.sync_with_storage(client, store)
        assert second["ok"], second
        assert second["applied"]["todos"] == 0
        assert second["applied"]["projects"] == 0
        assert second["applied"]["deleted"] == 0
    finally:
        store.close()


def test_projects_and_sessions_sync(cloud_server):
    token = _sign_in(cloud_server)["token"]
    client = cloud.CloudClient(cloud_server.base_url(), token)
    a = SqliteStorage(data_dir=Path(cloud_server.data_dir).parent / "pa")
    b = SqliteStorage(data_dir=Path(cloud_server.data_dir).parent / "pb")
    try:
        project = a.create_project("Website")
        a.log_session({"task": "Design", "category": "Deep Work",
                       "duration_min": 25, "kind": "focus",
                       "timestamp": "2026-05-01T10:00:00"})
        cloud.sync_with_storage(client, a)

        cloud.sync_with_storage(client, b)
        assert b.get_project_by_name("Website") is not None
        assert len(b.get_sessions()) == 1
        # nothing was duplicated on the server round trip
        cloud.sync_with_storage(client, b)
        cloud.sync_with_storage(client, a)
        assert len(a.get_sessions()) == 1
    finally:
        a.close()
        b.close()
