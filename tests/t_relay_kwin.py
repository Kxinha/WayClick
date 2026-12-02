"""◉ O relay Wayland do WayClick num KWin de verdade (aninhado e isolado, ver
kwin_nested.py): a tecla chega numa janela minimizada sem o foco mudar.

Na caixa: a janela de quem usa o computador (com o foco, onde o teclado do
teste digita o tempo todo) e uma janela de prova aberta atrás do relay, como
o WayClick abre as contas do Sober. Confere:

* o programa atrás do relay vê os mesmos globais que um sandbox do Flatpak
  (o relay abre um security context no KWin): nada de fake_input, gerência
  de janelas, screencast, área de transferência; e o código de saída dele
  volta pelo relay, e os sockets somem;
* o título ganha o nome da conta ("Probe — Alt") e o relay diz qual é;
* um segundo relay com o mesmo nome não abre (75) e não derruba o primeiro;
* a tecla chega na janela minimizada, apertada e solta, sem repetição, com
  o KWin sem mudar a janela ativa nem tirar a minimizada, enquanto quem usa
  digita na dele: tudo o que se digita chega, na ordem, só lá;
* o ponteiro entra antes de cada tecla e sai depois (o Roblox no jogo só
  aceita a tecla com o ponteiro na janela), e a janela de quem usa não vê
  o ponteiro dela sair nem entrar;
* com o foco de verdade na janela, a tecla chega uma vez só;
* fechar o relay (SIGTERM) fecha o programa e tira os sockets.

    nice -n 19 python3 -B tests/t_relay_kwin.py
"""
import json, os, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BASE = tempfile.mkdtemp(prefix="wctest-relay-")
os.environ["XDG_DATA_HOME"] = os.path.join(BASE, "data")
os.environ["XDG_CONFIG_HOME"] = os.path.join(BASE, "config")
import kwin_nested as kn          # noqa: E402
sys.path.insert(0, os.path.dirname(HERE))
import wayclick as a              # noqa: E402

UID = os.getuid()
BOX_HOME = "/home/wctest"
BOX_REC = BOX_HOME + "/rec"
BOX_RDIR = f"/run/user/{UID}/wcrelay"
K_E = 18
TYPED = [44, 45, 46, 47, 49, 50, 38, 37, 36, 35]     # z x c v n m l k j h
PRIVILEGED = {"wp_security_context_manager_v1", "org_kde_kwin_fake_input",
              "kde_lockscreen_overlay_v1", "org_kde_plasma_window_management",
              "zkde_screencast_unstable_v1", "ext_data_control_manager_v1",
              "org_kde_plasma_activation_feedback"}
RESULTS = []

LOGGER = r"""
import json, sys, time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QLabel
log = open(sys.argv[1], "a", buffering=1)
title, appid, color = sys.argv[2], sys.argv[3], sys.argv[4]
app = QApplication(sys.argv[:1])
QGuiApplication.setDesktopFileName(appid)


class W(QLabel):
    def note(s, **kw):
        kw["t"] = round(time.monotonic(), 6)
        log.write(json.dumps(kw) + "\n")

    def keyPressEvent(s, e):
        s.note(k="key", code=e.nativeScanCode() - 8, down=1,
               rep=e.isAutoRepeat())

    def keyReleaseEvent(s, e):
        s.note(k="key", code=e.nativeScanCode() - 8, down=0,
               rep=e.isAutoRepeat())

    def enterEvent(s, e):
        s.note(k="enter")

    def leaveEvent(s, e):
        s.note(k="leave")


w = W("")
w.setWindowTitle(title)
w.setFocusPolicy(Qt.StrongFocus)
w.setAutoFillBackground(True)
w.setStyleSheet("background-color: %s;" % color)
w.resize(400, 260)
w.show()
QTimer.singleShot(0, lambda: w.note(k="ready"))
app.exec()
"""

# os globais que o programa vê: um cliente Wayland de 30 linhas
GLOBALS = r"""
import json, os, socket, struct, sys
d = os.environ["WAYLAND_DISPLAY"]
if not d.startswith("/"):
    d = os.path.join(os.environ["XDG_RUNTIME_DIR"], d)
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(d)
s.sendall(struct.pack("<III", 1, (12 << 16) | 1, 2)
          + struct.pack("<III", 1, (12 << 16) | 0, 3))
buf, names, done = b"", [], False
while not done:
    data = s.recv(65536)
    if not data:
        break
    buf += data
    while len(buf) >= 8 and len(buf) >= struct.unpack_from("<I", buf, 4)[0] >> 16:
        oid, w2 = struct.unpack_from("<II", buf)
        size, op = w2 >> 16, w2 & 0xffff
        if oid == 2 and op == 0:
            n = struct.unpack_from("<I", buf, 12)[0]
            names.append(buf[16:16 + n - 1].decode())
        elif oid == 3:
            done = True
        buf = buf[size:]
print(json.dumps(names))
sys.exit(int(sys.argv[1]))
"""


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail
                                                     else ""))
    sys.stdout.flush()


