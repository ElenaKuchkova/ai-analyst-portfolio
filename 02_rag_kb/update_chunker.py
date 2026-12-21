from pathlib import Path
import re

p = Path("rag_assistant.py")
text = p.read_text(encoding="utf-8")

text = text.replace("CHUNK_SIZE = 400", "CHUNK_SIZE = 1200")
text = text.replace("CHUNK_OVERLAP = 80", "CHUNK_OVERLAP = 100")

start = text.index("def split_into_chunks")
end = text.index("def embed_texts")

new_func = '''def split_into_chunks(text: str) -> List[str]:
    text = text.strip()
    if not text:
        return []

    blocks = [b.strip() for b in re.split(r"\\n\\s*\\n", text) if b.strip()]
    chunks = []
    current = ""

    for b in blocks:
        if len(current) + len(b) + 2 <= CHUNK_SIZE:
            current = (current + "\\n\\n" + b).strip()
        else:
            if current:
                chunks.append(current)
            if len(b) <= CHUNK_SIZE:
                current = b
            else:
                start_i = 0
                while start_i < len(b):
                    chunks.append(b[start_i:start_i + CHUNK_SIZE])
                    start_i += CHUNK_SIZE - CHUNK_OVERLAP
                current = ""
    if current:
        chunks.append(current)
    return chunks


'''

p.write_text(text[:start] + new_func + text[end:], encoding="utf-8")
print("Готово: чанкер обновлён")
