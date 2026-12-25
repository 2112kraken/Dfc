"""Переход с http на https для сайта клуба: меняет одну настройку на хостинге и читает её обратно.

Журнал открытого репозитория видят все: номеров, логинов и ответов API в нём нет.
"""
import os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_hosting as hosting

SITE = "dobro.kiev.ua"


def hosts(token):
    acc = hosting.fetch(hosting.API + "hosting/account/list/", token)[1]
    rows = hosting.rows(acc) if hosting.good(acc) else []
    if len(rows) != 1:
        return []
    v = hosting.fetch(hosting.API + "hosting/virtual/list/", token, {"account_id": rows[0]["id"], "page": 1})[1]
    return [x for _, x in hosting.walk(v) if isinstance(x, dict) and x.get("domain") == SITE and x.get("name") in ("www", "", "@") and x.get("id")]


def main():
    token, want = os.environ.pop("HOSTING_TOKEN", "").strip(), os.environ.get("REDIRECT")
    if want not in ("to_https", "disabled"):
        return print("Неизвестное значение настройки") or 1
    found = hosts(token)
    if len(found) != 1:
        return print(f"Сайт {SITE} на хостинге не найден, ничего не изменено") or 1
    if found[0].get("https_redirect") == want:
        return print("Настройка уже такая, менять нечего") or 0
    a = hosting.fetch(hosting.API + "hosting/virtual/paramssite/set_http_redirect/", token, {"host_id": found[0]["id"], "https_redirect": want})[1]
    print("Хостинг принял настройку" if hosting.good(a) else "Хостинг не принял настройку")
    now = hosts(token)
    ok = len(now) == 1 and now[0].get("https_redirect") == want
    print("Прочитал обратно: настройка записана" if ok else "Прочитал обратно: настройка не изменилась")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        print("Остановился на неожиданном ответе. Подробности скрыты, журнал открыт всем")
        code = 1
    raise SystemExit(code)
