"""O botão Atualizar instala mesmo: um servidor local faz de release.

Cópia do install.sh (troca o próprio wayclick.py), AppImage (troca o arquivo),
pacote (pkexec + pacman de mentira), sha256 errado, senha negada e a barra do
App do começo ao fim. Nada sai da pasta temporária.

    env -u DISPLAY -u WAYLAND_DISPLAY QT_QPA_PLATFORM=offscreen nice -n 19 \\
        dbus-run-session -- python3 -B tests/t_update_install.py
"""
import functools, hashlib, http.server, os, shutil, stat, sys, tempfile, threading, time

TMP = tempfile.mkdtemp(prefix="wctest-update-")
os.environ["HOME"] = TMP
for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as h                                         # noqa: E402
a = h.a
from PySide6.QtWidgets import QApplication                  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
REL = os.path.join(TMP, "rel", "v99.0.0")
os.makedirs(REL)
FILES = {"wayclick.py": b'VERSION = "99.0.0"\n',
         "wayclick-99.0.0-1-any.pkg.tar.zst": b"pkg",
         "WayClick-99.0.0-x86_64.AppImage": b"new appimage"}
for n, body in FILES.items():
    open(os.path.join(REL, n), "wb").write(body)


def sums(bad=False):
    with open(os.path.join(REL, "SHA256SUMS"), "w") as fh:
        for n, body in FILES.items():
            fh.write(hashlib.sha256(body + (b"x" if bad else b"")).hexdigest()
                     + f"  {n}\n")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_a):
        pass


srv = http.server.ThreadingHTTPServer(
    ("127.0.0.1", 0), functools.partial(Quiet, directory=os.path.join(TMP, "rel")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
# a primeira fonte não responde: tem que cair na segunda
a.UPDATE_BASES = ("http://127.0.0.1:9/{tag}",
                  f"http://127.0.0.1:{srv.server_port}/{{tag}}")
sums()

# --- cópia do install.sh --------------------------------------------------
copy = os.path.join(TMP, "app", "wayclick.py")
os.makedirs(os.path.dirname(copy))


def fresh():
    open(copy, "w").write("old\n")
    os.chmod(copy, 0o755)


fresh()
a.__file__ = copy
steps = []
argv = a.install_update("v99.0.0", lambda g, t: steps.append((g, t)))
h.check("script copy: wayclick.py replaced",
        open(copy, "rb").read() == FILES["wayclick.py"])
h.check("script copy: still executable", os.stat(copy).st_mode & stat.S_IXUSR)
h.check("script copy: comes back with the same file", argv[1] == copy, argv)
h.check("progress was reported", steps and steps[-1][0] == steps[-1][1], steps)


def fails(tag="v99.0.0"):
    try:
        a.install_update(tag)
    except a.UpdateError as e:
        return str(e)
    return ""


fresh()
sums(bad=True)
h.check("wrong sha256: refused", "SHA256" in fails())
h.check("wrong sha256: file untouched", open(copy).read() == "old\n")
sums()
h.check("release that does not exist: an error, not a crash", fails("v98.0.0"))
os.mkdir(os.path.join(TMP, "app", ".git"))
h.check("git checkout is never overwritten",
        "git" in fails() and open(copy).read() == "old\n")
os.rmdir(os.path.join(TMP, "app", ".git"))

# --- AppImage ---------------------------------------------------------------
img = os.path.join(TMP, "My WayClick.AppImage")
open(img, "w").write("old")
os.environ.update(APPIMAGE=img, APPDIR=os.path.dirname(copy))
argv = a.install_update("v99.0.0")
h.check("AppImage: the running file is replaced, wherever it is",
        open(img, "rb").read() == b"new appimage" and os.access(img, os.X_OK))
h.check("AppImage: opens itself again", argv[0] == img)
os.environ["APPDIR"] = "/somewhere/else"
h.check("another app's AppImage variables are ignored", a.upd_appimage() == "")
del os.environ["APPIMAGE"], os.environ["APPDIR"]

# --- pacote -----------------------------------------------------------------
fake = os.path.join(TMP, "bin")
os.mkdir(fake)


def tool(name, code):
    p = os.path.join(fake, name)
    open(p, "w").write("#!/bin/sh\n" + code)
    os.chmod(p, 0o755)


log = os.path.join(TMP, "log")
tool("pacman", "[ \"$1\" = -Qqo ] && echo wayclick && exit 0\nexit 1\n")
tool("pkexec", f'echo "$@" > {log}; cat "$4" >> {log}; exit 0\n')
old_path = os.environ["PATH"]
os.environ["PATH"] = fake + ":" + old_path
a.__file__ = "/usr/share/wayclick/wayclick.py"
a.install_update("v99.0.0")
got = open(log).read()
h.check("package: pacman -U through pkexec, with the checked file",
        got.startswith("pacman -U --noconfirm /") and got.endswith("pkg"), got)
tool("pkexec", "exit 126\n")
h.check("package: password dialog cancelled", "password" in fails())
tool("pkexec", "echo conflict; exit 1\n")
h.check("package: the package manager's error is shown", "conflict" in fails())
os.environ["PATH"] = old_path

# --- a barra do App, do começo ao fim --------------------------------------
fresh()
a.__file__ = copy
a.CFG = os.path.join(TMP, "cfg.json")
open(a.CFG, "w").write('{"update_tag": "v99.0.0", "update_last": %f}' % time.time())
w = a.App()
h.check("bar offers Update now",
        not w.update_bar.isHidden() and w.update_btn.text() == a._("Update now"))
w.update_btn.click()
h.check("button locked while it downloads", not w.update_btn.isEnabled())
end = time.monotonic() + 10
while w._update_state == "running" and time.monotonic() < end:
    app.processEvents()
    time.sleep(0.01)
h.check("bar says it is installed and offers Restart now",
        w._update_state == "done" and w.update_btn.text() == a._("Restart now"),
        (w._update_state, w._update_error))
h.check("the file really changed", open(copy, "rb").read() == FILES["wayclick.py"])
w._update_clicked()
h.check("restart is asked for", w._restart_wanted and w.restart_argv[1] == copy)
w.cleanup()
srv.shutdown()
shutil.rmtree(TMP, ignore_errors=True)
h.finish() if hasattr(h, "finish") else None
