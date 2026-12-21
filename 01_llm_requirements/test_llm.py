import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL"),
)

response = client.chat.completions.create(
    model=os.getenv("LLM_MODEL"),
    messages=[
        {"role": "system", "content": "Ты бизнес-аналитик. Отвечай кратко."},
        {"role": "user", "content": "Сформулируй 1 критерий приёмки для кнопки 'Оформить возврат'."},
    ],
    temperature=0.2,
)

print(response.choices[0].message.content)
