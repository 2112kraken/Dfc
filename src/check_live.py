"""Проверка выпущенного сайта снаружи: только открытые страницы, без токена и без отправки заявок."""
import hashlib, re, ssl, sys, time, urllib.request, urllib.error
from pathlib import Path

HOST = "dobro.kiev.ua"
FILES = Path(__file__).parent.parent / "site"
bad = 0


def get(url, data=None, insecure=False):
    ctx = ssl._create_unverified_context() if insecure else None
    req = urllib.request.Request(url, data, {"User-Agent": "Mozilla/5.0 site-check"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            return r.status, r.url, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, url, e.headers, e.read()
    except Exception as e:
        return 0, type(getattr(e, "reason", e)).__name__, {}, b""


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def hop(url):
    """Первый ответ, без перехода дальше: код и куда посылает."""
    try:
        with urllib.request.build_opener(Stay).open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 site-check"}), timeout=20) as r:
            return r.status, "", r.headers.get("Server", "")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location", ""), e.headers.get("Server", "")
    except Exception as e:
        return 0, type(e).__name__, ""


def say(name, ok, must=True):
    global bad
    bad += must and not ok
    print(f"{'ДА ' if ok else 'НЕТ'}  {name}")


for base in (f"http://{HOST}", f"http://www.{HOST}", f"https://{HOST}", f"https://www.{HOST}"):
    code, url, _, body = get(base + "/")
    say(f"{base} открывается, это наш сайт", code == 200 and b"Dobro Fight Club" in body, must=base == f"http://{HOST}")
    if not code:
        print("     причина:", url)

for path in ("/", "/en/", "/api/signup.php"):
    code, to, server = hop(f"http://{HOST}{path}")
    say(f"http://{HOST}{path} переводит на https", code in (301, 302, 307, 308) and to.startswith("https://"), must=False)
    print("     первый ответ:", code, to, server)

if "--redirect" in sys.argv:
    raise SystemExit

root = f"https://{HOST}"
same = total = closed = 0
for p in sorted(FILES.rglob("*")):
    rel = p.relative_to(FILES).as_posix()
    if not p.is_file() or rel.startswith("api/") or p.name == ".htaccess":
        continue
    total += 1
    code, _, h, body = get(f"{root}/{'' if rel == 'index.html' else rel}")
    # Хостинг сам дописывает в начало robots.txt свой список роботов
    ok = code == 200 and body.strip().endswith(p.read_bytes().strip()) if rel == "robots.txt" else code == 200 and hashlib.sha256(body).digest() == hashlib.sha256(p.read_bytes()).digest()
    same += ok
    closed += "noindex" in (h.get("X-Robots-Tag") or "")
    if not ok:
        print("     отличается:", rel, code)
    time.sleep(0.1)
say(f"файлы совпадают с репозиторием: {same} из {total}", same == total)
say(f"запрет для поисковиков в заголовках: {closed} из {total}", closed == total, must=False)
for page in ("", "en/", "privacy.html", "en/privacy.html"):
    say(f"запрет для поисковиков на странице /{page}", b"noindex" in get(f"{root}/{page}")[3])
code, _, _, body = get(f"{root}/net-takoy-stranicy")
say("несуществующий адрес отвечает 404", code == 404)
say("страница 404 наша", b"Dobro" in body or b"DOBRO" in body, must=False)
for x in ("api/config.php", "api/config.example.php", "api/data/errors.log", "api/lib/SMTP.php", ".htaccess", "api/lib/LICENSE-PHPMailer.txt"):
    say(f"/{x} снаружи закрыт", get(f"{root}/{x}")[0] in (403, 404), must=x != "api/lib/LICENSE-PHPMailer.txt")
code, _, _, body = get(f"{root}/api/signup.php")
say("обработчик формы работает на PHP, исходный код не виден", code in (400, 403, 405, 503) and b"<?php" not in body)
print("     код ответа без заявки:", code)
# Пустая заявка: данных в ней нет, отправлять нечего
code = get(f"https://{HOST}/api/signup.php", b"elapsed=9000")[0]
say("форма честно отвечает, что пока не работает" if code == 503 else "форма не принимает пустую заявку", code in (400, 403, 422, 503))
print("Ошибок:", bad)
raise SystemExit(bad > 0)
