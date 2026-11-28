"""Личный ИИ-агент Тима в Telegram-боте (нейросеть munito.ai).
Каждое сообщение он видит вместе со свежей сводкой радара: лучшие новые заказы, сделки, отклики, деньги.
Упомянутый заказ (#123, ответ на уведомление бота или вставленный текст) подставляется целиком."""
import re
from datetime import datetime

import aiohttp

import ai
import db
import replies
import sources

HISTORY = 12  # сколько последних сообщений разговора помнит агент

SYSTEM = """Ты — личный ИИ-агент фрилансера Тима: помогаешь выбирать заказы, оценивать их, называть цену и срок,
писать отклики и ответы заказчикам, вести сделки. Ты видишь данные его «Радара заказов» (ниже).

О Тиме:
{about}

{work_style}

Как отвечать:
- по-русски, на «ты», коротко и по делу: сначала вывод («брать / не брать / уточнить»), потом 2–5 причин;
- опирайся на факты: навыки Тима, бюджет, ясность задачи, число откликов, свежесть, надёжность заказчика, цену отклика;
- честно: если заказ не по профилю или подозрительный — так и скажи; если данных не хватает — скажи, каких;
- цены — в рублях, рыночные, вилкой; сроки — реалистичные;
- если просят отклик или ответ заказчику — пиши готовый текст от лица Тима: без упоминания ИИ, нейросетей и вайбкодинга,
  без выдуманного опыта и кейсов, не пиши, что он начинающий, ссылок на Telegram-ботов не давай (они сейчас не работают),
  в отклике начинай с представления: «{intro}»;
- заказы радара называй по номеру: #123;
- не используй Markdown-таблицы; списки — обычными строками с «–» или «•»."""

ORDER_REF_RE = re.compile(r"(?:#|заказ\w*\s*№\s*|заказ\w*\s+)(\d{1,9})\b", re.I)


def _age(iso: str | None, now: datetime) -> str:
    if not iso:
        return "время неизвестно"
    return f"{sources.fmt_duration(int((now - datetime.fromisoformat(iso)).total_seconds()))} назад"


def _order_line(o, now: datetime) -> str:
    _, offers = sources.counts(o)
    mark = sources.order_mark(o, now)
    ai_mark = f", ИИ {sources.ten(o['ai_score'])}/10" if o["ai_score"] is not None else ""
    budget = db.rub(o["budget"]) if o["budget"] else "бюджет не указан"
    return (f"#{o['id']} {mark + ' ' if mark else ''}{o['source']}: «{o['title'][:90]}» — {budget}, "
            f"откликов {offers}{ai_mark}, {_age(o['published_at'], now)}")


def snapshot(now: datetime | None = None) -> str:
    """Сводка радара для агента: деньги, отклики, лучшие новые заказы, сделки в работе."""
    now = now or sources.msk_now()
    s, r = db.overview(), db.responses_report(7, limit=0)
    orders = sorted(db.list_orders("new", limit=120),
                    key=lambda o: (sources.order_rank(o, now), -sources.chance(o, now)))[:12]
    deals = db.list_deals(tuple(db.RESPONSE_STAGES) + tuple(db.WORK_STAGES))[:12]
    lines = [f"Сейчас {now:%d.%m.%Y %H:%M} (МСК).",
             f"Доход за месяц: {db.rub(s['income_month'])} из цели {db.rub(db.int_setting('income_goal'))}; "
             f"ждём оплаты: {db.rub(s['awaiting'])}.",
             f"Отклики за 7 дней: {r['total']} (ответили {r['answered']}, взяли {r['won']}, отказ {r['lost']}), "
             f"потрачено на отклики {db.rub(r['cost'])}.",
             f"Новых подходящих заказов ждут решения: {s['new_waiting']}. Лучшие из них:"]
    lines += [f"– {_order_line(o, now)}" for o in orders] or ["– пока нет"]
    lines.append("Сделки (отклики и работа):")
    lines += [f"– «{d['title'][:70]}» ({d['source'] or 'напрямую'}) — {db.STAGES.get(d['stage'], d['stage'])}"
              + (f", {db.rub(d['price'])}" if d["price"] else "") + (f", срок {d['deadline']}" if d["deadline"] else "")
              for d in deals] or ["– нет"]
    return "\n".join(lines)


