"""Выпуск через токен: ненастоящие API хостинга и сервер FTP на этом компьютере, наружу ничего не уходит.

  pip install pyftpdlib pyopenssl && python3 tests/release.py
"""
import contextlib, io, logging, os, shutil, ssl, subprocess, sys, tempfile, threading
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))
import release as r
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.handlers import TLS_FTPHandler
from pyftpdlib.servers import ThreadedFTPServer

logging.disable(logging.CRITICAL)
tmp = Path(tempfile.mkdtemp())
TOKEN, LOGIN, ACC = "tok_SECRETVALUE_123", "secretlogin", 99123
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
                "-addext", "subjectAltName=DNS:localhost", "-keyout", tmp / "k.pem", "-out", tmp / "c.pem"],
               check=True, capture_output=True)
(tmp / "all.pem").write_bytes((tmp / "k.pem").read_bytes() + (tmp / "c.pem").read_bytes())

files = tmp / "site"
shutil.copytree(ROOT / "site", files)
(files / "api/config.php").write_text("<?php return ['pass' => 'SMTPSECRET'];\n")
(files / "api/data/errors.log").write_text("local")

auth = DummyAuthorizer()


class H(TLS_FTPHandler):
    certfile, authorizer = str(tmp / "all.pem"), auth
    tls_control_required = tls_data_required = True


srv = ThreadedFTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, kwargs={"timeout": 0.1}, daemon=True).start()
PORT = srv.address[1]


class Host:
    """Поддельный хостинг. mode: какой вид пути к папке понимает API."""

    def __init__(self, mode, sites=(r.SITE,), refuse=False, blocked=False, keep=False, full=True):
        self.home = Path(tempfile.mkdtemp(dir=tmp))
        self.mode, self.sites, self.refuse, self.blocked, self.keep = mode, set(), refuse, blocked, keep
        self.full, self.size = full, 8
        self.users, self.calls, self.n = {7: {"ftp_id": 7, "login": LOGIN, "homedir": ""}}, [], 100
        for s in sites:
            self.add(s)

    def add(self, s):
        (self.home / s / "www").mkdir(parents=True)
        self.sites.add(s)

    def fetch(self, url, token=None, post=None, accept=None):
        a = url.split("/action/")[1].strip("/")
        assert token == TOKEN
        self.calls.append(a)
        ok = lambda x: (200, {"result": True, "response": x})
        no = (200, {"result": False, "messages": [LOGIN]})
        if a == "hosting/account/list":
            return ok({"list": [{"id": ACC, "login": LOGIN}]})
        if a == "hosting/virtual/list":
            return ok({"list": {str(i): {"name": s} for i, s in enumerate(self.sites)} if post["page"] == 1 else {}})
        if a == "hosting/virtual/add_site":
            self.add(post["name"])
            return ok({})
        if a == "hosting/ftp/list":
            return ok({"list": list(self.users.values())})
        if a == "hosting/ftp/add_account":
            if self.refuse:
                return no
            pre = LOGIN + "_"
            if post["login"].startswith(pre) != self.full or len(post["login"].removeprefix(pre)) > self.size:
                return 422, {"result": False, "response": [], "messages": {"error": ["Параметр «login» указан неверно"]}}
            short = post["login"].removeprefix(pre)
            h = post["homedir"]
            want = {"abs": f"/home/{LOGIN}/{r.SITE}", "root": f"/{r.SITE}", "rel": r.SITE}.get(self.mode)
            d = self.home if self.mode == "ignored" else self.home / r.SITE if h == want else self.home / "made" / h.strip("/")
            d.mkdir(parents=True, exist_ok=True)
            self.n += 1
            u = pre + short
            self.users[self.n] = {"ftp_id": self.n, "login": short, "login_full": u, "homedir": h}
            auth.add_user(u, "other" if self.blocked else post["password"], str(d), perm="elradfmwMT")
            return ok({})
        if a == "hosting/ftp/delete_account":
            assert post["ftp_id"] != 7, "удаляет чужого пользователя"
            if not self.keep:
                auth.remove_user(self.users.pop(post["ftp_id"])["login_full"])
            return ok({})
        raise AssertionError("неожиданное действие " + a)


def run(h, create=False, trust=True, args=(), left=(7,)):
    r.hosting.fetch, r.server, r.FILES, r.WAIT = h.fetch, lambda _: ("localhost", PORT), files, 0
    r.PAUSE = 0
    os.environ.update(HOSTING_TOKEN=TOKEN, CREATE_SITE=str(create).lower())
    os.environ.pop("SSL_CERT_FILE", None)
    if trust:
        os.environ["SSL_CERT_FILE"] = str(tmp / "c.pem")
    sys.argv = ["release.py", *args]
    r.STATE = tmp / "state"
    r.STATE.write_text("dfcabcde\n" if args else "")
    out, err = io.StringIO(), ""
    with contextlib.redirect_stdout(out):
        try:
            r.main()
        except r.Stop as e:
            err = str(e)
    text = out.getvalue() + err
    for s in (TOKEN, LOGIN, str(ACC), "SMTPSECRET"):
        assert s not in text, "секрет в журнале"
    if not h.keep:
        assert list(h.users) == list(left), "остался временный пользователь"
    auth.user_table.clear()
    return err


bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", name)


def same(h):
    www = h.home / r.SITE / "www"
    a = {p.relative_to(files) for p in files.rglob("*") if p.is_file()} - {Path("api/data/errors.log")}
    b = {p.relative_to(www) for p in www.rglob("*") if p.is_file()}
    return a == b and all((files / p).read_bytes() == (www / p).read_bytes() for p in a)


for m in ("abs", "root", "rel"):
    h = Host(m)
    check(f"путь вида {m}: всё загружено, доступ удалён", run(h) == "" and same(h))
h = Host("abs", full=False)
h.size = 6
check("короткий вид логина: всё загружено", run(h) == "" and same(h))
h = Host("abs")
www = h.home / r.SITE / "www"
first = run(h)
(www / "api/data/errors.log").write_text("server")
(www / "old.txt").write_text("x")
check("повторный выпуск проходит", first == "" and run(h) == "")
check("журнал формы и чужие файлы на месте", (www / "api/data/errors.log").read_text() == "server" and (www / "old.txt").exists())
h = Host("abs", sites=(), )
check("сайта нет, галочки нет: остановка", "на хостинге нет" in run(h) and "hosting/ftp/add_account" not in h.calls)
check("сайта нет, галочка есть: создан и загружен", run(h, create=True) == "" and same(h))
h = Host("ignored", sites=(r.SITE, "another.com"))
check("доступ шире одного сайта: ничего не загружено", "не удалось" in run(h) and not any((h.home / r.SITE / "www").iterdir()))
h = Host("abs")
(h.home / r.SITE / "www/wp-config.php").write_text("чужое")
check("в папке чужие файлы: не тронуты", "другие файлы" in run(h) and [p.name for p in (h.home / r.SITE / "www").iterdir()] == ["wp-config.php"])
real, left = r.FTPS.ntransfercmd, [0]


def flaky(self, cmd, rest=None):
    left[0] += cmd.startswith("STOR")
    if cmd.startswith("STOR") and left[0] % 7 == 0:
        raise ConnectionRefusedError
    return real(self, cmd, rest)


h, r.FTPS.ntransfercmd = Host("abs"), flaky
check("хостинг обрывает соединения: всё равно всё загружено", run(h) == "" and same(h) and left[0] > 60)
r.FTPS.ntransfercmd = real
h = Host("abs")
(h.home / r.SITE / "www/api").mkdir()
shutil.copy(files / ".htaccess", h.home / r.SITE / "www/.htaccess")
check("оборванная загрузка продолжается", run(h) == "" and same(h))
h = Host("abs")
(h.home / r.SITE / "www/index.html").write_text("заглушка")
check("заглушка хостинга заменяется", run(h) == "" and same(h))
h = Host("abs")
(files / "api/config.php").rename(tmp / "config.php")
check("без почты и Telegram: сайт загружен, настроек нет", run(h) == "" and same(h) and not (h.home / r.SITE / "www/api/config.php").exists())
(tmp / "config.php").rename(files / "api/config.php")
check("API не создаёт пользователя: понятная остановка", "не дал создать" in run(Host("abs", refuse=True)))
check("вход закрыт: понятная остановка", "ограничен" in run(Host("abs", blocked=True)))
check("чужой сертификат: пароль не отправлен", "сертификат" in run(Host("abs"), trust=False))
check("пользователь не удалился: об этом сказано", "Удалите его" in run(Host("abs", keep=True)))
h = Host("abs")
h.users[8] = {"ftp_id": 8, "login": f"dfcabcde", "login_full": f"{LOGIN}_dfcabcde", "homedir": ""}
h.users[9] = {"ftp_id": 9, "login": "dfcmaster", "login_full": f"{LOGIN}_dfcmaster", "homedir": ""}
auth.add_user(h.users[8]["login_full"], "x", str(h.home))
check("уборка удаляет только своих", run(h, args=["--cleanup"], left=[7, 9]) == "")
try:
    r.api("hosting/account/delete", TOKEN)
    check("чужие действия запрещены", False)
except r.Stop:
    check("чужие действия запрещены", True)

srv.close_all()
shutil.rmtree(tmp)
print("Ошибок:", bad)
raise SystemExit(bad > 0)
