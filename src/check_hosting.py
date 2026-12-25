"""Проверка: годится ли токен хостинга для выпуска сайта. Только чтение, ничего не меняет.

Журнал GitHub Actions открытого репозитория видят все, поэтому наружу идут только «да» и «нет»:
ни токена, ни логинов, ни адресов серверов, ни ответов API, даже при ошибке.
"""
import json, os, re, socket, ssl, urllib.parse, urllib.request

SITE = "dobro.kiev.ua"
API = "https://adm.tools/action/"


def say(question, ok):
    print(f"{'ДА ' if ok else 'НЕТ'}  {question}")
    return bool(ok)


def fetch(url, token=None, post=None, accept=None):
    """Код ответа и разобранный JSON. Текст ошибок никуда не выводим."""
    h = {"User-Agent": "site-deploy-check"}
    if token:
        h["Authorization"] = "Bearer " + token
    if accept:
        h["Accept"] = accept
    data = None if post is None else urllib.parse.urlencode(post).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, h), timeout=25) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    except Exception:
        return 0, None
    try:
        return code, json.loads(raw)
    except Exception:
        return code, None


def look(url):
    """Страница домена: код, конечный адрес и текст. Наружу текст не идёт."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
            return r.status, r.url, r.read(300000).decode("utf-8", "ignore").lower()
    except urllib.error.HTTPError as e:
        return e.code, url, e.read(300000).decode("utf-8", "ignore").lower()
    except Exception:
        return 0, "", ""


def good(j):
    return isinstance(j, dict) and bool(j.get("result")) and str(j.get("result")).lower() != "false"


def walk(x, key=""):
    """Все пары (имя поля, значение) из ответа любой вложенности."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k), v
            yield from walk(v, str(k))
    elif isinstance(x, list):
        for v in x:
            yield key, v
            yield from walk(v, key)


def rows(j):
    r = j.get("response") if isinstance(j, dict) else None
    if isinstance(r, dict) and "list" in r:
        r = r["list"]
    if isinstance(r, dict):
        r = list(r.values())
    return [v for v in r or [] if isinstance(v, dict)]


def mentions(j, name):
    return any(isinstance(v, str) and v.lower().rstrip(".") in (name, "www." + name) or k.lower() == name for k, v in walk(j))


def port(host, n):
    try:
        with socket.create_connection((host, n), timeout=8) as s:
            s.settimeout(8)
            return s, s.recv(300)
    except Exception:
        return None, b""


def ftps(host):
    try:
        with socket.create_connection((host, 21), timeout=8) as s:
            s.settimeout(8)
            s.recv(1000)
            s.sendall(b"AUTH TLS\r\n")
            return s.recv(300).startswith(b"234")
    except Exception:
        return False


def cert_ok(host):
    """Сертификат сервера FTP настоящий и выдан на это имя."""
    try:
        with socket.create_connection((host, 21), timeout=8) as s:
            s.settimeout(8)
            s.recv(1000)
            s.sendall(b"AUTH TLS\r\n")
            s.recv(300)
            with ssl.create_default_context().wrap_socket(s, server_hostname=host):
                return True
    except Exception:
        return False


def shape(v, f, w, login):
    """Как устроены ответы API: только «да» и «нет», без значений."""
    print("\nУстройство ответов")
    has = lambda rs, *names: bool(rs) and all(any(n in r for n in names) for r in rs)
    say("в списке сайтов есть записи", v)
    say("у сайта есть host_id", has(v, "host_id"))
    say("у сайта есть id", has(v, "id"))
    say("у сайта есть virtual_domain_id", has(v, "virtual_domain_id"))
    say("у сайта есть name", has(v, "name"))
    say("у сайта есть host", has(v, "host"))
    say("у сайта есть domain", has(v, "domain"))
    say("внутри сайта вложенный список", any(isinstance(x, (list, dict)) for r in v for x in r.values()))
    say("в списке FTP есть записи", f)
    say("у FTP есть id", has(f, "id"))
    say("у FTP есть ftp_id", has(f, "ftp_id"))
    say("у FTP есть login", has(f, "login"))
    say("у FTP есть homedir", has(f, "homedir"))
    homes = [str(r["homedir"]) for r in f if r.get("homedir")]
    say("папка FTP начинается с /home/", any(h.startswith("/home/") for h in homes))
    say("папка FTP начинается с /", any(h.startswith("/") for h in homes))
    say("папка FTP записана без / в начале", any(not h.startswith("/") for h in homes))
    names = [str(r.get("login", "")) for r in f]
    say("логин FTP начинается с логина хостинга и _", any(n.startswith(login + "_") for n in names))
    r = w.get("response") if isinstance(w, dict) else None
    flags = [x for k, x in walk(r) if k in ("active", "is_active", "enabled", "status")]
    say("в защите FTP есть признак включения", flags)
    say("ограничение FTP по адресам включено", any(str(x).lower() in ("1", "true", "on", "enabled") for x in flags))
    say("в защите FTP записаны адреса", any(isinstance(x, str) and re.fullmatch(r"[0-9.]+(/\d+)?", x) and x.count(".") == 3 for _, x in walk(r)))


