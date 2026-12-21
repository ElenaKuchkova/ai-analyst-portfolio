import json
import math
import os
import re
import time
from pathlib import Path
from typing import List, Dict, Any
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY", "ollama"),
    base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
)
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:3b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")

DOCS_DIR = Path("docs")
INDEX_PATH = Path("index.json")
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
TOP_K = 3
MAX_CONTEXT_CHARS = 1500
EMBED_BATCH_SIZE = 8
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def clean_text(text: str) -> str:
    return CJK_RE.sub("", text).strip()


def split_into_chunks(text: str) -> List[str]:
    text = text.strip()
    if not text:
        return []
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    chunks = []
    current = ""
    for p in paragraphs:
        if len(current) + len(p) + 1 <= CHUNK_SIZE:
            current = (current + "\n" + p).strip()
        else:
            if current:
                chunks.append(current)
            current = p
    if current:
        chunks.append(current)
    return chunks


def embed_texts(texts: List[str]) -> List[List[float]]:
    all_embeddings = []
    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i:i + EMBED_BATCH_SIZE]
        for attempt in range(3):
            try:
                response = client.embeddings.create(model=EMBED_MODEL, input=batch)
                all_embeddings.extend([item.embedding for item in response.data])
                break
            except Exception as e:
                print(f"Ошибка эмбеддинга, попытка {attempt + 1}: {e}")
                time.sleep(2)
                if attempt == 2:
                    raise
        time.sleep(0.1)
    return all_embeddings


def cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def build_index():
    chunks_meta: List[Dict[str, Any]] = []
    for path in sorted(DOCS_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        for i, chunk in enumerate(split_into_chunks(text), start=1):
            chunks_meta.append({
                "id": f"{path.name}#{i}",
                "source": path.name,
                "chunk": i,
                "text": f"[{path.name}]\n{chunk}",
            })
    if not chunks_meta:
        raise SystemExit("Нет документов в docs/")
    print(f"Нарезано чанков: {len(chunks_meta)}. Считаю эмбеддинги...")
    embeddings = embed_texts([c["text"] for c in chunks_meta])
    for c, emb in zip(chunks_meta, embeddings):
        c["embedding"] = emb
    INDEX_PATH.write_text(json.dumps(chunks_meta, ensure_ascii=False), encoding="utf-8")
    print(f"Индекс собран: {len(chunks_meta)} чанков.")


def load_index() -> List[Dict[str, Any]]:
    if not INDEX_PATH.exists():
        build_index()
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))


def retrieve(question: str, index: List[Dict[str, Any]], k: int = TOP_K) -> List[Dict[str, Any]]:
    q_emb = embed_texts([question])[0]
    scored = []
    for item in index:
        score = cosine_similarity(q_emb, item["embedding"])
        scored.append((score, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:k]]


def answer_question(question: str) -> Dict[str, Any]:
    index = load_index()
    top_chunks = retrieve(question, index)
    q_emb = embed_texts([question])[0]

    context_lines = []
    total_chars = 0
    for item in top_chunks:
        piece = f"[{item['source']} | чанк {item['chunk']}]\n{item['text']}"
        if total_chars + len(piece) > MAX_CONTEXT_CHARS and context_lines:
            break
        context_lines.append(piece)
        total_chars += len(piece)
    context = "\n\n".join(context_lines)

    system_prompt = (
        "Ты — ассистент по вязанию спицами. Отвечай ТОЛЬКО по предоставленному контексту.\n"
        "Если в контексте есть ответ — дай его кратко, не повторяя вопрос, и укажи источник [файл | чанк N].\n"
        "Если ответа в контексте нет — напиши ровно: 'В предоставленных документах нет ответа на этот вопрос.'\n"
        "Не придумывай факты. Пиши на русском."
    )

    user_prompt = f"Контекст:\n{context}\n\nВопрос: {question}"

    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )

    answer = clean_text(response.choices[0].message.content)
    return {
        "question": question,
        "answer": answer,
        "sources": [
            {
                "source": c["source"],
                "chunk": c["chunk"],
                "score": round(cosine_similarity(q_emb, c["embedding"]), 3),
            }
            for c in top_chunks
        ],
    }


if __name__ == "__main__":
    if not INDEX_PATH.exists():
        build_index()
    print("RAG-ассистент готов. Введите вопрос (пустая строка — выход).\n")
    while True:
        q = input("Вопрос: ").strip()
        if not q:
            break
        result = answer_question(q)
        print("\nОтвет:", result["answer"])
        print("Источники (топ-3):")
        for s in result["sources"]:
            print(f"  - {s['source']} (чанк {s['chunk']}, близость {s['score']})")
        print("-" * 60)
