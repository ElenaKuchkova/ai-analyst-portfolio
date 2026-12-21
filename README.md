# AI Analyst Portfolio

Pet-проекты по направлению «Аналитик AI-решений»: локальные LLM, structured outputs, RAG и low-code автоматизация.

## 1. LLM AS IS / TO BE Assistant
Превращает сырое описание бизнес-проблемы в черновик AS IS / TO BE, таблицы проблем и преимуществ, объекты системы и открытые вопросы.

- Папка: [01_llm_requirements](01_llm_requirements/)
- Подробнее: [01_llm_requirements/README.md](01_llm_requirements/README.md)
- Стек: Python, Ollama (Qwen 2.5 3B), OpenAI-совместимый API, Pydantic, JSON.

## 2. RAG-ассистент по вязанию спицами
Локальный RAG по справочникам вязания: chunking, embeddings bge-m3, косинусный поиск, генерация qwen2.5:3b с цитированием источников.

- Папка: [02_rag_kb](02_rag_kb/)
- Подробнее: [02_rag_kb/README.md](02_rag_kb/README.md)
- Стек: Python, Ollama (Qwen 2.5 3B, bge-m3), OpenAI-совместимый API, RAG.

## 3. N8N AI Triage — Webhook → Ollama → Routing
Low-code AI-пайплайн в N8N: приём обращения через Webhook, классификация локальной LLM, валидация JSON и маршрутизация в auto / manual_review с retry и fallback.

- Папка: [03_n8n_workflow](03_n8n_workflow/)
- Подробнее: [03_n8n_workflow/README.md](03_n8n_workflow/README.md)
- Стек: N8N, Ollama (Qwen 2.5 3B), Python, Node.js 22.

## Контакты
- GitHub: https://github.com/ElenaKuchkova
