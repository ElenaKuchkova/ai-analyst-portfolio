import json
import sys
import urllib.request
import urllib.error

payload = {
    "source": "support_chat",
    "user": "client_42",
    "text": sys.argv[1] if len(sys.argv) > 1 else
        "Не могу вернуть товар без чека, заказ 12345, оператор не отвечает уже второй день."
}

urls = [
    "http://localhost:5678/webhook/ai-triage",
    "http://localhost:5678/webhook-test/ai-triage",
]

for url in urls:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode("utf-8")
            print(f"URL: {url} -> HTTP {resp.status}")
            print(body)
            break
    except urllib.error.HTTPError as e:
        print(f"URL: {url} -> HTTP {e.code}")
        print(e.read().decode("utf-8", errors="ignore"))
    except Exception as e:
        print(f"URL: {url} -> ошибка: {e}")