def until(cond, seconds, step=0.1):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return None


def read_log(path):
    try:
        with open(path) as fh:
            return [json.loads(x) for x in fh if x.strip()]
    except OSError:
        return []


def main():
    with kn.Bench(outputs=1) as b:
        rdir = os.path.join(b.rt, "wcrelay")
        os.makedirs(rdir, mode=0o700)
        rec = os.path.join(b.home, "rec")
        os.makedirs(rec)
        relay = os.path.join(b.scripts, "relay.py")
        probe = os.path.join(b.scripts, "probe.py")
        lister = os.path.join(b.scripts, "globals.py")
        for path, src in ((relay, a.WL_RELAY_SRC), (probe, LOGGER),
                          (lister, GLOBALS)):
            with open(path, "w") as fh:
                fh.write(src)
        L, C = BOX_RDIR + "/probe.wl", BOX_RDIR + "/probe.ctl"
        ctl = os.path.join(rdir, "probe.ctl")

        def relayed(app, label, argv):
            return ["python3", "-I", relay, L, C, app, label, "--"] + argv

        # ---- os globais, e o código de saída
        r0 = b.run(["python3", "-I", lister, "0"])
        g0 = set(json.loads(r0["out"]))
        r1 = b.run(relayed("org.wctest.Probe", "",
                           ["python3", "-I", lister, "7"]))
        g1 = set(json.loads(r1.get("out") or "[]"))
        check("the KWin of the box has the privileged globals (the test "
              "means something)", PRIVILEGED <= g0, str(sorted(PRIVILEGED - g0)))
        check("behind the relay none of them: the same as a Flatpak sandbox",
              g1 and not g1 & PRIVILEGED
              and {"wl_seat", "wl_compositor", "xdg_wm_base"} <= g1,
              str(sorted(g1 & PRIVILEGED)))
        check("the exit code of the program comes back through the relay, "
              "and the sockets are gone", r1.get("code") == 7
              and os.listdir(rdir) == [],
              f"{r1.get('code')} {os.listdir(rdir)} {r1.get('err', '')[-300:]}")

        # ---- quem usa, e a janela de prova atrás do relay
        b.request(op="spawn", name="user", argv=[
            "python3", "-I", probe, BOX_REC + "/user.jsonl", "User window",
            "org.wctest.User", "#3c3c46"])
        b.request(op="spawn", name="probe", argv=relayed(
            "org.wctest.Probe", "Alt",
            ["python3", "-I", probe, BOX_REC + "/probe.jsonl", "Probe",
             "org.wctest.Probe", "#ff00ff"]))

        def wins():
            return {w["caption"]: w for w in b.kwin.windows()}

        ws = until(lambda: (lambda d: d if {"User window", "Probe — Alt"}
                            <= set(d) else None)(wins()), 30)
        check("the window behind the relay gets the account name in its "
              "title", ws is not None, str(sorted((ws or wins()).keys())))
        if ws is None:
            print(b.tail("probe"), b.tail("user"))
            return
        hello = a.RelayClient.call(ctl, {"op": "hello"})
        check("the relay says which window it has",
              hello and hello.get("label") == "Alt"
              and [w["title"] for w in hello["windows"]] == ["Probe — Alt"],
              json.dumps(hello))
        dup = b.run(relayed("org.wctest.Probe", "Alt", ["true"]))
        check("a second relay of the same name does not open (75), the first "
              "goes on", dup.get("code") == 75
              and a.RelayClient.call(ctl, {"op": "hello"}) is not None,
              str(dup.get("code")))

        # ---- minimizada, quem usa com o foco e digitando
        b.kwin.window_js("Probe — Alt", "w.minimized = true; report({});")
        b.kwin.window_js("User window", "workspace.activeWindow = w; "
                         "report({});")
        until(lambda: (lambda d: d["User window"]["active"]
                       and d["Probe — Alt"]["minimized"])(wins()), 5)
        time.sleep(0.5)
        user_id = wins()["User window"]["id"]
        u0 = len(read_log(os.path.join(rec, "user.jsonl")))
        p0 = len(read_log(os.path.join(rec, "probe.jsonl")))
        typed, stop = [], threading.Event()

        def typist():
            i = 0
            while not stop.is_set():
                code = TYPED[i % len(TYPED)]
                b.fake.tap(code)
                typed.append(code)
                i += 1
                time.sleep(0.06)
        th = threading.Thread(target=typist, daemon=True)
        th.start()
        answers, seen = [], []

        def watch():
            while not stop.is_set():
                d = wins()
                seen.append((next((w["id"] for w in d.values()
                                   if w["active"]), None),
                             d["Probe — Alt"]["minimized"]))
                time.sleep(0.15)
        tw = threading.Thread(target=watch, daemon=True)
        tw.start()
        for _ in range(5):
            answers.append(a.RelayClient.key(ctl, K_E, a.RELAY_HOLD_S,
                                             "Probe — Alt"))
            time.sleep(0.4)
        time.sleep(0.5)
        stop.set()
        th.join(5)
        tw.join(5)
        time.sleep(0.5)
        pk = [e for e in read_log(os.path.join(rec, "probe.jsonl"))
              if e["k"] == "key"]
        uk = [e for e in read_log(os.path.join(rec, "user.jsonl"))
              if e["k"] == "key"]
        hows = [x and x.get("how") for x in answers]
        ms = [x and x.get("ms") for x in answers]
        check("the relay answers each key, without the focus (fake)",
              hows == [["fake"]] * 5, f"{hows} ms {ms}")
        check("the minimized window gets the key 5 times, pressed and let go, "
              "no repeat, nothing else",
              [(e["code"], e["down"]) for e in pk] == [(K_E, 1), (K_E, 0)] * 5
              and not any(e["rep"] for e in pk),
              str([(e["code"], e["down"]) for e in pk][:14]))
        check("KWin never moved the focus nor brought the window back",
              len(seen) >= 5 and all(s == (user_id, True) for s in seen),
              f"{len(seen)} {[s for s in seen if s != (user_id, True)][:3]}")
        got = [e["code"] for e in uk if e["down"] == 1]
        check("all the user typed arrives, in order, only in their window",
              got == typed and K_E not in got and len(typed) >= 30,
              f"{len(got)}/{len(typed)}")
        seq = [e["k"] if e["k"] != "key" else e["down"]
               for e in read_log(os.path.join(rec, "probe.jsonl"))[p0:]
               if e["k"] in ("key", "enter", "leave")]
        check("the pointer enters the minimized window before each key and "
              "leaves after it", seq == ["enter", 1, 0, "leave"] * 5,
              str(seq[:12]))
        moved = [e["k"] for e in read_log(os.path.join(rec, "user.jsonl"))[u0:]
                 if e["k"] in ("enter", "leave")]
        check("the user's window never sees its pointer leave or come back",
              moved == [], str(moved))

        # ---- com o foco de verdade
        b.kwin.window_js("Probe — Alt", "w.minimized = false; "
                         "workspace.activeWindow = w; report({});")
        until(lambda: wins()["Probe — Alt"]["active"], 5)
        time.sleep(0.5)
        ans = a.RelayClient.key(ctl, K_E, a.RELAY_HOLD_S, "Probe — Alt")
        time.sleep(0.5)
        pk2 = [e for e in read_log(os.path.join(rec, "probe.jsonl"))
               if e["k"] == "key"][len(pk):]
        check("with the real focus the key arrives once",
              ans and ans.get("how") == ["real"]
              and [(e["code"], e["down"]) for e in pk2] == [(K_E, 1),
                                                            (K_E, 0)],
              f"{ans} {[(e['code'], e['down']) for e in pk2]}")

        # ---- fechar
        st = b.request(op="stop", name="probe")
        gone = until(lambda: "Probe — Alt" not in wins(), 5)
        check("closing the relay closes the program and takes the sockets "
              "away", st.get("code") == 128 + 15 and gone
              and a.RelayClient.call(ctl, {"op": "hello"}) is None
              and os.listdir(rdir) == [], f"{st} {os.listdir(rdir)}")
        b.request(op="stop", name="user")


try:
    main()
finally:
    import shutil
    shutil.rmtree(BASE, ignore_errors=True)
n, bad = len(RESULTS), RESULTS.count(False)
print(f"\n{n - bad}/{n} passed")
sys.exit(1 if bad or not n else 0)
