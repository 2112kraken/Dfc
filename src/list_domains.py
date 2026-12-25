"""Список доменов аккаунта, зашифрованный для того, кто запустил действие. Только чтение.

Журнал открытого репозитория видят все, поэтому названия в открытом виде не печатаются.
Шифр одной длины при любом числе доменов. Открыть его может только владелец закрытого ключа.
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_hosting as hosting

SIZE = 16384
NAME = re.compile(r"[\w-]+(\.[\w-]+)+", re.U)


def domains(token):
    found, seen = [], set()
    for page in range(1, 41):
        a = hosting.fetch(hosting.API + "dns/list/", token, {"page": page, "p": page})[1]
        if not hosting.good(a):
            break
        r = a.get("response")
        items = r.get("list", r) if isinstance(r, dict) else r
        pairs = items.items() if isinstance(items, dict) else enumerate(items or [])
        new = 0
        for key, v in pairs:
            v = v if isinstance(v, dict) else {"name": v}
            name = next((str(x) for x in (v.get("name"), v.get("domain"), v.get("domain_name"), key) if x and NAME.fullmatch(str(x))), None)
            if not name or name in seen:
                continue
            until = next((str(x)[:10] for k, x in v.items() if re.search("valid|expir", k) and re.match(r"\d{4}-\d\d-\d\d", str(x))), "")
            seen.add(name)
            found.append([name, until])
            new += 1
        if not new:
            break
    return found


def main():
    token, cert = os.environ.pop("HOSTING_TOKEN", "").strip(), os.environ.get("CERT", "")
    data = json.dumps(domains(token), ensure_ascii=False).encode()
    if len(data) > SIZE:
        raise ValueError
    with tempfile.NamedTemporaryFile("w", suffix=".pem") as f:
        f.write("-----BEGIN CERTIFICATE-----\n" + cert + "\n-----END CERTIFICATE-----\n")
        f.flush()
        out = subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "PEM", f.name],
                             input=data.ljust(SIZE), capture_output=True, check=True).stdout.decode()
    print(out)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Список не получен. Подробности скрыты, журнал открыт всем.")
        raise SystemExit(1) from None
