import json
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session


sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db.models.news import Category, News, NewsTag, Tag
from app.db.session import create_db_engine
from app.settings import app_settings

def slugify_text(text: str) -> str:
    return (
        text.lower()
        .replace(" ", "-")
        .replace("ё", "yo")
        .replace("э", "e")
        .replace("ю", "yu")
        .replace("я", "ya")
        .replace("й", "y")
        .replace("ч", "ch")
        .replace("ш", "sh")
        .replace("щ", "sch")
        .replace("ц", "c")
        .replace("х", "h")
        .replace("ж", "zh")
        .replace("с", "s")
        .replace("з", "z")
        .replace("т", "t")
        .replace("л", "l")
        .replace("р", "r")
        .replace("п", "p")
        .replace("н", "n")
        .replace("м", "m")
        .replace("к", "k")
        .replace("д", "d")
        .replace("в", "v")
        .replace("б", "b")
        .replace("г", "g")
        .replace("ф", "f")
        .replace("ы", "y")
        .replace("у", "u")
        .replace("о", "o")
        .replace("и", "i")
        .replace("е", "e")
        .replace("а", "a")
    )

def import_news(json_path: Path) -> None:
    if not json_path.exists():
        print(f"❌ File not found: {json_path}")
        sys.exit(1)


    with open(json_path) as f:
        data = json.load(f)

    if not isinstance(data, dict) or "items" not in data:
        print('❌ Invalid JSON structure. Expected {"items": [...]}')
        sys.exit(1)

    items = data["items"]
    if not isinstance(items, list):
        print("❌ 'items' must be a list")
        sys.exit(1)


    if not app_settings.database_url:
        print("❌ DATABASE_URL not set")
        sys.exit(1)

    engine = create_db_engine(app_settings)


    with Session(engine) as session:
        inserted_count = 0
        skipped_count = 0

        for item in items:

            news_id = item.get("id", "").strip()
            title = item.get("title", "").strip()
            category_name = item.get("category", "").strip()
            summary = item.get("summary", "").strip()
            content = item.get("content", "").strip()
            published_at_str = item.get("published_at", "").strip()
            image_path = item.get("image", "").strip()
            is_published = item.get("is_published", True)
            tags_from_json = item.get("tags", [])

            if not title or not content:
                print(f"⚠ Skipping item {news_id}: missing title or content")
                skipped_count += 1
                continue


            slug = news_id or slugify_text(title)


            existing = session.scalar(select(News).where(News.slug == slug))
            if existing:
                print(f"ℹ News '{slug}' already exists, skipping")
                skipped_count += 1
                continue


            category = None
            if category_name:
                category = session.scalar(
                    select(Category).where(Category.name == category_name)
                )
                if not category:
                    category_slug = slugify_text(category_name)
                    category = Category(
                        name=category_name,
                        slug=category_slug,
                    )
                    session.add(category)
                    session.flush()

            news = News(
                title=title,
                slug=slug,
                summary=summary or None,
                body=content,
                category_id=category.id if category else None,
                is_published=bool(is_published),
                is_demo=True,
                published_at=None,
            )


            if published_at_str:
                try:
                    from datetime import datetime

                    published_at = datetime.fromisoformat(published_at_str)
                    news.published_at = published_at
                except ValueError:
                    print(f"⚠ Invalid date format for '{slug}': {published_at_str}")

            session.add(news)
            session.flush()


            if tags_from_json and isinstance(tags_from_json, list):
                for tag_name in tags_from_json:
                    tag_name = tag_name.strip()
                    if tag_name:
                        tag = session.scalar(select(Tag).where(Tag.name == tag_name))
                        if not tag:
                            tag = Tag(name=tag_name, slug=slugify_text(tag_name))
                            session.add(tag)
                            session.flush()

                        news_tag = NewsTag(news_id=news.id, tag_id=tag.id)
                        session.add(news_tag)

            if image_path:
                news.image = image_path

            print(f"✓ Imported news: {slug} (published={news.is_published})")
            inserted_count += 1

        session.commit()
        print(f"\n✓ Import complete: {inserted_count} new, {skipped_count} skipped")

if __name__ == "__main__":
    json_path = Path(__file__).parent.parent.parent / "data" / "news.json"
    import_news(json_path)
