from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: list[str] = [
    "kk", "en", "zh-CN", "de", "fr", "it", "sr",
    "ja", "es", "pt", "ar", "tr", "hi", "ko", "uz", "pl", "nl", "uk",
]

_GTRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"
_TIMEOUT = 12.0

async def translate_text(
    text: str,
    target: str,
    source: str = "ru",
) -> str:
    if not text or not text.strip() or target == source:
        return text
    params = {
        "client": "gtx",
        "sl": source,
        "tl": target,
        "dt": "t",
        "q": text,
    }
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            r = await client.get(_GTRANSLATE_URL, params=params)
            r.raise_for_status()
            data = r.json()

            return "".join(
                part[0]
                for part in data[0]
                if isinstance(part, list) and part and isinstance(part[0], str)
            )
    except Exception as exc:
        logger.warning("translate_text(%s→%s) failed: %s", source, target, exc)
        return text

async def translate_qa(
    keywords: list[str],
    answer_ru: str,
    langs: list[str] | None = None,
) -> dict[str, dict]:
    target_langs = langs if langs is not None else SUPPORTED_LANGUAGES
    result: dict[str, dict] = {}
    for lang in target_langs:
        translated_answer = await translate_text(answer_ru, lang)
        translated_kw: list[str] = []
        for kw in keywords:
            translated_kw.append(await translate_text(kw, lang))
        result[lang] = {"keywords": translated_kw, "answer": translated_answer}
    return result

async def translate_suggestion(
    text_ru: str,
    langs: list[str] | None = None,
) -> dict[str, str]:
    target_langs = langs if langs is not None else SUPPORTED_LANGUAGES
    result: dict[str, str] = {}
    for lang in target_langs:
        result[lang] = await translate_text(text_ru, lang)
    return result