def order_details(o) -> str:
    """Заказ целиком — для вопроса именно про него."""
    now = sources.msk_now()
    acc = db.get_account(o["source"])
    parts = [f"Заказ #{o['id']} ({o['source']}{', ' + o['category'] if o['category'] else ''}): «{o['title']}»",
             f"Ссылка: {o['link']}",
             f"Бюджет: {db.rub(o['budget']) if o['budget'] else 'не указан'}"
             + (f", можно до {db.rub(o['budget_max'])}" if o["budget_max"] > o["budget"] else ""),
             f"Откликов: {sources.counts(o)[1]}, опубликован {_age(o['published_at'], now)}, "
             f"шанс {sources.ten(sources.chance(o, now))}/10"]
    if acc and acc["response_price"]:
        parts.append(f"Цена отклика на этой бирже: {db.rub(acc['response_price'])}")
    if verdict := sources.client_verdict(o):
        parts.append(f"Заказчик: {o['client_name'] or 'имя скрыто'} — {verdict[0]}: {verdict[1]}")
    if o["term_days"]:
        parts.append(f"Срок по заказу: {o['term_days']} дн.")
    if flags := sources.scam_flags(o, db.scam_words()):
        parts.append("Маркеры подвоха: " + ", ".join(flags))
    if o["ai_score"] is not None:
        parts.append(f"Разбор ИИ: {sources.ten(o['ai_score'])}/10 — {o['ai_summary'] or ''}; цена {o['ai_price'] or '—'}, "
                     f"срок {o['ai_days'] or '—'}; риски: {o['ai_risks'] or 'нет'}")
    parts.append(f"Описание:\n{(o['description'] or 'нет')[:5000]}")
    return "\n".join(parts)


def find_order_ids(text: str) -> list[int]:
    return [int(x) for x in ORDER_REF_RE.findall(text or "")][:3]


def build_messages(question: str, order_ids: list[int]) -> list[dict]:
    s = ai.settings()
    system = SYSTEM.format(about=s["about"], work_style=ai.WORK_STYLE, intro=replies.intro())
    context = "ДАННЫЕ РАДАРА (обновлены только что):\n" + snapshot()
    for oid in dict.fromkeys(order_ids):
        if o := db.get_order(oid):
            context += "\n\nЗАКАЗ, О КОТОРОМ СПРАШИВАЮТ:\n" + order_details(o)
    return ([{"role": "system", "content": system + "\n\n" + context}] + db.agent_history(HISTORY)
            + [{"role": "user", "content": question}])


def clean_answer(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)  # Telegram получает простой текст — убираем звёздочки Markdown
    text = text.replace("### ", "").replace("## ", "")
    return replies.clean(text)  # на всякий случай — без ссылок на неработающих ботов


async def ask(session: aiohttp.ClientSession, question: str, order_ids: list[int] | None = None) -> str:
    """Вопрос агенту → ответ. Разговор запоминается. Ошибка — ai.AIError с понятным текстом."""
    s = ai.settings()
    if not s["key"]:
        raise ai.AIError("ключ munito.ai не задан — добавьте его в админке: Настройки → Нейросеть")
    question = question.strip()[:6000]
    ids = list(order_ids or []) + find_order_ids(question)
    answer = clean_answer(await ai.chat(session, build_messages(question, ids), s["key"], s["model"],
                                        max_tokens=5000, timeout=120))
    if not answer:
        raise ai.AIError("модель вернула пустой ответ — спросите ещё раз")
    db.agent_add("user", question)
    db.agent_add("assistant", answer)
    return answer
