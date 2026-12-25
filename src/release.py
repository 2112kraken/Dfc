"""Выпуск сайта на хостинг Ukraine.com.ua через токен API.

Создаёт временного пользователя FTP только для папки сайта, загружает файлы
по шифрованному FTP и удаляет этого пользователя, даже если загрузка сорвалась.
Журнал открытого репозитория видят все: логинов, паролей, адресов и ответов API в нём нет.

  python3 src/release.py            выпустить
  python3 src/release.py --cleanup  удалить временных пользователей, если они остались
"""
import ftplib, io, json, os, re, secrets, ssl, string, sys, time, traceback, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_hosting as hosting

SITE = "dobro.kiev.ua"
FILES = Path(__file__).parent.parent / "site"
MARK = "dfc"
# Имена созданных пользователей: по этому списку их удалит и отдельный шаг, если загрузку оборвут
STATE = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "dfc-release-users"
WAIT = 15  # пауза между попытками, секунд
TRIES = 4
RETRIES, PAUSE = 6, 5  # повторы на один файл и шаг ожидания, секунд

# Других действий этот сценарий сделать не может, хотя токен умеет больше
ALLOWED = {
    "hosting/account/list", "hosting/virtual/list", "hosting/virtual/add_site",
    "hosting/ftp/list", "hosting/ftp/add_account", "hosting/ftp/delete_account",
}


class Stop(Exception):
    """Понятная причина остановки, без данных аккаунта."""


AT = []  # какой файл загружается
ANSWERS = []  # ответы на изменения: в журнал они идут только шифром и только если при запуске дан сертификат


def api(action, token, **params):
    if action not in ALLOWED:
        raise Stop("действие не разрешено этому сценарию")
    post = None if action == "hosting/account/list" else params
    code, answer = hosting.fetch(f"{hosting.API}{action}/", token, post)
    if action.rsplit("/", 1)[-1] in ("add_site", "add_account", "delete_account"):
        text = json.dumps([action, code, answer], ensure_ascii=False)
        ANSWERS.append(text.replace(str(params.get("password") or "\0"), "***")[:3000])
    return answer


def show_answers():
    cert = os.environ.get("CERT", "").strip()
    if cert and ANSWERS:
        import list_domains
        print(list_domains.seal(zlib.compress(json.dumps(ANSWERS, ensure_ascii=False).encode()), cert))


def account(token):
    a = api("hosting/account/list", token)
    if not hosting.good(a):
        raise Stop("хостинг не принял токен из секрета UKRAINE_COM_UA")
    rows = hosting.rows(a)
    if len(rows) != 1:
        raise Stop("хостинг-аккаунт должен быть ровно один, иначе неясно, куда выпускать")
    i = rows[0].get("id") or rows[0].get("account_id")
    login = str(rows[0].get("login") or rows[0].get("name") or "")
    if not i or not re.fullmatch(r"[a-z0-9_-]{2,32}", login, re.I):
        raise Stop("не удалось прочитать хостинг-аккаунт")
    return i, login


def has_site(token, acc):
    for page in range(1, 16):
        v = api("hosting/virtual/list", token, account_id=acc, page=page)
        if not hosting.good(v):
            raise Stop("список сайтов не читается")
        if hosting.mentions(v, SITE):
            return True
        if not hosting.rows(v):
            return False
    return False


def users(token, acc):
    a = api("hosting/ftp/list", token, account_id=acc)
    if not hosting.good(a):
        raise Stop("список пользователей FTP не читается")
    return hosting.rows(a)


def cleanup(token, acc):
    """Удаляет только пользователей, которых создал этот запуск."""
    made = set(STATE.read_text().split()) if STATE.exists() else set()
    is_mine = lambda u: str(u.get("login", "")).rsplit("_", 1)[-1] in made
    mine = [u for u in users(token, acc) if is_mine(u)] if made else []
    for u in mine:
        api("hosting/ftp/delete_account", token, ftp_id=u["ftp_id"])
    if mine and any(is_mine(u) for u in users(token, acc)):
        raise Stop(f"временный пользователь FTP не удалился. Удалите его в панели: логин заканчивается на {', '.join(sorted(made))}")
    return len(mine)


