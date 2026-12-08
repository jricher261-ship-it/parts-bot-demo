# -*- coding: utf-8 -*-
"""AI-слой: отбор лотов и генерация рекламных текстов.

OpenAI-совместимый API (LLM_BASE_URL/LLM_API_KEY/LLM_MODEL) — тот же стек, что у «Палмы».
"""
import json
import os
import re

import httpx

BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
API_KEY = os.getenv("LLM_API_KEY", "")
MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")


def _chat(prompt: str) -> str:
    if not API_KEY:
        return ""
    with httpx.Client(timeout=60) as client:
        resp = client.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
            },
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()


RICH_WORDS = re.compile(
    r"(панорам|кожа|nappa|вентиляц|массаж|память|бурместер|harman|bose|bose| matrix|"
    r"led|лазер|ксенон|комфорт|премиум|m|amg|gti|sline|s line|quattro|x-drive|пневмо|"
    r"подогрев|проекц|камера|360|抬头|b&o|bang)",
    re.IGNORECASE,
)


def score_listings(listings: list) -> list:
    """Отбор топ-10. Двухступенчато: дешёвый эвристический фильтр → AI, если доступен."""
    # Шаг 1: быстрый скоринг по сигналам «богатства» (бесплатно)
    def quick(l):
        s = 0.0
        if RICH_WORDS.search(l.title):
            s += 2.0
        if l.price >= 800:  # дешевле — редко окупается разбор
            s += min(l.price / 2000, 2.0)
        if any(w in l.title.lower() for w in ("m ", "amg", "gti", "s55", "b58", "vr38", "nose cut", "ноускат")):
            s += 1.5
        return s

    ranked = sorted(listings, key=quick, reverse=True)
    top = ranked[:12]

    # Шаг 2: AI-оценка, если есть ключ (не блокируем демо без ключа)
    if API_KEY and top:
        brief = "\n".join(
            f"{i+1}. {l.title} | ${l.price:.0f} | {l.condition} | {l.location}"
            for i, l in enumerate(top)
        )
        answer = _chat(
            "Ты эксперт по разбору авто из США/Европы. Оцени 12 лотов по потенциальной "
            "ценности запчастей (0-10): богатая комплектация, дорогие опции, состояние. "
            "Верни СТРОГО JSON: {\"scores\": [n,n,...]} — по одному числу на лот, в том же порядке.\n\n" + brief
        )
        try:
            scores = json.loads(answer)["scores"]
            if len(scores) == len(top):
                for l, s in zip(top, scores):
                    l.raw["ai_score"] = float(s)
                top = sorted(top, key=lambda l: l.raw.get("ai_score", 0), reverse=True)
        except (json.JSONDecodeError, KeyError, TypeError):
            pass  # оставляем эвристический порядок
    return top[:10]


STYLES = {"1": "продающий и энергичный", "2": "экспертный и сдержанный", "3": "короткий для канала-витрины"}


def generate_ad(listing, style: str = "1") -> str:
    """Рекламное описание лота в заданном стиле. Фallback — шаблон, если нет API-ключа."""
    style_desc = STYLES.get(style, STYLES["1"])
    if not API_KEY:
        return (
            f"🔧 {listing.title}\n"
            f"💰 ${listing.price:.0f} {listing.currency} · Состояние: {listing.condition or 'б/у'}\n"
            f"📍 {listing.location}\n"
            f"✅ Отобрано AI-поиском: приоритет богатой комплектации и окупаемости запчастей.\n"
            f"🔗 {listing.url}"
        )
    return _chat(
        f"Напиши рекламное описание лота для Telegram-канала по авторазбору.\n"
        f"Стиль: {style_desc}.\n"
        f"Данные: {listing.title}. Цена: ${listing.price:.0f}. "
        f"Состояние: {listing.condition or 'б/у'}. Локация: {listing.location}.\n"
        f"Требования: без выдуманных фактов, только из данных; 4–7 строк; эмодзи умеренно; "
        f"в конце строка со ссылкой-плейсхолдером [ССЫЛКА]."
    )
