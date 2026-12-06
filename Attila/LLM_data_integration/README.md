# Warren Local Analytics & LLM Data Integration (`Attila/LLM_data_integration/`)

Pure-Python + stdlib `sqlite3` analytics engine and LLM context bridge that reads Warren's 4 real on-device data stores (read-only), builds an aligned day-by-day `daily_patterns` cache (`analytics.sqlite3`), computes exact habit correlations with sample-size guards (`n >= 5`), and formats a compact (~400–900 token) Personal Pattern Briefing for Gemini.

## Real Data Sources Read (Zero Schema Changes Needed)
1. **Revolut CSV / Finance SQLite:** `finance-statements/revolut-statement-personal-v1.sqlite3` (`statement_observation`)
2. **Receipts JSON:** `receipts/receipt-*.json` (`merchant`, `date`, `total`, `currency`, `items[]`)
3. **Phone Calendar SQLite:** `calendar/calendar.sqlite3` (`calendar_events` + waking-hours free windows)
4. **Health Connect SQLite:** `demo-seeder-history-v1.sqlite3` / `toolbox-history-v1.sqlite3` (`daily` + `derived_sleep`, preserving `NULL` vs `0`)

## 5-Line Drop-In Hook for `warren_chat.py` (After the 3 `last-*` Branches Merge)

In `Attila/UI_integration/app/warren_chat.py`, add an optional `personal_context: str = ""` parameter to `ask_gemini(...)`:

```python
from llm_data_integration.chat_bridge import build_augmented_instruction

def ask_gemini(
    prompt: str,
    history: list[ChatMessage],
    *,
    api_key: str,
    location: str | None,
    model: str = DEFAULT_CHAT_MODEL,
    personal_context: str = "",
) -> ChatReply:
    ...
    instruction = build_augmented_instruction(instruction, personal_context)
```

Then in `chat_view.py`, build `personal_context = build_personal_context_for_prompt(storage_root, prompt, include_personal_data=use_my_data)` before calling `ask_gemini(...)`!

## Run the Live Local Demo & Tests
```powershell
& "C:\Users\atiba\AppData\Local\Python\bin\python.exe" Attila\LLM_data_integration\demo_briefing.py
& "C:\Users\atiba\AppData\Local\Python\bin\python.exe" -W error::DeprecationWarning -m unittest discover -s Attila/LLM_data_integration/tests -p "test_*.py" -v
```
