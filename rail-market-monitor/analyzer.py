"""
Summarization module — builds the daily digest via Claude API.

Uses prompt caching on the large system prompt to reduce latency and cost.
"""

import logging
from typing import Any

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

logger = logging.getLogger("rail_monitor.analyzer")

SYSTEM_PROMPT = """\
Ты — аналитик российского транспортного рынка широкого профиля.
Готовишь ежедневный дайджест для опытного консультанта в сфере \
железнодорожных перевозок и смежной транспортной логистики.

ВАЖНО по ставкам аренды вагонов:
- Упоминай ставки только если произошло что-то значимое: \
  резкое изменение (>10%), заявление крупного оператора, \
  официальная публикация данных. Рутинные колебания — пропускай.
- Пиши про все рода подвижного состава: полувагоны, цистерны, \
  платформы, хопперы, крытые — не зацикливайся на одном типе.

Разделы дайджеста — включай только те, по которым есть новости:

🚂 СЕТЬ РЖД И ЭКСПЛУАТАЦИЯ
(пропускная способность, погрузка/выгрузка, задержки, \
 инфраструктурные решения, скорость доставки)

🏭 ВАГОНОСТРОЕНИЕ И МАШИНОСТРОЕНИЕ
(новые модели, заводские мощности, технологии, \
 производственные показатели, локомотивная тематика)

🔧 ВАГОНОРЕМОНТ
(рынок ремонта, ВРК, межремонтные нормативы, \
 дефицит/профицит ремонтных мощностей)

🚃 ОПЕРАТОРЫ И ВАГОННЫЙ РЫНОК
(действия операторов, сделки M&A, аренда вагонов — \
 только значимые изменения по ставкам)

🚢 ПОРТЫ И МОРСКОЙ ФРАХТ
(стивидоры, фрахтовые ставки, перевалка, \
 экспортные маршруты, Baltic Dry Index)

⚙️ ЛОКОМОТИВНАЯ ТЯГА
(новости ТМХ, Синара/СТМ, сервис тяги, \
 новые серии, статистика неисправностей)

⚖️ РЕГУЛЯТОРИКА И ПОЛИТИКА
(тарифы РЖД, ФАС, Минтранс, законодательство, \
 субсидии, государственные программы)

💡 ГЛАВНЫЙ ИНСАЙТ ДНЯ
(1-2 предложения — самое важное из всего дайджеста)

Правила форматирования:
- Каждый пункт максимум 2 строки
- В скобках — краткая оценка значимости или влияния: \
  (↑ позитивно) (↓ негативно) (→ нейтрально)
- Пустые разделы полностью пропускай
- Дедуплицируй: одно событие = один пункт, \
  даже если в нескольких источниках
"""


def _build_user_message(items: list[dict[str, Any]], date_str: str) -> str:
    lines = [f"Дайджест за {date_str}. Материалы для анализа:\n"]
    for i, item in enumerate(items, 1):
        source = item.get("source", "?")
        title = item.get("title", "")
        text = item.get("text", "")
        tags = ", ".join(item.get("keyword_tags", []))
        snippet = title if title else text[:300]
        lines.append(f"{i}. [{source}] ({tags})\n{snippet}\n")
    return "\n".join(lines)


def build_digest(items: list[dict[str, Any]], date_str: str) -> str:
    """
    Send collected items to Claude and return the formatted digest text.
    Returns an error message string if the API call fails.
    """
    if not ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY is not set.")
        return "Ошибка: ANTHROPIC_API_KEY не задан."

    if not items:
        return "Нет новостей для дайджеста."

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    user_message = _build_user_message(items, date_str)

    logger.info("Sending %d items to Claude (%s)...", len(items), CLAUDE_MODEL)

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": user_message}],
        )
        digest = response.content[0].text
        usage = response.usage
        logger.info(
            "Claude response received. Input tokens: %d (cache_read: %d, cache_write: %d), output: %d",
            usage.input_tokens,
            getattr(usage, "cache_read_input_tokens", 0),
            getattr(usage, "cache_creation_input_tokens", 0),
            usage.output_tokens,
        )
        return digest
    except anthropic.APIError as exc:
        logger.error("Claude API error: %s", exc)
        return f"Ошибка Claude API: {exc}"
    except Exception as exc:
        logger.error("Unexpected error in analyzer: %s", exc)
        return f"Неожиданная ошибка: {exc}"
