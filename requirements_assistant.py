import json
import os
import re
from pathlib import Path
from typing import Any, List
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

load_dotenv()

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL"),
)
MODEL = os.getenv("LLM_MODEL")

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


class ProblemItem(BaseModel):
    problem: str
    where: str = ""
    impact: str = ""


class BenefitItem(BaseModel):
    change: str
    solves: str = ""
    effect: str = ""
    metric: str = ""


class AsIsToBeCard(BaseModel):
    as_is: str
    to_be: str
    current_problems: List[ProblemItem]
    target_benefits: List[BenefitItem]
    existing_objects: List[str]
    new_objects: List[str]
    open_questions: List[str]


def has_cjk(value: Any) -> bool:
    if isinstance(value, str):
        return bool(CJK_RE.search(value))
    if isinstance(value, list):
        return any(has_cjk(v) for v in value)
    if isinstance(value, dict):
        return any(has_cjk(v) for v in value.values())
    if isinstance(value, BaseModel):
        return has_cjk(value.model_dump())
    return False


def to_text(value: Any) -> str:
    if isinstance(value, str):
        return CJK_RE.sub("", value).strip()
    if isinstance(value, dict):
        parts = []
        for k, v in value.items():
            parts.append(f"{k}: {to_text(v)}")
        return "; ".join(parts).strip()
    if isinstance(value, list):
        return "; ".join(to_text(v) for v in value if to_text(v)).strip()
    return str(value).strip() if value is not None else ""


def to_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        # если модель положила один объект или словарь "Вход": "..."
        return [value]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def clean_str_list(items: List[Any]) -> List[str]:
    seen = set()
    result = []
    for item in items:
        text = to_text(item)
        key = text.lower()
        if key and key not in seen:
            seen.add(key)
            result.append(text)
    return result[:7]


def normalize_problem(item: Any) -> dict:
    if isinstance(item, dict):
        return {
            "problem": to_text(item.get("problem") or item.get("проблема") or item),
            "where": to_text(item.get("where") or item.get("где") or ""),
            "impact": to_text(item.get("impact") or item.get("влияние") or ""),
        }
    return {"problem": to_text(item), "where": "", "impact": ""}


def normalize_benefit(item: Any) -> dict:
    if isinstance(item, dict):
        return {
            "change": to_text(item.get("change") or item.get("изменение") or item),
            "solves": to_text(item.get("solves") or item.get("решает") or ""),
            "effect": to_text(item.get("effect") or item.get("эффект") or ""),
            "metric": to_text(item.get("metric") or item.get("метрика") or ""),
        }
    return {"change": to_text(item), "solves": "", "effect": "", "metric": ""}


def sanitize_data(raw: dict) -> dict:
    data = raw.copy()

    # Иногда модель кладёт всё в один ключ или в "Вход"
    if len(data) == 1 and "Вход" in data:
        data = data["Вход"] if isinstance(data["Вход"], dict) else {}

    data["as_is"] = to_text(data.get("as_is") or data.get("AS IS") or "")
    data["to_be"] = to_text(data.get("to_be") or data.get("TO BE") or "")

    problems = to_list(data.get("current_problems") or data.get("problems") or [])
    benefits = to_list(data.get("target_benefits") or data.get("benefits") or [])

    data["current_problems"] = [normalize_problem(x) for x in problems][:7]
    data["target_benefits"] = [normalize_benefit(x) for x in benefits][:7]

    data["existing_objects"] = clean_str_list(to_list(data.get("existing_objects") or []))
    data["new_objects"] = clean_str_list(to_list(data.get("new_objects") or []))
    data["open_questions"] = clean_str_list(to_list(data.get("open_questions") or []))

    return data


def parse_task(system_prompt: str, raw_task: str) -> AsIsToBeCard:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": raw_task},
    ]

    for attempt in range(3):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content

        try:
            data = json.loads(content)

            if has_cjk(data):
                raise ValueError("В ответе есть китайские иероглифы — перепиши только на русском.")

            data = sanitize_data(data)
            return AsIsToBeCard(**data)

        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            print(f"Попытка {attempt + 1}: {e}")
            messages.append({"role": "assistant", "content": content})
            messages.append({
                "role": "user",
                "content": f"Исправь JSON строго по шаблону из системного сообщения. Ошибка: {e}. Верни только JSON."
            })

    raise ValueError("Не удалось получить валидный JSON после 3 попыток")


if __name__ == "__main__":
    system_prompt = Path("prompt.txt").read_text(encoding="utf-8").strip()
    raw_task = Path("task.txt").read_text(encoding="utf-8").strip()

    if not raw_task:
        raise SystemExit("Файл task.txt пустой — добавьте описание проблемы.")

    card = parse_task(system_prompt, raw_task)
    print(card.model_dump_json(indent=2, ensure_ascii=False))
