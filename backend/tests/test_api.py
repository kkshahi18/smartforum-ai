from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
import httpx
import httpx2
import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import settings
from app.models import User, Post, Comment, AIUsage
from app.security import password_hash
from app import ai


def register(client, email="person@example.com", **extras):
    data = {
        "name": "Test Person",
        "email": email,
        "password": " secure-password-123 ",
        **extras,
    }
    response = client.post("/auth/register", json=data)
    assert response.status_code == 201, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def post(client, headers, **extras):
    response = client.post(
        "/posts",
        headers=headers,
        json={"title": "Discussion", "content": "Original", **extras},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/ready").status_code == 503


def test_authentication(client, test_engine):
    headers = register(client)
    assert client.get("/auth/me", headers=headers).json()["role"] == "member"
    with Session(test_engine) as db:
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
        assert password_hash.verify(" secure-password-123 ", user.password_hash)
    assert (
        client.post(
            "/auth/register",
            json={
                "name": "Test",
                "email": "PERSON@example.com",
                "password": "password123",
            },
        ).status_code
        == 409
    )
    for email, password, status in [
        ("person@example.com", " secure-password-123 ", 200),
        ("person@example.com", "secure-password-123", 401),
        ("missing@example.com", "wrong", 401),
    ]:
        assert (
            client.post(
                "/auth/login", json={"email": email, "password": password}
            ).status_code
            == status
        )


@pytest.mark.parametrize(
    "extras",
    [{"password": "short"}, {"email": "bad"}, {"name": "  "}, {"role": "admin"}],
)
def test_registration_validation(client, extras):
    assert (
        client.post(
            "/auth/register",
            json={
                "name": "Tester",
                "email": "test@example.com",
                "password": "password123",
                **extras,
            },
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "malformed",
        "expired",
        "no-exp",
        "bad-sub",
        "wrong-key",
        "deleted-user",
    ],
)
def test_invalid_tokens(client, kind):
    register(client)
    payload = {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    if kind == "expired":
        payload["exp"] = datetime.now(timezone.utc) - timedelta(seconds=5)
    if kind == "no-exp":
        payload.pop("exp")
    if kind == "bad-sub":
        payload["sub"] = "not-an-id"
    if kind == "deleted-user":
        payload["sub"] = "9999"
    token = jwt.encode(
        payload,
        "wrong-secret-that-is-at-least-32-chars"
        if kind == "wrong-key"
        else settings.jwt_secret_key,
        algorithm="HS256",
    )
    headers = (
        {}
        if kind == "missing"
        else {"Authorization": "Bearer " + ("broken" if kind == "malformed" else token)}
    )
    assert (
        client.post(
            "/posts", headers=headers, json={"title": "Test", "content": "Text"}
        ).status_code
        == 401
    )


def test_discussion_lifecycle_and_ownership(client, test_engine):
    owner, other = register(client), register(client, "other@example.com")
    discussion = post(client, owner)
    path = f"/posts/{discussion['id']}"
    assert (
        client.put(
            path, headers=other, json={"title": "Changed", "content": "No"}
        ).status_code
        == 403
    )
    assert client.delete(path, headers=other).status_code == 403
    assert (
        client.put(
            path, headers=owner, json={"title": "Changed", "content": "Yes"}
        ).status_code
        == 200
    )
    parent = client.post(
        path + "/comments", headers=other, json={"content": "Reply"}
    ).json()
    assert (
        client.post(
            path + "/comments",
            headers=owner,
            json={"content": "Nested", "parent_id": parent["id"]},
        ).status_code
        == 201
    )
    assert len(client.get(path + "/comments").json()) == 2
    assert client.delete(path, headers=owner).status_code == 204
    assert client.get(path + "/comments").status_code == 404
    with Session(test_engine) as db:
        assert db.scalar(select(Comment)) is None


@pytest.mark.parametrize("role", ["moderator", "admin"])
def test_moderation(client, test_engine, role):
    owner, moderator = register(client), register(client, "mod@example.com")
    with Session(test_engine) as db:
        db.scalar(select(User).where(User.email == "mod@example.com")).role = role
        db.commit()
    item = post(client, owner)
    assert (
        client.put(
            f"/posts/{item['id']}",
            headers=moderator,
            json={"title": "Moderated", "content": "Updated"},
        ).status_code
        == 200
    )
    assert client.delete(f"/posts/{item['id']}", headers=moderator).status_code == 204


def test_relationships_and_missing_entities(client, test_engine):
    headers = register(client)
    one, two = post(client, headers), post(client, headers)
    parent = client.post(
        f"/posts/{one['id']}/comments", headers=headers, json={"content": "Reply"}
    ).json()
    assert (
        client.post(
            f"/posts/{two['id']}/comments",
            headers=headers,
            json={"content": "Wrong post", "parent_id": parent["id"]},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/posts/999/comments", headers=headers, json={"content": "Missing"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/posts/{one['id']}/comments", json={"content": "No auth"}
        ).status_code
        == 401
    )
    assert (
        client.put(
            "/posts/999", headers=headers, json={"title": "Missing", "content": "No"}
        ).status_code
        == 404
    )
    assert client.delete("/posts/999", headers=headers).status_code == 404
    with Session(test_engine) as db:
        db.add(Post(user_id=9999, title="Invalid FK", content="Text"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_rich_text_and_plain_compatibility(client):
    headers = register(client)
    html = '<h2>Heading</h2><p><strong>Bold</strong><u>Underlined</u><a href="https://example.com">Link</a><a href="javascript:alert(1)">Bad</a><img src=x onerror=alert(1)></p><script>alert(1)</script>'
    item = post(client, headers, content=html, content_format="html")
    assert (
        "<strong>Bold</strong>" in item["content"]
        and "<u>Underlined</u>" in item["content"]
    )
    for unsafe in ("javascript:", "<script", "onerror", "<img"):
        assert unsafe not in item["content"]
    plain = post(client, headers, content="<script>literal old text</script>")
    assert (
        plain["content_format"] == "plain"
        and plain["content"] == "<script>literal old text</script>"
    )
    assert (
        client.post(
            "/posts",
            headers=headers,
            json={"title": "Blank", "content": "<p></p>", "content_format": "html"},
        ).status_code
        == 422
    )


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-test-key")
    client = MagicMock()
    client.models.generate_content.return_value.text = "Improved text"
    factory = MagicMock()
    factory.return_value.__enter__.return_value = client
    monkeypatch.setattr(ai.genai, "Client", factory)
    return factory, client


@pytest.mark.parametrize("action", ["grammar", "rewrite", "summarize", "professional"])
def test_gemini_success(client, provider, action):
    headers = register(client)
    assert client.post(
        "/ai/format", headers=headers, json={"text": "Some text", "action": action}
    ).json() == {"result": "Improved text"}
    assert (
        provider[0].call_args.kwargs["http_options"].timeout == settings.ai_timeout_ms
    )


@pytest.mark.parametrize(
    "failure,status",
    [
        (httpx.ReadTimeout("secret"), 504),
        (httpx2.ReadTimeout("secret"), 504),
        (RuntimeError("secret"), 502),
        (None, 502),
    ],
)
def test_gemini_errors(client, provider, failure, status):
    headers = register(client)
    if failure:
        provider[1].models.generate_content.side_effect = failure
    else:
        provider[1].models.generate_content.return_value.text = ""
    response = client.post(
        "/ai/format", headers=headers, json={"text": "Text", "action": "grammar"}
    )
    assert response.status_code == status and "secret" not in response.text


def test_ai_validation_and_missing_configuration(client):
    headers = register(client)
    assert (
        client.post(
            "/ai/format", headers=headers, json={"text": "Text", "action": "bad"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/ai/format",
            headers=headers,
            json={"text": "x" * 5001, "action": "grammar"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/ai/format", headers=headers, json={"text": "Text", "action": "grammar"}
        ).status_code
        == 503
    )
    assert (
        client.post(
            "/ai/format", json={"text": "Text", "action": "grammar"}
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    "limit", ["ai_requests_per_minute", "ai_requests_per_day", "ai_characters_per_day"]
)
def test_persistent_user_quotas(client, provider, monkeypatch, test_engine, limit):
    first, second = register(client), register(client, "second@example.com")
    monkeypatch.setattr(settings, limit, 1 if limit != "ai_characters_per_day" else 4)
    payload = {"text": "Text", "action": "grammar"}
    assert client.post("/ai/format", headers=first, json=payload).status_code == 200
    assert client.post("/ai/format", headers=first, json=payload).status_code == 429
    assert client.post("/ai/format", headers=second, json=payload).status_code == 200
    with Session(test_engine) as db:
        assert db.get(AIUsage, 1).daily_requests == 1
        db.get(AIUsage, 1).day = "2000-01-01"
        db.get(AIUsage, 1).minute = "2000-01-01T00:00"
        db.commit()
    assert client.post("/ai/format", headers=first, json=payload).status_code == 200
