# N8N AI Triage — Webhook → Ollama → Валидация → Маршрутизация

Pet-проект: low-code AI-пайплайн в N8N, который принимает сырое обращение клиента, классифицирует его через локальную LLM и раскладывает по очередям auto / manual_review.

## Задача
В поддержку приходит неструктурированное сообщение (чат, форма, почта). Нужно автоматически:
- определить категорию (returns, delivery, billing, other);
- оценить приоритет (low, medium, high);
- сделать краткое summary;
- понять, нужно ли уточнение (needs_clarification) и сформировать вопросы;
- не терять обращения, если LLM ответила ошибкой или кривым JSON.

## Архитектура

    Webhook (POST /webhook-test/ai-triage)
       ↓
    Ollama LLM (HTTP Request к qwen2.5:3b, retry 3 раза, onError -> Error-ветка)
       ↓ success                     ↓ error
    Validate & Route (Code)      HTTP Error Fallback
       ↓
    Auto or Manual (Switch: route == "auto")
       ├── Auto Queue (NoOp)
       └── Manual Review (NoOp)
       ↓
    Respond to Webhook (JSON-ответ клиенту)

### Что делает каждая нода
- Webhook — принимает POST с JSON вида {"source": "...", "user": "...", "text": "..."}.
- Ollama LLM — отправляет текст в локальную Ollama (http://127.0.0.1:11434/v1/chat/completions, модель qwen2.5:3b, temperature=0, response_format=json_object). Настроены retryOnFail=true, maxTries=3, onError=continueErrorOutput.
- Validate & Route (Code) — парсит JSON из ответа модели, проверяет:
  - не пустой ли ответ и валиден ли JSON;
  - категория входит в допустимый список (returns, delivery, billing, other);
  - приоритет валиден (иначе medium);
  - возвращает route: "auto" или route: "manual_review" с причиной (reason).
- Auto or Manual (Switch) — пускает по веткам auto и manual_review.
- Auto Queue / Manual Review / HTTP Error Fallback — заглушки очередей (в проде: Jira / Telegram / БД / алерт дежурному).
- Respond to Webhook — возвращает итоговый JSON вызывающей стороне.

## Что проверено
1. Happy path: отправка реального обращения через test_webhook.py → HTTP 200, status: "auto", route: "auto", заполнен data (category, priority, summary, questions).
2. Пути Webhook: POST /webhook/ai-triage возвращает 404, пока workflow не активен; POST /webhook-test/ai-triage работает в режиме Execute.
3. IPv6-ловушка: Node.js в N8N стучится в localhost как в ::1, а Ollama слушает 127.0.0.1 → исправлено заменой URL на http://127.0.0.1:11434/...
4. Fallback-ветка заложена на:
   - HTTP-ошибку / таймаут Ollama (после 3 retry);
   - пустой ответ модели;
   - невалидный JSON;
   - недопустимую категорию.

## Запуск

1. Запустить Ollama и модель:
   ollama run qwen2.5:3b

2. Запустить N8N (нужен Node.js 22 через nvm, т.к. Node 26 пока не поддерживается):
   nvm use 22
   N8N_SECURE_COOKIE=false npx n8n

   Открыть http://localhost:5678, создать локального владельца.

3. Импортировать workflow:
   - скопировать содержимое 03_n8n_workflow/workflow.json;
   - вставить на холст N8N (Cmd + V) или через меню Import from File.

4. Проверить URL в ноде Ollama LLM: должен быть http://127.0.0.1:11434/v1/chat/completions.

5. Нажать Execute workflow и в терминале выполнить:
   python3 03_n8n_workflow/test_webhook.py

### Проверка fallback (по желанию)
- Остановить Ollama и запустить test_webhook.py — запрос должен уйти по ветке ошибки/fallback.
- Или передать пустой текст:
  python3 03_n8n_workflow/test_webhook.py ""

## Ограничения и выводы
- Локальная qwen2.5:3b может отвечать медленно и иногда давать нестабильный JSON — поэтому важны retry и ветка fallback, а не слепая вера в промпт.
- В N8N_SECURE_COOKIE=false работаем только локально по HTTP; для продакшена нужен HTTPS.
- No-op ноды Auto Queue / Manual Review — точки расширения под реальные интеграции (Jira, Telegram, БД).

## Стек
- N8N (Webhook, HTTP Request, Code, Switch, Respond to Webhook)
- Ollama + Qwen 2.5 3B (OpenAI-совместимый API)
- Python (тестовый клиент test_webhook.py)
- Node.js 22 (через nvm) для запуска N8N
