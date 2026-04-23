# Rail Market Monitor

Автоматическая система мониторинга российского рынка железнодорожных грузовых перевозок и смежных транспортных отраслей.

Собирает новости из Telegram-каналов и новостных сайтов, анализирует через Claude API и отправляет ежедневный структурированный дайджест в Telegram.

---

## Быстрый старт

### 1. Получить Telegram API credentials

1. Войдите на [my.telegram.org](https://my.telegram.org)
2. Перейдите в **API development tools**
3. Создайте приложение — получите `api_id` и `api_hash`

### 2. Создать Telegram-бота

1. Напишите [@BotFather](https://t.me/BotFather): `/newbot`
2. Следуйте инструкциям — получите `BOT_TOKEN`
3. Добавьте бота в нужный чат или канал как администратора

### 3. Получить TELEGRAM_CHAT_ID

**Личный чат:**
- Напишите [@userinfobot](https://t.me/userinfobot) — он вернёт ваш числовой ID

**Группа или канал:**
- Перешлите любое сообщение из группы/канала в [@userinfobot](https://t.me/userinfobot)
- ID будет начинаться с `-100...`

### 4. Настроить .env

```bash
cd rail-market-monitor
cp .env.example .env
# Откройте .env и заполните все значения
```

```env
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=your_api_hash_here
TELEGRAM_BOT_TOKEN=123456789:AABBCCDDEEFFaabbccddeeff
TELEGRAM_CHAT_ID=-1001234567890
ANTHROPIC_API_KEY=sk-ant-...
```

### 5. Установить зависимости

```bash
pip install -r requirements.txt
```

### 6. Первый запуск

```bash
# Проверить импорты и конфигурацию (без API-вызовов)
python main.py --test

# Авторизоваться в Telegram (только один раз — создаёт session.session)
python main.py --auth

# Полный запуск: сбор → анализ → отправка дайджеста
python main.py
```

---

## Управление источниками

Источники хранятся в `sources.json`. Вы можете редактировать файл напрямую или через CLI:

```bash
# Просмотр всех источников (красивая таблица)
python source_manager.py list

# Только Telegram-каналы
python source_manager.py list --type telegram

# Только источники с тегом "ports"
python source_manager.py list --tag ports

# Добавить Telegram-канал
python source_manager.py add telegram @new_channel "Название" --tags "general,wagons" --priority medium

# Добавить веб-сайт
python source_manager.py add website "https://example.com/news/" "Название" \
  --tags "general" --selector "article.news-item" --priority medium

# Временно отключить источник (не удаляя)
python source_manager.py toggle @rzdpartner

# Удалить источник
python source_manager.py remove @old_channel

# Проверить доступность всех веб-сайтов
python source_manager.py check

# Статистика — сколько материалов от каждого источника за 7 дней
python source_manager.py stats
```

---

## Структура проекта

```
rail-market-monitor/
├── main.py                   # точка входа, оркестратор
├── config.py                 # настройки, ключевые слова, логирование
├── sources.json              # список источников (редактировать вручную)
├── parsers/
│   ├── telegram_parser.py    # чтение Telegram-каналов (Telethon)
│   ├── news_parser.py        # универсальный веб-скрапер
│   └── rzd_parser.py         # статистика РЖД / Росстат
├── analyzer.py               # суммаризация через Claude API
├── notifier.py               # отправка дайджеста в Telegram
├── storage.py                # SQLite: история материалов и дайджестов
├── source_manager.py         # CLI управления источниками
├── requirements.txt
├── .env.example
└── README.md
```

---

## Разделы дайджеста

| Раздел | Тематика |
|--------|---------|
| 🚂 СЕТЬ РЖД И ЭКСПЛУАТАЦИЯ | Пропускная способность, погрузка, инфраструктура |
| 🏭 ВАГОНОСТРОЕНИЕ И МАШИНОСТРОЕНИЕ | Заводы, новые модели, технологии |
| 🔧 ВАГОНОРЕМОНТ | ВРК, нормативы, ремонтные мощности |
| 🚃 ОПЕРАТОРЫ И ВАГОННЫЙ РЫНОК | Операторы, M&A, ставки аренды |
| 🚢 ПОРТЫ И МОРСКОЙ ФРАХТ | Стивидоры, фрахт, Baltic Dry Index |
| ⚙️ ЛОКОМОТИВНАЯ ТЯГА | ТМХ, Синара, сервис тяги |
| ⚖️ РЕГУЛЯТОРИКА И ПОЛИТИКА | Тарифы РЖД, ФАС, Минтранс |
| 💡 ГЛАВНЫЙ ИНСАЙТ ДНЯ | Самое важное из дайджеста |

---

## Ежедневный запуск — настройка расписания

### Linux / macOS (cron)

```bash
crontab -e
```

Добавьте строку для запуска каждый день в 08:00:

```
0 8 * * * cd /path/to/rail-market-monitor && /usr/bin/python3 main.py >> /path/to/rail-market-monitor/cron.log 2>&1
```

### Claude Code Routine (рекомендуется)

Если вы используете Claude Code, добавьте в `.claude/settings.json`:

```json
{
  "routines": [
    {
      "name": "daily-rail-digest",
      "schedule": "0 8 * * *",
      "command": "cd rail-market-monitor && python main.py"
    }
  ]
}
```

### Railway / Render / другой хостинг

Переменные окружения задайте в панели управления хостинга.
Команда запуска: `python main.py`

---

## Теги источников

Теги определяют, в какие разделы дайджеста попадают материалы:

| Тег | Раздел |
|-----|--------|
| `network` | 🚂 Сеть РЖД |
| `manufacturing` | 🏭 Вагоностроение |
| `repair` | 🔧 Вагоноремонт |
| `wagons`, `operators` | 🚃 Операторы и вагонный рынок |
| `ports`, `shipping` | 🚢 Порты и фрахт |
| `locomotives` | ⚙️ Локомотивная тяга |
| `regulation`, `tariffs` | ⚖️ Регуляторика |
| `general` | Общая тематика |

---

## Файлы данных (создаются автоматически)

| Файл | Описание |
|------|---------|
| `monitor.db` | SQLite: все собранные материалы и дайджесты |
| `monitor.log` | Полный лог работы (ротация 5 МБ × 3 файла) |
| `errors.log` | Только ошибки (ротация 2 МБ × 2 файла) |
| `session.session` | Telegram-сессия (создаётся при `--auth`) |
