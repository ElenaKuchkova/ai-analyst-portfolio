import re
import subprocess
from pathlib import Path

def cleanup_file(p: Path):
    raw = p.read_text(encoding="utf-8", errors="ignore")
    text = raw

    # Если это RTF — конвертируем через встроенный macOS textutil
    if "{\\rtf" in raw[:500] or "\\uc0\\u" in raw:
        try:
            text = subprocess.check_output(
                ["textutil", "-convert", "txt", "-stdout", str(p)],
                text=True,
                errors="ignore",
            )
        except Exception as e:
            print(f"textutil не сработал для {p.name}: {e}")
            # fallback: декодируем \uc0\uN и \uN вручную
            text = re.sub(
                r"\\uc0\\u(-?\d+)\s?",
                lambda m: chr(int(m.group(1)) % 65536),
                raw,
            )
            text = re.sub(
                r"\\u(-?\d+)\s?",
                lambda m: chr(int(m.group(1)) % 65536),
                text,
            )

    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("cat << 'EOF'"):
            continue
        if s in ("EOF", "EOF}"):
            continue
        lines.append(line)

    cleaned = "\n".join(lines).strip() + "\n"
    p.write_text(cleaned, encoding="utf-8")
    print(f"{p.name}: {len(raw)} -> {len(cleaned)} символов")

for p in sorted(Path("docs").glob("*.txt")):
    cleanup_file(p)
