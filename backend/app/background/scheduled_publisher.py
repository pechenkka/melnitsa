import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import PublishWorkflow, News
from app.db.session import create_db_engine
from app.notifications.service import notify_workflow_status
from app.settings import app_settings

logger = logging.getLogger(__name__)

def publish_scheduled_articles():
    engine = create_db_engine(app_settings)

    try:
        with Session(engine) as session:
            now = datetime.utcnow()


            stmt = select(PublishWorkflow).where(
                PublishWorkflow.workflow_status == "scheduled",
                PublishWorkflow.scheduled_publish_at <= now,
            )

            workflows = list(session.scalars(stmt).all())

            logger.info(f"Found {len(workflows)} articles to publish")

            for workflow in workflows:
                try:

                    news = session.get(News, workflow.news_id)
                    if not news:
                        logger.error(f"News {workflow.news_id} not found")
                        continue


                    news.is_published = True
                    workflow.workflow_status = "published"
                    workflow.published_at = now
                    workflow.published_by = workflow.approved_by

                    session.commit()

                    logger.info(
                        f"Auto-published article: {news.title} (ID: {news.id})"
                    )


                    if workflow.created_by:
                        notify_workflow_status(
                            session=session,
                            news_id=news.id,
                            news_title=news.title,
                            new_status="published",
                            recipient_id=workflow.created_by,
                        )

                except Exception as e:
                    logger.exception(f"Error publishing article {workflow.news_id}: {e}")

    except Exception as e:
        logger.exception(f"Error in scheduled publisher: {e}")
    finally:
        engine.dispose()

def unpublish_expired_articles():
    engine = create_db_engine(app_settings)

    try:
        with Session(engine) as session:
            now = datetime.utcnow()


            stmt = select(News).where(
                News.is_published == True,
                News.unpublish_at.isnot(None),
                News.unpublish_at <= now,
            )

            articles = list(session.scalars(stmt).all())

            logger.info(f"Found {len(articles)} articles to unpublish")

            for news in articles:
                try:
                    news.is_published = False
                    session.commit()

                    logger.info(
                        f"Auto-unpublished article: {news.title} (ID: {news.id})"
                    )


                    workflow_stmt = select(PublishWorkflow).where(
                        PublishWorkflow.news_id == news.id
                    )
                    workflow = session.scalar(workflow_stmt)

                    if workflow and workflow.created_by:
                        notify_workflow_status(
                            session=session,
                            news_id=news.id,
                            news_title=news.title,
                            new_status="unpublished",
                            recipient_id=workflow.created_by,
                        )

                except Exception as e:
                    logger.exception(f"Error unpublishing article {news.id}: {e}")

    except Exception as e:
        logger.exception(f"Error in unpublish task: {e}")
    finally:
        engine.dispose()

if __name__ == "__main__":

    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) > 1 and sys.argv[1] == "unpublish":
        logger.info("Running unpublish task...")
        unpublish_expired_articles()
    else:
        logger.info("Running scheduled publisher...")
        publish_scheduled_articles()

    logger.info("Task completed.")