def ensure_site(token, acc, create):
    if has_site(token, acc):
        return print(f"Сайт {SITE} на хостинге есть")
    if not create:
        raise Stop(f"сайта {SITE} на хостинге нет. Создайте его в панели или отметьте «Создать сайт» при запуске")
    if not hosting.good(api("hosting/virtual/add_site", token, account_id=acc, name=SITE)):
        raise Stop(f"хостинг не создал сайт {SITE}. Проверьте, что домен добавлен в аккаунт")
    for _ in range(TRIES):
        if has_site(token, acc):
            return print(f"Сайт {SITE} создан")
        time.sleep(WAIT)
    raise Stop("сайт ещё создаётся. Запустите выпуск ещё раз через несколько минут")


class Quiet(ssl.SSLSocket):
    """Сервер может закрыть канал раньше нас. Целость файла проверяется по размеру и ответу сервера."""

    def unwrap(self):
        try:
            return super().unwrap()
        except (ssl.SSLError, OSError):
            return None


def tls():
    c = ssl.create_default_context()
    c.maximum_version = ssl.TLSVersion.TLSv1_2  # в 1.3 общий сеанс для команд и файлов работает не везде
    c.sslsocket_class = Quiet
    return c


class FTPS(ftplib.FTP_TLS):
    """Файлы идут в том же защищённом сеансе, что и команды: многие серверы требуют этого."""

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size


def server(login):
    return f"{login.lower()}.ftp.tools", 21


def password():
    abc = string.ascii_letters + string.digits
    while True:
        p = "".join(secrets.choice(abc) for _ in range(24))
        if re.search("[a-z]", p) and re.search("[A-Z]", p) and re.search("[0-9]", p):
            return p


def connect(login, user, pw):
    host, port = server(login)
    f = FTPS(context=tls(), timeout=30)
    f.connect(host, port)
    f.login(user, pw)  # сначала шифрование, потом пароль
    f.prot_p()
    return f


def right_folder(f):
    """Папка сайта, и только она. Чужая или общая папка сюда не подходит."""
    try:
        seen = {n.rstrip("/").rsplit("/", 1)[-1] for n in f.nlst()}
    except ftplib.error_perm:
        seen = set()
    if any(re.fullmatch(r"(?!\.)[\w-]+(\.[\w-]+)*\.[a-z]{2,}", n, re.I) for n in seen):
        return False  # видны папки сайтов: доступ шире, чем нужно
    try:
        here = f.pwd()
        f.cwd("www")
        f.cwd(here)
        return True
    except ftplib.all_errors:
        return False


def complaint(answer, word):
    """Хостинг недоволен именно этим параметром."""
    return isinstance(answer, dict) and f"«{word}»" in json.dumps(answer.get("messages"), ensure_ascii=False)


def open_access(token, acc, login):
    """Временный пользователь. Как API ждёт логин и путь к папке, в открытом виде не описано, поэтому пробуем по очереди
    и загружаем, только если внутри видна папка www этого сайта."""
    refused = True
    taken = {str(u.get("login", "")).rsplit("_", 1)[-1] for u in users(token, acc)}
    for full, size in ((False, 8), (True, 8), (False, 6), (True, 6), (False, 12)):
        for home in (f"/{SITE}", f"/home/{login}/{SITE}", SITE):
            name, pw = MARK + "".join(secrets.choice(string.ascii_lowercase) for _ in range(size - len(MARK))), password()
            if name in taken:
                continue
            with STATE.open("a") as f:
                f.write(name + "\n")
            answer = api("hosting/ftp/add_account", token, account_id=acc, login=f"{login}_{name}" if full else name,
                         password=pw, homedir=home, is_readonly=0)
            if complaint(answer, "login"):
                break  # дело не в папке, пробуем другой вид логина
            if not hosting.good(answer):
                continue
            refused = False
            f, again = enter(token, acc, login, name, pw)
            if f:
                return f, again
            cleanup(token, acc)
    if refused:
        raise Stop("хостинг не дал создать временного пользователя FTP")
    raise Stop("войти в папку сайта не удалось. Проверьте в панели, не ограничен ли FTP по адресам. Файлы не загружались")


def enter(token, acc, login, name, pw):
    user = next((str(u.get("login_full") or u["login"]) for u in users(token, acc) if str(u.get("login", "")).endswith(name)), None)
    for _ in range(TRIES if user else 0):
        try:
            f = connect(login, user, pw)
        except ssl.SSLError:
            raise Stop("сертификат сервера FTP не прошёл проверку, пароль не отправлен")
        except ftplib.all_errors:
            time.sleep(WAIT)  # новый пользователь начинает работать не сразу
            continue
        if right_folder(f):
            return f, lambda: connect(login, user, pw)
        f.close()
        break
    return None, None


