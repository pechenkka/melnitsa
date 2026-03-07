from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.errors import add_exception_handlers
from app.admin.context import AdminAuditMiddleware
from app.cache.redis import check_redis
from app.core.middleware import RequestIdMiddleware
from app.db.session import create_db_engine
from app.db.transaction import TransactionManager
from app.db.audit_logger import setup_audit_listeners
from app.logging.config import configure_logging
from app.security.real_ip import RealIPMiddleware
from app.settings import AppSettings, app_settings
from app.api.routers import health, news
from app.api.routers import chatbot as chatbot_router
from app.api.routers import leads as lead_router
from app.api.routers import subscriptions as subscriptions_router
from app.admin import routes as admin_routes
from app.admin import news_crud, leads_crud, export_audit, dashboard, users, roles
from app.admin import totp_routes, chatbot_crud, settings_crud
from app.admin import notification_recipients as notification_recipients_crud
from app.tickets import routes as tickets_routes
from app.workflows import routes as workflows_routes
from app.media import routes as media_routes
from app.notifications import routes as notifications_routes
from app.campaigns import routes as campaigns_routes

configure_logging()
logger = logging.getLogger(__name__)

def _mount_frontend_static(app_instance: FastAPI) -> None:
    configured_dir = app_instance.state.settings.frontend_static_dir
    if configured_dir:
        static_dir = Path(configured_dir).expanduser().resolve()
    else:
        static_dir = Path(__file__).resolve().parents[2]

    if not static_dir.exists() or not static_dir.is_dir():
        logger.warning("Frontend static directory not found: %s", static_dir)
        return

    app_instance.mount(
        "/", StaticFiles(directory=str(static_dir), html=True), name="site-static"
    )
    logger.info("Frontend static files mounted from %s", static_dir)

def _initialize_database(app_instance: FastAPI) -> None:
    settings: AppSettings = app_instance.state.settings
    if not settings.database_url:
        if settings.require_database:
            raise RuntimeError("DATABASE_URL is required but not set.")
        logger.info("DATABASE_URL is not set; skipping database startup check.")
        return

    engine = create_db_engine(settings)
    try:
        with engine.connect() as connection:
            connection.execute(select(1))
    except Exception as exc:
        engine.dispose()
        logger.exception("Database connection failed during startup.")
        raise RuntimeError("Database connection failed during startup.") from exc

    transaction_manager = TransactionManager(engine)
    app_instance.state.db_engine = engine
    app_instance.state.transaction_manager = transaction_manager
    logger.info("Database connection established and TransactionManager configured.")

def _initialize_redis(app_instance: FastAPI) -> None:
    settings: AppSettings = app_instance.state.settings
    redis_url = settings.redis_url
    if not redis_url:
        if settings.require_redis:
            raise RuntimeError("REDIS_URL is required but not set.")
        logger.info("REDIS_URL is not set; skipping Redis startup check.")
        return
    if not check_redis(redis_url):
        raise RuntimeError("Redis ping failed during startup.")
    logger.info("Redis ping succeeded.")

def _initialize_mail(app_instance: FastAPI) -> None:
    settings: AppSettings = app_instance.state.settings
    if not settings.mail_enabled:
        logger.info("MAIL_ENABLED is false; skipping email configuration.")
        return
    if not (settings.mail_to or "").strip() or not (settings.mail_from or "").strip():
        message = "MAIL_TO/MAIL_FROM must be set when MAIL_ENABLED is true."
        if settings.app_env == "prod":
            raise RuntimeError(message)
        logger.warning("%s Emails will be skipped in non-prod.", message)
        return
    logger.info("Email configuration enabled.")

def _shutdown_database(app_instance: FastAPI) -> None:
    transaction_manager: TransactionManager | None = getattr(
        app_instance.state, "transaction_manager", None
    )
    if transaction_manager:
        transaction_manager.shutdown()
    engine = getattr(app_instance.state, "db_engine", None)
    if engine:
        try:
            engine.dispose()
        except Exception as exc:
            logger.error("Error disposing engine during shutdown: %s", exc)

def _bootstrap_admin(app_instance: FastAPI) -> None:
    import os

    username = os.environ.get("ADMIN_BOOTSTRAP_USERNAME", "").strip() or "admin"
    password = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD", "").strip() or "admin"

    engine = getattr(app_instance.state, "db_engine", None)
    if not engine:
        return

    from app.db.models.admin_user import AdminUser
    from app.security.passwords import hash_password

    try:
        with Session(engine) as db:
            hashed_pwd, algo = hash_password(password)
            admin = AdminUser(
                username=username,
                hashed_password=hashed_pwd,
                is_active=True,
                is_superuser=True,
                password_algo=algo,
            )
            db.add(admin)
            db.commit()
            logger.info("Bootstrap superuser created: %s", username)
    except IntegrityError:

        logger.info("Bootstrap superuser already exists: %s", username)
    except Exception as exc:
        logger.error("Failed to bootstrap admin: %s", exc)

