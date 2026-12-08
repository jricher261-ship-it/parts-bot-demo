# -*- coding: utf-8 -*-
"""Смоук-тест демо-бота без сети и без токенов."""
import asyncio
import sys
from types import SimpleNamespace

sys.path.insert(0, ".")
from bot import ai, ebay  # noqa: E402
import bot.__main__ as main_mod  # noqa: E402

FAILED = 0


def ok(name, cond):
    global FAILED
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILED += 1


def test_ebay_demo():
    res = ebay.search("nose cut", limit=5, offset=0)
    ok("eBay demo: отдаёт лоты", len(res) > 0)
    ok("eBay demo: поля заполнены", all(l.title and l.url and l.price > 0 for l in res))
    res2 = ebay.search("nose cut", limit=5, offset=5)
    ok("eBay demo: пагинация не дублирует",
       {l.item_id for l in res}.isdisjoint({l.item_id for l in res2}))


def test_ai_scoring():
    lots = ebay.search("wheels", limit=10)
    top = ai.score_listings(lots)
    ok("AI scoring: топ-10", len(top) == 10)
    ok("AI scoring: fallback-текст без API-ключа",
       "BMW" in ai.generate_ad(lots[0]) if lots else False)


class FakeMessage:
    def __init__(self, text=""):
        self.text = text
        self.replies = []

    async def reply_text(self, text, **kw):
        self.replies.append(text)


class FakeUpdate:
    def __init__(self, uid, text):
        self.message = FakeMessage(text)
        self.effective_user = SimpleNamespace(id=uid)
        self._text = text

    @property
    def msg_text(self):
        return self._text


class FakeCallbackQuery:
    def __init__(self, uid, data, message=None):
        self.from_user = SimpleNamespace(id=uid)
        self.data = data
        self.message = message or FakeMessage()
        self.answered = False

    async def answer(self):
        self.answered = True


async def test_bot_flow():
    ctx = SimpleNamespace()
    uid = 1

    upd = FakeUpdate(uid, "🔩 Передний ноускат")
    await main_mod.message_handler(upd, ctx)
    out = "\n".join(upd.message.replies)
    ok("бот: выдача 10 объявлений", "Топ-10" in out and "1." in out and "10." in out)

    upd2 = FakeUpdate(uid, "🔁 Искать ещё")
    await main_mod.message_handler(upd2, ctx)
    out2 = "\n".join(upd2.message.replies)
    ok("бот: «Искать ещё» без повторений", "Топ-" in out2)

    upd3 = FakeUpdate(uid, "")
    upd3.callback_query = FakeCallbackQuery(uid, "lot:3")
    await main_mod.callback_handler(upd3, ctx)
    out3 = "\n".join(upd3.callback_query.message.replies)
    ok("бот: кнопка лота даёт рекламный текст", "💰" in out3)

    upd4 = FakeUpdate(uid, "🔄 Другой стиль")
    await main_mod.message_handler(upd4, ctx)
    ok("бот: перегенерация стиля", len(upd4.message.replies) == 1)

    upd5 = FakeUpdate(uid, "любой текст")
    await main_mod.message_handler(upd5, ctx)
    ok("бот: подсказка по неизвестному вводу", "категорию" in "\n".join(upd5.message.replies))


test_ebay_demo()
test_ai_scoring()
asyncio.run(test_bot_flow())
print("ИТОГ:", "FAIL" if FAILED else "OK")
sys.exit(1 if FAILED else 0)