def empty_enough(f):
    """Чужие файлы не перезаписываем: в папке должен лежать наш прошлый выпуск, заглушка хостинга или ничего."""
    try:
        seen = {n.rstrip("/").rsplit("/", 1)[-1] for n in f.nlst("www")} - {".", ".."}
    except ftplib.error_perm:
        seen = set()  # так некоторые серверы отвечают на пустую папку
    ANSWERS.append("www: " + ", ".join(sorted(seen)[:60]))
    if ".htaccess" in seen:  # наш файл слово в слово: значит, прошлую загрузку оборвали на середине
        got = io.BytesIO()
        f.retrbinary("RETR www/.htaccess", got.write)
        if got.getvalue() == (FILES / ".htaccess").read_bytes():
            return True
    return {"assets", "api"} <= seen or not seen - {"index.html", "index.htm", "cgi-bin", ".htaccess", ".well-known"}


def order(p):
    """Сначала запреты, потом остальное, страницы в конце."""
    return (p.name != ".htaccess", p.suffix == ".html", str(p))


def put(f, dst, data, private):
    # Во временное имя, потом замена: посетитель не увидит половину файла
    f.storbinary(f"STOR {dst}.new", io.BytesIO(data))
    f.voidcmd("TYPE I")
    if f.size(dst + ".new") != len(data):
        raise EOFError
    if private:
        try:
            f.sendcmd(f"SITE CHMOD 640 {dst}.new")
        except ftplib.error_perm:
            print("::warning::Права на файл настроек не сузились, снаружи он закрыт правилом сервера")
    f.rename(dst + ".new", dst)


def upload(f, again):
    root = f.pwd().rstrip("/") + "/www"
    files = sorted((p for p in FILES.rglob("*") if p.is_file()), key=order)
    files = [p for p in files if not (p.parent.name == "data" and p.name != ".htaccess")]  # журнал формы живёт на сервере
    done = {""}
    for p in files:
        rel = p.relative_to(FILES)
        AT[:] = [rel.as_posix()]
        for n in range(RETRIES + 1):
            try:
                if f is None:
                    f = again()
                for d in reversed(rel.parents):
                    d = "" if str(d) == "." else d.as_posix()
                    if d not in done:
                        try:
                            f.mkd(f"{root}/{d}")
                        except ftplib.error_perm:
                            pass  # папка уже есть
                        done.add(d)
                put(f, f"{root}/{rel.as_posix()}", p.read_bytes(), rel.name == "config.php")
                break
            except ftplib.all_errors:
                if n == RETRIES:
                    raise
                # Хостинг ограничивает частые соединения: ждём и заходим заново
                if f is not None:
                    f.close()
                f = None
                time.sleep(PAUSE * (n + 1))
    if f is not None:
        f.close()
    print(f"Загружено файлов: {len(files)}")


def main():
    token = os.environ.pop("HOSTING_TOKEN", "").strip()
    if not token:
        raise Stop("не вписан секрет UKRAINE_COM_UA")
    acc, login = account(token)
    if "--cleanup" in sys.argv:
        n = cleanup(token, acc)
        return print("Временный доступ удалён" if n else "Временного доступа не осталось")
    if not (FILES / "api/config.php").is_file():
        print("::warning::Почта и Telegram не настроены: форма на сайте ответит, что временно не работает")
    cleanup(token, acc)
    ensure_site(token, acc, os.environ.get("CREATE_SITE") == "true")
    try:
        f, again = open_access(token, acc, login)
        print("Временный доступ к папке сайта создан")
        try:
            if not empty_enough(f):
                raise Stop("в папке сайта уже лежат другие файлы. Они не тронуты, посмотрите, что это")
            upload(f, again)
        finally:
            f.close()
    finally:
        cleanup(token, acc)
        print("Временный доступ удалён")


if __name__ == "__main__":
    try:
        main()
        show_answers()
    except Stop as e:
        print(f"::error::Выпуск остановлен: {e}")
        show_answers()
        raise SystemExit(1) from None
    except Exception:
        ANSWERS.append(f"{AT} " + traceback.format_exc()[-2500:])
        show_answers()
        # Без подробностей: в тексте ошибки могли бы оказаться данные аккаунта
        print("::error::Выпуск остановился на неожиданном ответе. Подробности скрыты, журнал открыт всем")
        raise SystemExit(1) from None
