import re
import subprocess
from pathlib import Path

SPACED_CYR = re.compile(r"(?<![А-Яа-яЁё])(?:[А-Яа-яЁё]\s+){2,}[А-Яа-яЁё](?![А-Яа-яЁё])")

def fallback_decode(raw: str) -> str:
    raw = re.sub(r"\\uc0\\u(-?\d+)\s?", lambda m: chr(int(m.group(1)) % 65536), raw)
    raw = re.sub(r"\\u(-?\d+)\s?", lambda m: chr(int(m.group(1)) % 65536), raw)
    raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", raw)
    raw = raw.replace("{", "").replace("}", "")
    return raw

for p in sorted(Path("docs").glob("*.txt")):
    raw = p.read_text(encoding="utf-8", errors="ignore")
    if not raw.lstrip().startswith("{\\rtf"):
        continue

    res = subprocess.run(
        ["textutil", "-format", "rtf", "-convert", "txt", "-stdout", str(p)],
        capture_output=True,
        text=True,
        errors="ignore",
    )
    text = res.stdout
    if not text.strip() or "\\rtf" in text[:200]:
        print(f"[WARN] textutil failed for {p.name}, fallback regex")
        text = fallback_decode(raw)

    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("cat << 'EOF'"):
            continue
        if s in ("EOF", "EOF}", "}"):
            continue
        lines.append(line)
    text = "\n".join(lines)

    text = SPACED_CYR.sub(lambda m: re.sub(r"\s+", "", m.group(0)), text)
    text = text.replace("спицы и крючок", "вязание спицами")

    p.write_text(text.strip() + "\n", encoding="utf-8")
    print(f"converted: {p.name} ({len(raw)} -> {len(text)} chars)")
