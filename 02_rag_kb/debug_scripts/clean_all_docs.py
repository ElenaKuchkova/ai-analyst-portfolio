import re
import subprocess
from pathlib import Path

SPACED_CYR = re.compile(r"(?<![А-Яа-яЁё])(?:[А-Яа-яЁё]\s+){2,}[А-Яа-яЁё](?![А-Яа-яЁё])")
UC_RE = re.compile(r"\\uc0\\u(-?\d+)\s?")
U_RE = re.compile(r"\\u(-?\d+)\s?")


def fix_rtf_codes(s: str) -> str:
    s = UC_RE.sub(lambda m: chr(int(m.group(1)) % 65536), s)
    s = U_RE.sub(lambda m: chr(int(m.group(1)) % 65536), s)
    return s


for p in sorted(Path("docs").glob("*.txt")):
    raw = p.read_text(encoding="utf-8", errors="ignore")
    original_len = len(raw)
    text = raw

    is_rtf = "{\\rtf" in raw[:200] or "\\uc0\\u" in raw[:2000] or "\\pard" in raw[:2000]
    if is_rtf:
        try:
            text = subprocess.check_output(
                ["textutil", "-convert", "txt", "-stdout", str(p)],
                text=True,
                errors="ignore",
            )
        except Exception as e:
            print(f"[WARN] textutil failed for {p.name}: {e}; using regex fallback")
            text = fix_rtf_codes(raw)

    cleaned_lines = []
    for line in text.splitlines():
        st = line.strip()
        if st.startswith("cat << 'EOF'"):
            continue
        if st in ("EOF", "EOF}", "}"):
            continue
        cleaned_lines.append(line)
    text = "\n".join(cleaned_lines)

    text = SPACED_CYR.sub(lambda m: re.sub(r"\s+", "", m.group(0)), text)
    text = text.replace("спицы и крючок", "вязание спицами")

    text = text.strip() + "\n"
    p.write_text(text, encoding="utf-8")
    status = "RTF->TXT" if is_rtf else "TXT"
    print(f"{p.name}: {status}, {original_len} -> {len(text)} chars")
