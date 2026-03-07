from pydantic import ValidationError

from app.admin.news_crud import NewsCreate, NewsUpdate

def test_news_create_accepts_content_alias() -> None:
    payload = NewsCreate(
        title="Test",
        slug="test",
        content="Body from content",
    )
    assert payload.body == "Body from content"

def test_news_create_requires_non_empty_body() -> None:
    try:
        NewsCreate(title="Test", slug="test", body="")
        raise AssertionError("ValidationError expected")
    except ValidationError as exc:
        assert "body is required" in str(exc)

def test_news_update_accepts_content_alias() -> None:
    payload = NewsUpdate(content="Updated body")
    assert payload.body == "Updated body"
