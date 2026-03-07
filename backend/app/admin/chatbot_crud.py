from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_role import AdminPermission
from app.db.models.admin_user import AdminUser
from app.db.models.chatbot import ChatbotQA, ChatbotSuggestion
from app.services.translator import (
    SUPPORTED_LANGUAGES,
    translate_qa,
    translate_suggestion,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_chatbot"], prefix="/admin/api/chatbot")

class QACreate(BaseModel):
    keywords: list[str] = Field(..., min_length=1)
    answer_ru: str = Field(..., min_length=1)
    category: str | None = Field(None, max_length=100)
    sort_order: int = Field(default=0)
    is_active: bool = Field(default=True)
    is_demo: bool = Field(default=False)

class QAUpdate(BaseModel):
    keywords: list[str] | None = None
    answer_ru: str | None = Field(None, min_length=1)
    category: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None
    is_demo: bool | None = None

class QATranslationPatch(BaseModel):
    keywords: list[str] | None = None
    answer: str | None = Field(None, min_length=1)

class SuggestionCreate(BaseModel):
    text_ru: str = Field(..., min_length=1, max_length=500)
    qa_id: int | None = None
    sort_order: int = Field(default=0)
    is_active: bool = Field(default=True)
    is_demo: bool = Field(default=False)

class SuggestionUpdate(BaseModel):
    text_ru: str | None = Field(None, min_length=1, max_length=500)
    qa_id: int | None = None
    sort_order: int | None = None
    is_active: bool | None = None
    is_demo: bool | None = None

def _qa_to_dict(qa: ChatbotQA) -> dict[str, Any]:
    return {
        "id": qa.id,
        "keywords": qa.keywords,
        "answer_ru": qa.answer_ru,
        "translations": qa.translations,
        "category": qa.category,
        "sort_order": qa.sort_order,
        "is_active": qa.is_active,
        "is_demo": qa.is_demo,
        "created_at": qa.created_at.isoformat() if qa.created_at else None,
        "updated_at": qa.updated_at.isoformat() if qa.updated_at else None,
    }

def _sug_to_dict(s: ChatbotSuggestion) -> dict[str, Any]:
    return {
        "id": s.id,
        "text_ru": s.text_ru,
        "translations": s.translations,
        "qa_id": s.qa_id,
        "sort_order": s.sort_order,
        "is_active": s.is_active,
        "is_demo": s.is_demo,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }

@router.get("/qa")
async def list_qa(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    category: str | None = Query(None),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    stmt = select(ChatbotQA)
    if category:
        stmt = stmt.where(ChatbotQA.category == category)
    stmt = stmt.order_by(ChatbotQA.sort_order, ChatbotQA.id)

    count_q = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_q) or 0

    offset = (page - 1) * per_page
    items = db.scalars(stmt.offset(offset).limit(per_page)).all()

    return {
        "ok": True,
        "items": [_qa_to_dict(q) for q in items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
    }

@router.get("/qa/{qa_id}")
async def get_qa(
    qa_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    qa = db.get(ChatbotQA, qa_id)
    if not qa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return {"ok": True, "item": _qa_to_dict(qa)}

@router.post("/qa", status_code=status.HTTP_201_CREATED)
async def create_qa(
    body: QACreate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    translations = await translate_qa(body.keywords, body.answer_ru)

    qa = ChatbotQA(
        keywords=body.keywords,
        answer_ru=body.answer_ru,
        translations=translations,
        category=body.category,
        sort_order=body.sort_order,
        is_active=body.is_active,
        is_demo=body.is_demo,
    )
    db.add(qa)
    db.commit()
    db.refresh(qa)

    logger.info("chatbot QA created id=%s by admin_id=%s", qa.id, admin_user.id)
    return {"ok": True, "item": _qa_to_dict(qa)}

@router.put("/qa/{qa_id}")
async def update_qa(
    qa_id: int,
    body: QAUpdate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    qa = db.get(ChatbotQA, qa_id)
    if not qa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


    needs_retranslate = body.keywords is not None or body.answer_ru is not None

    if body.keywords is not None:
        qa.keywords = body.keywords
    if body.answer_ru is not None:
        qa.answer_ru = body.answer_ru
    if body.category is not None:
        qa.category = body.category
    if body.sort_order is not None:
        qa.sort_order = body.sort_order
    if body.is_active is not None:
        qa.is_active = body.is_active
    if body.is_demo is not None:
        qa.is_demo = body.is_demo

    if needs_retranslate:
        qa.translations = await translate_qa(qa.keywords, qa.answer_ru)

    db.commit()
    db.refresh(qa)

    logger.info("chatbot QA updated id=%s by admin_id=%s", qa_id, admin_user.id)
    return {"ok": True, "item": _qa_to_dict(qa)}

@router.post("/qa/{qa_id}/retranslate")
async def retranslate_qa(
    qa_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    qa = db.get(ChatbotQA, qa_id)
    if not qa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    qa.translations = await translate_qa(qa.keywords, qa.answer_ru)
    db.commit()
    db.refresh(qa)

    return {"ok": True, "item": _qa_to_dict(qa)}

@router.post("/qa/{qa_id}/retranslate/{lang}")
async def retranslate_qa_lang(
    qa_id: int,
    lang: str,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    if lang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported language: {lang}",
        )
    qa = db.get(ChatbotQA, qa_id)
    if not qa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    new_trans = await translate_qa(qa.keywords, qa.answer_ru, langs=[lang])
    translations = dict(qa.translations or {})
    translations.update(new_trans)
    qa.translations = translations
    db.commit()
    db.refresh(qa)

    return {"ok": True, "lang": lang, "translation": qa.translations.get(lang)}

@router.patch("/qa/{qa_id}/translations/{lang}")
async def patch_qa_translation(
    qa_id: int,
    lang: str,
    body: QATranslationPatch,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    if lang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported language: {lang}",
        )
    qa = db.get(ChatbotQA, qa_id)
    if not qa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    translations = dict(qa.translations or {})
    current = dict(translations.get(lang) or {})
    if body.keywords is not None:
        current["keywords"] = body.keywords
    if body.answer is not None:
        current["answer"] = body.answer
    translations[lang] = current
    qa.translations = translations
    db.commit()
    db.refresh(qa)

    logger.info(
        "chatbot QA %s translation[%s] patched by admin_id=%s", qa_id, lang, admin_user.id
    )
    return {"ok": True, "lang": lang, "translation": qa.translations.get(lang)}

@router.delete("/qa/{qa_id}")
async def delete_qa(
    qa_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    qa = db.get(ChatbotQA, qa_id)
    if not qa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    db.delete(qa)
    db.commit()

    logger.info("chatbot QA deleted id=%s by admin_id=%s", qa_id, admin_user.id)
    return {"ok": True}

@router.get("/suggestions")
async def list_suggestions(
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    rows = db.scalars(
        select(ChatbotSuggestion).order_by(
            ChatbotSuggestion.sort_order, ChatbotSuggestion.id
        )
    ).all()
    return {"ok": True, "items": [_sug_to_dict(s) for s in rows]}

@router.post("/suggestions", status_code=status.HTTP_201_CREATED)
async def create_suggestion(
    body: SuggestionCreate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    translations = await translate_suggestion(body.text_ru)

    sug = ChatbotSuggestion(
        text_ru=body.text_ru,
        translations=translations,
        qa_id=body.qa_id,
        sort_order=body.sort_order,
        is_active=body.is_active,
        is_demo=body.is_demo,
    )
    db.add(sug)
    db.commit()
    db.refresh(sug)

    logger.info(
        "chatbot suggestion created id=%s by admin_id=%s", sug.id, admin_user.id
    )
    return {"ok": True, "item": _sug_to_dict(sug)}

@router.put("/suggestions/{sug_id}")
async def update_suggestion(
    sug_id: int,
    body: SuggestionUpdate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    sug = db.get(ChatbotSuggestion, sug_id)
    if not sug:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    needs_retranslate = body.text_ru is not None

    if body.text_ru is not None:
        sug.text_ru = body.text_ru
    if body.qa_id is not None:
        sug.qa_id = body.qa_id
    if body.sort_order is not None:
        sug.sort_order = body.sort_order
    if body.is_active is not None:
        sug.is_active = body.is_active
    if body.is_demo is not None:
        sug.is_demo = body.is_demo

    if needs_retranslate:
        sug.translations = await translate_suggestion(sug.text_ru)

    db.commit()
    db.refresh(sug)

    logger.info(
        "chatbot suggestion updated id=%s by admin_id=%s", sug_id, admin_user.id
    )
    return {"ok": True, "item": _sug_to_dict(sug)}

@router.delete("/suggestions/{sug_id}")
async def delete_suggestion(
    sug_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.CHATBOT_MANAGE)),
) -> dict:
    sug = db.get(ChatbotSuggestion, sug_id)
    if not sug:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    db.delete(sug)
    db.commit()

    logger.info(
        "chatbot suggestion deleted id=%s by admin_id=%s", sug_id, admin_user.id
    )
    return {"ok": True}
