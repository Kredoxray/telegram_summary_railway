import os
import logging
import logging.handlers
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent

# --- Telegram credentials ---
TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# --- Claude API ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# --- Behaviour ---
HOURS_LOOKBACK = int(os.getenv("HOURS_LOOKBACK", "24"))
MIN_KEYWORD_MATCHES = int(os.getenv("MIN_KEYWORD_MATCHES", "1"))
REQUEST_TIMEOUT = 15          # seconds per HTTP request
MAX_ITEMS_PER_SOURCE = 30     # cap to avoid token overload
CLAUDE_MODEL = "claude-sonnet-4-6"

# --- Paths ---
SOURCES_FILE = BASE_DIR / "sources.json"
DB_FILE = BASE_DIR / "monitor.db"
LOG_FILE = BASE_DIR / "monitor.log"
ERROR_LOG_FILE = BASE_DIR / "errors.log"
SESSION_FILE = str(BASE_DIR / "session")

# --- Logging setup ---
def setup_logging() -> logging.Logger:
    logger = logging.getLogger("rail_monitor")
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    # rotating main log
    main_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    main_handler.setLevel(logging.INFO)
    main_handler.setFormatter(fmt)

    # rotating error log
    err_handler = logging.handlers.RotatingFileHandler(
        ERROR_LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8"
    )
    err_handler.setLevel(logging.ERROR)
    err_handler.setFormatter(fmt)

    # console
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(fmt)

    logger.addHandler(main_handler)
    logger.addHandler(err_handler)
    logger.addHandler(console_handler)
    return logger


# ---------------------------------------------------------------------------
# Keyword groups for filtering and section tagging
# ---------------------------------------------------------------------------

KEYWORDS = {
    "wagons": [
        "полувагон", "вагон", "цистерна", "платформа", "хоппер",
        "фитинговая платформа", "крытый вагон", "думпкар", "рефрижератор",
        "контейнер", "ставка аренды", "ставка предоставления",
        "аренда вагонов", "лизинг вагонов", "парк вагонов",
        "профицит вагонов", "дефицит вагонов", "оборот вагона",
    ],
    "operators": [
        "пгк", "фгк", "атлант", "глобалтранс", "fesco", "новая перевозочная",
        "трансойл", "суэк", "евраз", "нлмк", "металлоинвест",
        "оператор подвижного состава", "грузовой оператор",
    ],
    "locomotives": [
        "локомотив", "тепловоз", "электровоз", "тяга",
        "тяговый подвижной состав", "2тэ25км", "эс5к", "3эс5к", "вл80",
        "машинист", "тмх", "трансмашхолдинг", "синара", "стм",
        "ремонт локомотивов", "сервис локомотивов", "приписной парк",
    ],
    "manufacturing": [
        "вагоностроение", "производство вагонов", "вагонный завод",
        "увз", "уралвагонзавод", "рм рейл", "алтайвагон",
        "тихвинский вагонзавод", "твсз", "новая модель вагона",
        "инновационный вагон", "осевая нагрузка", "жд машиностроение",
        "подшипник", "колесная пара", "литая деталь",
    ],
    "repair": [
        "вагоноремонт", "деповской ремонт", "капитальный ремонт вагонов",
        "врк", "врк-1", "врк-2", "врк-3", "вагоноремонтное предприятие",
        "плановый ремонт", "текущий отцепочный ремонт", "тор",
        "межремонтный пробег", "продление срока службы",
    ],
    "network": [
        "ржд", "железная дорога", "инфраструктура", "пропускная способность",
        "узкое место", "бам", "транссиб", "восточный полигон", "станция",
        "сортировочная", "путевое хозяйство", "скорость доставки",
        "погрузка", "выгрузка", "грузооборот", "грузовые перевозки",
    ],
    "regulation": [
        "тариф ржд", "тарифное руководство", "индексация тарифов",
        "фас", "минтранс", "регуляторика", "субсидии",
        "223-фз", "44-фз", "государственные закупки", "концессия",
    ],
    "ports_shipping": [
        "стивидор", "порт", "терминал", "перевалка", "стивидорная компания",
        "нмтп", "вмтп", "усть-луга", "новороссийск", "восточный",
        "морской фрахт", "фрахтовая ставка", "балкер", "контейнеровоз",
        "baltic dry index", "bdi", "каботаж", "экспортный маршрут",
    ],
}

# All keywords flattened for fast scanning
ALL_KEYWORDS = {kw for kws in KEYWORDS.values() for kw in kws}

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