_CHATBOT_SEED: list[dict] = [
    {
        "keywords": ["о компании", "alpha terminal", "альфа терминал"],
        "answer_ru": (
            "Alpha Terminal — агрологистический комплекс в Кокшетау. "
            "На одной площадке объединены логистический терминал, сухой порт "
            "и мельничный комплекс, что позволяет обеспечить полный цикл: "
            "приёмка, хранение, переработка и отгрузка сельхозпродукции."
        ),
        "category": "Компания",
    },
    {
        "keywords": ["услуги", "направлен", "что вы делаете"],
        "answer_ru": (
            "Основные направления: логистический терминал (приёмка, хранение, "
            "перевалка зерна), сухой порт (операции с контейнерами и вагонами, "
            "формирование экспортных партий) и мельничный комплекс (переработка "
            "зерна в муку и продукты помола). Также есть решения для фермеров, "
            "трейдеров и логистических компаний."
        ),
        "category": "Услуги",
    },
    {
        "keywords": ["как связаться", "контакт", "телефон", "почта"],
        "answer_ru": (
            "Вы можете связаться с нами по телефону +7 (707) 804-56-06 "
            "или по электронной почте info@alphater.kz. Адрес комплекса: "
            "Республика Казахстан, г. Кокшетау, промышленная зона Северная, "
            "проезд 4, здание 7."
        ),
        "category": "Контакты",
    },
    {
        "keywords": ["график", "режим работы", "круглосуточно"],
        "answer_ru": (
            "Режим работы и окна приёмки/отгрузки согласуются с менеджером "
            "под конкретный проект или партию. "
            "Для оперативной связи: +7 (707) 804-56-06."
        ),
        "category": "Режим работы",
    },
    {
        "keywords": ["фермер", "производител", "урожай"],
        "answer_ru": (
            "Для фермеров и производителей мы предлагаем приёмку урожая, "
            "ответственное хранение, лабораторный контроль качества, "
            "формирование партий и удобные схемы отгрузки на внутренние "
            "и внешние рынки."
        ),
        "category": "Клиенты",
    },
    {
        "keywords": ["трейдер", "экспорт", "экспортёр", "экспортер"],
        "answer_ru": (
            "Для трейдеров и экспортёров мы организуем формирование "
            "экспортных партий, работу с контейнерами и вагонами, "
            "согласование графиков и маршрутов, а также комплексное "
            "сопровождение логистики."
        ),
        "category": "Клиенты",
    },
    {
        "keywords": ["логистическ", "логистика", "перевозк"],
        "answer_ru": (
            "Alpha Terminal может выступать опорной площадкой в логистической "
            "цепочке: перевалка грузов, хранение, формирование партий, "
            "работа с ж/д и автотранспортом и взаимодействие с партнёрами "
            "по маршруту."
        ),
        "category": "Логистика",
    },
    {
        "keywords": ["тариф", "стоимост", "цена"],
        "answer_ru": (
            "Тарифы зависят от вида услуг, объёмов и выбранной схемы работы. "
            "Для расчёта индивидуального коммерческого предложения лучше всего "
            "оставить запрос через форму на сайте или связаться по телефону "
            "+7 (707) 804-56-06."
        ),
        "category": "Тарифы",
    },
    {
        "keywords": ["адрес", "где находитесь", "как проехать"],
        "answer_ru": (
            "Адрес комплекса: Республика Казахстан, г. Кокшетау, "
            "промышленная зона Северная, проезд 4, здание 7. "
            "Объект расположен в промышленной зоне города, рядом с ключевой "
            "железнодорожной инфраструктурой."
        ),
        "category": "Контакты",
    },
]

_CHATBOT_SEED_SUGGESTIONS: list[str] = [
    "О компании",
    "Наши услуги",
    "Контакты",
    "Тарифы",
]

