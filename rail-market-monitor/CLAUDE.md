# Rail Market Monitor

Run `python main.py` to collect market data and send daily digest.

Sources are configured in `sources.json` — edit it directly to add/remove sources.
Use `source_manager.py` CLI to manage sources conveniently.

If `session.session` is missing — Telegram collection is skipped automatically; web sources still run.
To create a session: `python main.py --auth`

Log errors to `errors.log`. Full run log in `monitor.log`.

## Key commands

```
python main.py                 # full run
python main.py --test          # verify imports & config (no API calls)
python main.py --collect       # collect only, no digest
python main.py --digest-only   # build digest from stored items
python main.py --auth          # Telegram interactive login

python source_manager.py list
python source_manager.py add telegram @channel "Name" --tags "general"
python source_manager.py toggle @channel
python source_manager.py check
python source_manager.py stats
```

## Files

| File | Purpose |
|------|---------|
| `main.py` | Orchestrator entry point |
| `config.py` | All settings, keywords, logging setup |
| `sources.json` | Managed list of Telegram channels and websites |
| `parsers/telegram_parser.py` | Telethon-based Telegram reader |
| `parsers/news_parser.py` | Universal website scraper |
| `parsers/rzd_parser.py` | RZD/Rosstat statistics pages |
| `analyzer.py` | Claude API summarization with caching |
| `notifier.py` | Telegram bot message sender |
| `storage.py` | SQLite persistence |
| `source_manager.py` | CLI for managing sources.json |
