"""Готовый отклик под заказ: «как я представляюсь» + отклик нейросети (или подходящий шаблон, если ИИ выключен).
Радар только готовит текст — отправляет его на бирже сам фрилансер (биржи запрещают автоматические отклики)."""
import re

import db
import sources

DEFAULT_INTRO = ("Здравствуйте! Меня зовут Тим, я разработчик: сайты, Telegram-боты, парсеры и автоматизация. "
                 "Примеры работ — в портфолио: https://timneodev.github.io/")

GREETING_RE = re.compile(r"^\s*(здравствуйте|добрый (день|вечер)|привет(ствую)?)[^.!?\n]*[.!?]\s*", re.I)
BOT_LINK_RE = re.compile(r"[^.!?\n]*https?://t\.me/\w*bot\b[^.!?\n]*[.!?]?", re.I)  # предложения со ссылкой на бота
URL_RE = re.compile(r"https?://[^\s)»,]+")


def intro() -> str:
    return (db.get_setting("reply_intro") or "").strip() or DEFAULT_INTRO


def _sentences_with(url: str, text: str) -> re.Pattern:
    """Предложения, где встречается именно этот адрес (не его подстраницы)."""
    return re.compile(r"[^.!?\n]*" + re.escape(url.rstrip("/")) + r"/?(?![\w/])[^.!?\n]*[.!?]?[ \t]*")


def clean(text: str) -> str:
    """Убирает ссылки на неработающих демо-ботов и лишние пробелы."""
    text = BOT_LINK_RE.sub("", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def compose(head: str, body: str) -> str:
    """Представление + текст под заказ: без второго «Здравствуйте» и без повтора ссылок из представления."""
    body = GREETING_RE.sub("", clean(body), count=1)
    for url in URL_RE.findall(head):
        body = _sentences_with(url, body).sub("", body)
    body = body.strip()
    return f"{clean(head)}\n\n{body[:1].upper() + body[1:]}" if body else clean(head)


def ready_reply(o) -> str:
    """Готовый отклик под заказ ('' — нечего предложить: нет ни разбора ИИ, ни шаблонов)."""
    if sources.field(o, "ai_reply"):
        body = o["ai_reply"]
    else:
        rows = sources.rank_templates(db.list_templates(), o)
        if not rows:
            return ""
        body = rows[0][1]  # подходящий по нише, иначе первый
    return compose(intro(), body)
