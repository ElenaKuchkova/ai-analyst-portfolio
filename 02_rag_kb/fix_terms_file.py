import re
import subprocess
from pathlib import Path

p = Path("docs/01_terms_ru_en.txt")
raw = p.read_text(encoding="utf-8", errors="ignore")

# 1. Конвертируем RTF -> обычный текст через встроенный macOS textutil
try:
    text = subprocess.check_output(
        ["textutil", "-convert", "txt", "-stdout", str(p)],
        text=True,
        errors="ignore",
    )
except Exception as e:
    print("textutil не сработал, делаю fallback:", e)
    text = re.sub(r"\\uc0\\u(-?\d+)\s?", lambda m: chr(int(m.group(1)) % 65536), raw)

# 2. Убираем мусор от команд терминала
lines = []
for line in text.splitlines():
    s = line.strip()
    if s.startswith("cat << 'EOF'"):
        continue
    if s in ("EOF", "EOF}"):
        continue
    if s == "}":
        continue
    lines.append(line)
text = "\n".join(lines)

# 3. Убираем разрядку из одиночных букв: "п о п е р е м е н н о" -> "попеременно"
text = re.sub(
    r"(?<![А-Яа-яЁё])(?:[А-Яа-яЁё] ){2,}[А-Яа-яЁё](?![А-Яа-яЁё])",
    lambda m: m.group(0).replace(" ", ""),
    text,
)

# 4. Убираем упоминание крючка из шапки
text = text.replace("спицы и крючок", "вязание спицами")

p.write_text(text.strip() + "\n", encoding="utf-8")
print("Готово: docs/01_terms_ru_en.txt очищен и перезаписан")
