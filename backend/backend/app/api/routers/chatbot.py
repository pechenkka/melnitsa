from __future__ import annotations

import logging
from http import HTTPStatus

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_optional_session
from app.db.models.chatbot import ChatbotQA, ChatbotSuggestion
from app.db.models.site_settings import get_bool_setting

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chatbot", tags=["chatbot"])

_DEFAULT_ANSWER_RU = (
    "Спасибо за вопрос. Для детальной проработки рекомендуем связаться "
    "с менеджером по телефону +7 (707) 804-56-06 "
    "или оставить заявку через форму на сайте."
)
_DEFAULT_ANSWERS: dict[str, str] = {
    "ru": _DEFAULT_ANSWER_RU,
    "kk": (
        "Сұрақ үшін рақмет. Менеджермен +7 (707) 804-56-06 телефоны арқылы хабарласыңыз "
        "немесе сайттағы форма арқылы өтінім қалдырыңыз."
    ),
    "en": (
        "Thank you for your question. Please contact our manager at +7 (707) 804-56-06 "
        "or submit a request via the form on our website."
    ),
    "zh-CN": (
        "感谢您的提问。如需详细咨询，请致电 +7 (707) 804-56-06 联系我们的经理，"
        "或通过网站上的表格提交申请。"
    ),
    "de": (
        "Vielen Dank für Ihre Frage. Bitte kontaktieren Sie unseren Manager unter "
        "+7 (707) 804-56-06 oder hinterlassen Sie eine Anfrage über das Formular auf unserer Website."
    ),
    "fr": (
        "Merci pour votre question. Pour une consultation détaillée, veuillez contacter "
        "notre responsable au +7 (707) 804-56-06 ou soumettre une demande via le formulaire sur notre site."
    ),
    "it": (
        "Grazie per la sua domanda. Per una consulenza dettagliata, la preghiamo di contattare "
        "il nostro manager al +7 (707) 804-56-06 o di inviare una richiesta tramite il modulo sul nostro sito."
    ),
    "sr": (
        "Хвала на питању. За детаљне консултације контактирајте нашег менаџера на "
        "+7 (707) 804-56-06 или оставите захтев путем обрасца на нашем сајту."
    ),
    "ja": (
        "ご質問ありがとうございます。詳しいご相談は、+7 (707) 804-56-06 までお電話いただくか、"
        "ウェブサイトのフォームよりお申し込みください。"
    ),
    "es": (
        "Gracias por su pregunta. Para una consulta detallada, comuníquese con nuestro gerente "
        "al +7 (707) 804-56-06 o envíe una solicitud a través del formulario en nuestro sitio web."
    ),
    "pt": (
        "Obrigado pela sua pergunta. Para uma consulta detalhada, entre em contato com nosso gerente "
        "pelo +7 (707) 804-56-06 ou envie uma solicitação através do formulário em nosso site."
    ),
    "ar": (
        "شكراً على سؤالك. للحصول على استشارة مفصلة، يرجى التواصل مع مديرنا على الرقم "
        "+7 (707) 804-56-06 أو تقديم طلب عبر النموذج على موقعنا."
    ),
    "tr": (
        "Sorunuz için teşekkürler. Ayrıntılı danışma için lütfen yöneticimizle "
        "+7 (707) 804-56-06 numaralı telefondan iletişime geçin veya web sitemizdeki form aracılığıyla başvuru bırakın."
    ),
    "hi": (
        "आपके प्रश्न के लिए धन्यवाद। विस्तृत परामर्श के लिए कृपया +7 (707) 804-56-06 पर "
        "हमारे प्रबंधक से संपर्क करें या वेबसाइट पर फॉर्म के माध्यम से अनुरोध भेजें।"
    ),
    "ko": (
        "질문해 주셔서 감사합니다. 자세한 상담은 +7 (707) 804-56-06으로 담당자에게 연락하시거나 "
        "웹사이트 양식을 통해 문의를 남겨주세요."
    ),
    "uz": (
        "Savol uchun rahmat. Batafsil maslahat uchun +7 (707) 804-56-06 raqamiga "
        "menejerimizga murojaat qiling yoki veb-saytimizda shakl orqali so'rov qoldiring."
    ),
    "pl": (
        "Dziękujemy za pytanie. W celu szczegółowej konsultacji prosimy o kontakt z naszym menedżerem "
        "pod numerem +7 (707) 804-56-06 lub złożenie wniosku przez formularz na stronie."
    ),
    "nl": (
        "Bedankt voor uw vraag. Voor een gedetailleerde consultatie kunt u contact opnemen met "
        "onze manager via +7 (707) 804-56-06 of een verzoek indienen via het formulier op onze website."
    ),
    "uk": (
        "Дякуємо за питання. Для детальної консультації зверніться до менеджера за телефоном "
        "+7 (707) 804-56-06 або залиште заявку через форму на сайті."
    ),
}

class ChatbotRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    lang: str = Field(default="ru", min_length=2, max_length=10)

def _match_answer(qa: ChatbotQA, question: str, lang: str) -> str | None:
    q = question.strip().lower()

    if lang == "ru":
        keywords: list[str] = qa.keywords or []
        answer: str = qa.answer_ru
    else:
        trans = (qa.translations or {}).get(lang)
        if not trans:
            return None
        keywords = trans.get("keywords") or []
        answer = trans.get("answer") or ""
        if not answer:
            return None

    for kw in keywords:
        if kw and kw.lower() in q:
            return answer

    return None

@router.post("")
@router.post("/")
async def chatbot_reply(
    body: ChatbotRequest,
    session: Session | None = Depends(get_optional_session),
) -> JSONResponse:
    if not session:
        return JSONResponse(
            content={"answer": _DEFAULT_ANSWERS.get(body.lang, _DEFAULT_ANSWER_RU)}
        )

    try:
        show_demo = get_bool_setting(session, "show_demo_data", default=False)

        stmt = select(ChatbotQA).where(ChatbotQA.is_active.is_(True))
        if not show_demo:
            stmt = stmt.where(ChatbotQA.is_demo.is_(False))
        stmt = stmt.order_by(ChatbotQA.sort_order)

        entries = session.scalars(stmt).all()

        for qa in entries:
            answer = _match_answer(qa, body.question, body.lang)
            if answer:
                return JSONResponse(content={"answer": answer})

        return JSONResponse(
            content={"answer": _DEFAULT_ANSWERS.get(body.lang, _DEFAULT_ANSWER_RU)}
        )

    except Exception:
        logger.exception("chatbot_reply failed")
        return JSONResponse(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            content={"answer": _DEFAULT_ANSWERS.get(body.lang, _DEFAULT_ANSWER_RU)},
        )

@router.get("/suggestions")
async def chatbot_suggestions(
    lang: str = Query(default="ru", min_length=2, max_length=10),
    session: Session | None = Depends(get_optional_session),
) -> JSONResponse:
    if not session:
        return JSONResponse(content={"suggestions": []})

    try:
        show_demo = get_bool_setting(session, "show_demo_data", default=False)

        stmt = select(ChatbotSuggestion).where(ChatbotSuggestion.is_active.is_(True))
        if not show_demo:
            stmt = stmt.where(ChatbotSuggestion.is_demo.is_(False))
        stmt = stmt.order_by(ChatbotSuggestion.sort_order)

        rows = session.scalars(stmt).all()

        suggestions = []
        for row in rows:
            if lang == "ru":
                text = row.text_ru
            else:
                text = (row.translations or {}).get(lang) or row.text_ru
            suggestions.append({"id": row.id, "text": text, "qa_id": row.qa_id})

        return JSONResponse(content={"suggestions": suggestions})

    except Exception:
        logger.exception("chatbot_suggestions failed")
        return JSONResponse(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            content={"suggestions": []},
        )