async def _seed_chatbot_qa_if_empty(app_instance: FastAPI) -> None:
    from app.db.models.chatbot import ChatbotQA, ChatbotSuggestion
    from app.services.translator import translate_qa, translate_suggestion

    engine = getattr(app_instance.state, "db_engine", None)
    if not engine:
        return

    try:
        with Session(engine) as db:
            count = db.scalar(select(func.count()).select_from(ChatbotQA))
            if count and count > 0:
                logger.info("Chatbot Q&A already seeded (%d entries). Skipping.", count)
                return

        logger.info(
            "Chatbot Q&A table is empty — seeding %d default entries...",
            len(_CHATBOT_SEED),
        )


        qa_ids: list[int] = []
        with Session(engine) as db:
            for i, qa_data in enumerate(_CHATBOT_SEED):
                qa = ChatbotQA(
                    keywords=qa_data["keywords"],
                    answer_ru=qa_data["answer_ru"],
                    translations={},
                    category=qa_data.get("category"),
                    sort_order=i,
                    is_active=True,
                    is_demo=False,
                )
                db.add(qa)
            db.flush()
            qa_ids = [qa.id for qa in db.scalars(
                select(ChatbotQA).order_by(ChatbotQA.sort_order)
            ).all()]
            db.commit()

        logger.info(
            "Created %d Q&A entries. Translating to 18 languages in background…",
            len(qa_ids),
        )


        for qa_id in qa_ids:
            try:
                with Session(engine) as db:
                    qa = db.get(ChatbotQA, qa_id)
                    if not qa:
                        continue
                    keywords = list(qa.keywords or [])
                    answer_ru = qa.answer_ru

                translations = await translate_qa(keywords, answer_ru)

                with Session(engine) as db:
                    qa = db.get(ChatbotQA, qa_id)
                    if qa:
                        qa.translations = translations
                        db.commit()
            except Exception as exc:
                logger.warning("Failed to translate Q&A id=%s: %s", qa_id, exc)


        sug_texts = _CHATBOT_SEED_SUGGESTIONS
        with Session(engine) as db:
            existing_sug = db.scalar(select(func.count()).select_from(ChatbotSuggestion))
            if not existing_sug:
                for i, text_ru in enumerate(sug_texts):
                    linked_qa_id = qa_ids[i] if i < len(qa_ids) else None
                    sug = ChatbotSuggestion(
                        text_ru=text_ru,
                        translations={},
                        qa_id=linked_qa_id,
                        sort_order=i,
                        is_active=True,
                        is_demo=False,
                    )
                    db.add(sug)
                db.commit()


                sug_rows = db.scalars(select(ChatbotSuggestion)).all()
                for sug in sug_rows:
                    try:
                        trans = await translate_suggestion(sug.text_ru)
                        with Session(engine) as db2:
                            s = db2.get(ChatbotSuggestion, sug.id)
                            if s:
                                s.translations = trans
                                db2.commit()
                    except Exception as exc:
                        logger.warning("Failed to translate suggestion id=%s: %s", sug.id, exc)

        logger.info("Chatbot Q&A seeding complete.")
    except Exception as exc:
        logger.error("Failed to seed chatbot Q&A: %s", exc)

@asynccontextmanager
async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
    setup_audit_listeners()
    _initialize_database(app_instance)
    _bootstrap_admin(app_instance)
    _initialize_redis(app_instance)
    _initialize_mail(app_instance)
    asyncio.create_task(_seed_chatbot_qa_if_empty(app_instance))
    yield
    _shutdown_database(app_instance)

docs_enabled = app_settings.docs_enabled
app = FastAPI(
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
    lifespan=lifespan,
)
app.state.settings = app_settings

app.add_middleware(AdminAuditMiddleware)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(RealIPMiddleware, trusted_proxies=app_settings.trusted_proxies)
add_exception_handlers(app)
allowed_hosts = list(app_settings.allowed_hosts)
if "pytest" in sys.modules:
    for host in ("testserver", "localhost", "127.0.0.1"):
        if host not in allowed_hosts:
            allowed_hosts.append(host)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

cors_allow_origins = app_settings.cors_allow_origins
allow_credentials = bool(cors_allow_origins) and "*" not in cors_allow_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_allow_origins,
    allow_methods=app_settings.cors_allow_methods or ["*"],
    allow_headers=app_settings.cors_allow_headers or ["*"],
    allow_credentials=allow_credentials,
)


app.include_router(health.router)
app.include_router(news.router)
app.include_router(chatbot_router.router)
app.include_router(lead_router.router)
app.include_router(subscriptions_router.router)
app.include_router(admin_routes.router)
app.include_router(news_crud.router)
app.include_router(leads_crud.router)
app.include_router(export_audit.router)
app.include_router(dashboard.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(totp_routes.router)
app.include_router(chatbot_crud.router)
app.include_router(settings_crud.router)
app.include_router(notification_recipients_crud.router)

app.include_router(tickets_routes.router)
app.include_router(tickets_routes.sla_router)
app.include_router(tickets_routes.macro_router)
app.include_router(tickets_routes.queue_router)

app.include_router(workflows_routes.router)
app.include_router(workflows_routes.revisions_router)

app.include_router(media_routes.router)

app.include_router(notifications_routes.router)

app.include_router(campaigns_routes.router)


@app.middleware("http")
async def block_sensitive_paths(request: Request, call_next):
    path = request.url.path.lower()
    blocked_prefixes = ("/.git", "/.env", "/.svn", "/.hg")
    for prefix in blocked_prefixes:
        if path == prefix or path.startswith(prefix + "/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
    return await call_next(request)

_mount_frontend_static(app)
