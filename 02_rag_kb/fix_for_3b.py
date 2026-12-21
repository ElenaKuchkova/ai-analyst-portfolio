from pathlib import Path

p = Path("rag_assistant.py")
t = p.read_text(encoding="utf-8")

t = t.replace("CHUNK_SIZE = 2000", "CHUNK_SIZE = 800")
t = t.replace("CHUNK_OVERLAP = 100", "CHUNK_OVERLAP = 100")
t = t.replace("TOP_K = 5", "TOP_K = 3")

old_ctx = """    context_lines = []
    for item in top_chunks:
        context_lines.append(f"[{item['source']} | чанк {item['chunk']}]\\n{item['text']}")
    context = "\\n\\n".join(context_lines)"""

new_ctx = """    context_lines = []
    total_chars = 0
    MAX_CONTEXT_CHARS = 2500
    for item in top_chunks:
        piece = f"[{item['source']} | чанк {item['chunk']}]\\n{item['text']}"
        if total_chars + len(piece) > MAX_CONTEXT_CHARS and context_lines:
            break
        context_lines.append(piece)
        total_chars += len(piece)
    context = "\\n\\n".join(context_lines)"""

if old_ctx in t:
    t = t.replace(old_ctx, new_ctx)
    print("Контекст ограничен 2500 символами")
else:
    print("Блок context_lines не найден — проверьте файл")

p.write_text(t, encoding="utf-8")
print("Готово")
