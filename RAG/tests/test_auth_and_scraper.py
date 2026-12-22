from __future__ import annotations

from core.auth import (
    authenticate_user,
    create_session,
    create_user,
    get_user_by_token,
    revoke_session,
)
from core.database import AuraDatabase
from services.web_scraper import html_to_markdown, validate_public_url
from workspaces.manager import WorkspaceManager


def test_auth_signup_login_session_lifecycle(tmp_path):
    db = AuraDatabase(tmp_path / "auth.db")

    user = create_user("Maya Lin", "maya@example.com", "strongPass123", db=db)
    assert user["email"] == "maya@example.com"
    assert user["name"] == "Maya Lin"

    # Duplicate email rejected
    try:
        create_user("Other", "MAYA@example.com", "anotherPass", db=db)
        assert False, "Duplicate email must raise ValueError"
    except ValueError:
        pass

    # Bad password rejected
    assert authenticate_user("maya@example.com", "wrong", db=db) is None

    # Valid login + session token
    authed = authenticate_user("maya@example.com", "strongPass123", db=db)
    assert authed is not None and authed["id"] == user["id"]

    token = create_session(user["id"], db=db)
    assert get_user_by_token(token, db=db)["email"] == "maya@example.com"

    # Revoke
    revoke_session(token, db=db)
    assert get_user_by_token(token, db=db) is None


def test_workspace_owner_isolation(tmp_path):
    db = AuraDatabase(tmp_path / "iso.db")
    mgr = WorkspaceManager(base_dir=tmp_path / "ws", db=db)

    ws_a = mgr.create_workspace("Alice Docs", owner_id="user:alice")
    ws_b = mgr.create_workspace("Bob Docs", owner_id="user:bob")
    ws_g = mgr.create_workspace("Guest Docs", owner_id="guest:abc123")

    assert [w.id for w in mgr.list_workspaces(owner_id="user:alice")] == [ws_a.id]
    assert [w.id for w in mgr.list_workspaces(owner_id="user:bob")] == [ws_b.id]
    assert [w.id for w in mgr.list_workspaces(owner_id="guest:abc123")] == [ws_g.id]


def test_web_scraper_ssrf_and_html_extraction():
    for bad_url in (
        "http://localhost:8000/secret",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://192.168.1.1/",
        "http://10.0.0.5/",
        "file:///etc/passwd",
    ):
        try:
            validate_public_url(bad_url)
            assert False, f"SSRF guard should block {bad_url}"
        except ValueError:
            pass

    sample_html = """
    <html>
      <head><title>Vector Search Guide</title></head>
      <body>
        <nav>Menu Home About</nav>
        <script>console.log('tracking')</script>
        <article>
          <h1>Hybrid Retrieval</h1>
          <p>Combining BM25 lexical search with dense vector embeddings improves recall significantly across real-world documents.</p>
          <h2>Ranking Formula</h2>
          <ul><li>Reciprocal Rank Fusion smooths rank positions.</li></ul>
        </article>
        <footer>Copyright 2026</footer>
      </body>
    </html>
    """
    title, md = html_to_markdown(sample_html, "https://example.com/guide")
    assert title == "Vector Search Guide"
    assert "Hybrid Retrieval" in md
    assert "Reciprocal Rank Fusion" in md
    assert "tracking" not in md
    assert "Menu Home" not in md