def main():
    # Сценарий передаёт сюда один секрет, токен хостинга. Остальные секреты эта проверка не видит.
    token = os.environ.pop("HOSTING_TOKEN", "")
    print("Секрет")
    if not say("токен хостинга передан", token.strip()):
        return
    say("в значении нет лишних пробелов и переносов", token == token.strip())
    token = token.strip()
    if re.search(r"[^\x21-\x7e]", token):
        say("токен состоит из допустимых знаков", False)
        return

    print("\nТокен")
    code, acc = fetch(API + "hosting/account/list/", token)
    say("API хостинга отвечает", code)
    say("запрос не отклонён из-за прав или адреса", code not in (0, 401, 403))
    if not say("токен принят, список хостингов читается", good(acc)):
        c2, d2 = fetch(API + "dns/list/", token, {})
        say("токен принят для доменов", good(d2))
        return

    print("\nХостинг")
    accounts = rows(acc)
    say("хостинг-аккаунт есть", accounts)
    say("он один", len(accounts) == 1)
    ids = [a.get("id") or a.get("account_id") for a in accounts]
    ids = [i for i in ids if i]
    say("номер аккаунта читается", ids)
    logins = [str(a.get("login") or a.get("name") or "") for a in accounts]
    logins = [x for x in logins if re.fullmatch(r"[a-z0-9_-]{2,32}", x, re.I)]
    say("логин аккаунта читается", logins)
    found = readable = ftp = limits = folder = False
    vh, fl, al = [], [], {}
    for i in ids[:10]:
        for page in range(1, 16):
            _, v = fetch(API + "hosting/virtual/list/", token, {"account_id": i, "page": page})
            if not good(v):
                break
            readable = True
            found = found or mentions(v, SITE)
            folder = folder or any(re.search(r"root|dir|path", k, re.I) and v2 for k, v2 in walk(v))
            vh = vh or rows(v)
            if found or not rows(v):
                break
        a = fetch(API + "hosting/ftp/list/", token, {"account_id": i})[1]
        ftp, fl = ftp or good(a), fl or rows(a)
        b = fetch(API + "hosting/ftp/access_list/", token, {"account_id": i})[1]
        limits, al = limits or good(b), al or b
    say("список сайтов читается", readable)
    say(f"сайт {SITE} на хостинге создан", found)
    say("API называет папку сайта", folder)
    say("список пользователей FTP читается", ftp)
    say("список разрешённых адресов FTP читается", limits)

    print("\nПочта и домен")
    _, m = fetch(API + "mail/list/", token, {})
    say("почтовые домены читаются", good(m))
    say(f"почта на {SITE} подключена", good(m) and mentions(m, SITE))
    _, d = fetch(API + "dns/list/", token, {"domains_search_request": SITE})
    say("список доменов читается", good(d))
    say(f"домен {SITE} добавлен в аккаунт", good(d) and mentions(d, SITE))
    # Публичный справочник, без токена. Второе имя нужно, чтобы отличить «домена нет» от «справочник молчит».
    ask = lambda n, t: fetch(f"https://dns.google/resolve?name={n}&type={t}")[1] or {}
    vals = lambda n, t, code: [str(a.get("data", "")).lower().rstrip(".") for a in ask(n, t).get("Answer", []) if a.get("type") == code]
    say("справочник доменов отвечает", vals("example.com", "NS", 2))
    state = ask(SITE, "NS").get("Status")
    say(f"домен {SITE} виден в интернете", state == 0)
    say(f"справочник говорит, что имени {SITE} нет", state == 3)
    ns, ip = vals(SITE, "NS", 2), vals(SITE, "A", 1)
    say("серверы имён у домена есть", ns)
    say("это серверы имён Ukraine.com.ua", any("inhostedns." in x or "ukraine.com.ua" in x for x in ns))
    say("у домена есть адрес сайта", ip)
    mine = [x for l in logins[:10] for x in vals(f"{l.lower()}.ftp.tools", "A", 1)]
    say("это адрес вашего хостинга", set(ip) & set(mine))
    say("у домена есть почтовые записи", vals(SITE, "MX", 15))
    caa = vals(SITE, "CAA", 257)
    say("бесплатный сертификат домену не запрещён", state == 0 and (not caa or any("letsencrypt.org" in x for x in caa)))
    mx = " ".join(vals(SITE, "MX", 15))
    say("почтовые записи ведут в Ukraine.com.ua", re.search(r"ukraine\.com\.ua|adm\.tools|ukr-?mail|mail\.(com|net)\.ua|inhosted", mx))
    code, final, page = look(f"http://{SITE}/") if ip else (0, "", "")
    say("по адресу домена уже что-то открывается", 200 <= code < 400)
    if code:
        host = urllib.parse.urlparse(final).hostname or ""
        say("адрес остаётся на этом же домене", host.endswith(SITE))
        say("там упомянут хостинг Ukraine.com.ua", re.search(r"ukraine\.com\.ua|adm\.tools|hosting ukraine|хостинг укра", page))
        say("там сказано, что сайта ещё нет", re.search(r"парков|parked|parking|домен зар|domain is registered|не прив|не настро|не налашт|not configured|сайт не|скоро|coming soon|зареєстрован|зарегистрирован", page))
        say("там похоже на настоящий сайт", re.search(r"wp-content|<nav|<article|bitrix|/cart|корзин|кошик", page))

    print("\nКуда заливать")
    hosts = [f"{x}.ftp.tools".lower() for x in logins[:10]]
    say("сервер файлов находится", any(port(h, 21)[0] or port(h, 22)[0] for h in hosts))
    say("SSH отвечает", any(port(h, 22)[1].startswith(b"SSH-") for h in hosts))
    say("FTP отвечает", any(port(h, 21)[1].startswith(b"220") for h in hosts))
    say("FTP умеет шифрование", any(ftps(h) for h in hosts))
    say("сертификат FTP настоящий", any(cert_ok(h) for h in hosts))
    shape(vh, fl, al, (logins or [""])[0])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Без подробностей: в тексте ошибки могли бы оказаться данные аккаунта
        print("Проверка остановилась на неожиданном ответе. Подробности скрыты, журнал открыт всем.")
        raise SystemExit(1) from None
