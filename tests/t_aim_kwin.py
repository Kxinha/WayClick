"""Mira e recoil de ponta a ponta, num KWin de verdade (aninhado e isolado,
ver kwin_nested.py).

Na caixa: um "jogo" Qt em tela cheia que anota cliques e o movimento do
mouse, e o WayClick de verdade com a mira (cruz vermelha com borda preta, só
com o jogo em tela cheia, F11 mostra e esconde) e o recoil (3 px a cada
10 ms, só com o jogo ativo, F10 liga e desliga). As capturas de tela vêm do
ScreenShot2 do KWin da caixa. Os devices virtuais do WayClick são
capturados ao nascer e vão só para o KWin aninhado; o teclado e o mouse do
teste (wctest-kbd, wctest-mouse) só apertam com o WayClick da caixa
segurando eles com EVIOCGRAB (a prova dá EBUSY), então nada chega ao desktop
de quem roda.

    nice -n 19 python3 -B tests/t_aim_kwin.py
    WCTEST_SHOTS=/pasta nice -n 19 python3 -B tests/t_aim_kwin.py
"""
import json, os, signal, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
UID = os.getuid()
BOX_HOME = "/home/wctest"
REC = BOX_HOME + "/rec"
F10, F11 = 68, 87
LEFT = 0x110
W, H = 1280, 720
CX, CY = W // 2, H // 2

GAME = r"""
import json, sys, time
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget
log = open(sys.argv[1], "a", buffering=1)
app = QApplication(sys.argv[:1])
QGuiApplication.setDesktopFileName("org.wctest.Game")


def note(kind, **kw):
    kw.update(k=kind, t=time.monotonic())
    log.write(json.dumps(kw) + "\n")


class Game(QWidget):
    def __init__(s):
        super().__init__()
        s.setWindowTitle("Jogo")
        s.setMouseTracking(True)
        s.setStyleSheet("background:#2a5a2a;")

    def mousePressEvent(s, e):
        p = e.position()
        note("press", x=p.x(), y=p.y(), b=int(e.button().value))

    def mouseReleaseEvent(s, e):
        note("release", b=int(e.button().value))

    def mouseMoveEvent(s, e):
        p = e.position()
        note("move", x=p.x(), y=p.y())


g = Game()
g.showFullScreen()
note("ready")
app.exec()
"""


def _log(kind, **kw):
    kw.update(k=kind, t=round(time.monotonic(), 6))
    with open(os.path.join(REC, "events.jsonl"), "a") as fh:
        fh.write(json.dumps(kw) + "\n")


def wayclick_main(bridge_sock):
    """O WayClick de verdade na caixa, com a config da caixa, dizendo a cada
    200 ms quais devices segura (held.json) e se a mira está na tela."""
    import harness as h
    import kwin_nested as K
    a = h.a
    a.NEW_NODE_HOOK = K.wayclick_hook(bridge_sock)
    os.makedirs(REC, exist_ok=True)
    held_path = os.path.join(REC, "held.json")
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication(["wayclick"])
    w = a.App()
    w.sound.setChecked(False)
    beat = [0.0]
    seen = [None]

    def tick():
        now = time.monotonic()
        if now - beat[0] < 0.2:
            return
        beat[0] = now
        rp, cp = w.recoil_page, w.cross_page
        st = (cp.visible_now(), cp.enabled.isChecked(),
              rp.enabled.isChecked(), bool(rp.ctl and rp.ctl.allowed),
              json.dumps(cp.rule.kw.active_info if cp.rule.kw else None))
        if st != seen[0]:
            seen[0] = st
            _log("state", cross=st[0], cross_on=st[1], recoil_on=st[2],
                 allowed=st[3], active=json.loads(st[4]),
                 layer=cp.overlay is not None
                 and cp.overlay.layer is not None)
        hub = w.watcher.hub
        with hub.lock:
            held = sorted(p for p, d in hub.devs.items()
                          if d.grabbed and not d.dead)
        with open(held_path + ".tmp", "w") as fh:
            json.dump({"t": now, "held": held}, fh)
        os.replace(held_path + ".tmp", held_path)

    timer = QTimer()
    timer.setInterval(20)
    timer.timeout.connect(tick)
    timer.start()

    def quitting():
        timer.stop()
        try:
            os.remove(held_path)
        except OSError:
            pass
    app.aboutToQuit.connect(quitting)
    app.aboutToQuit.connect(w.cleanup)
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    w.show()
    QTimer.singleShot(0, lambda: _log("ready"))
    sys.exit(app.exec())


if __name__ == "__main__" and sys.argv[1:2] == ["--wayclick"]:
    wayclick_main(sys.argv[2])
    sys.exit(0)


# ============================================================ o teste ==
import kwin_nested as kn                                    # noqa: E402

RESULTS = []


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail
                                                     else ""))
    sys.stdout.flush()


def jsonl(path):
    out = []
    try:
        with open(path) as fh:
            for line in fh:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def until(cond, seconds, step=0.05):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return cond()


class Mouse:
    """wctest-mouse, com a mesma trava do teclado: só mexe com o WayClick
    da caixa segurando ele."""

    def __init__(self, h, kbd):
        self.dev = h.fake_mouse()
        self.kbd = kbd                   # o held.json e a prova são os dele

    def safe(self):
        from t_sober_kwin import grab_probe
        try:
            with open(self.kbd.held_path) as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            return False
        return self.dev.node in st.get("held", []) and \
            grab_probe(self.dev.node)

    def wait_grabbed(self, timeout=20.0):
        end = time.monotonic() + timeout
        while not self.safe():
            if time.monotonic() > end:
                raise RuntimeError("the WayClick in the sandbox never grabbed "
                                   "wctest-mouse")
            time.sleep(0.1)

    def button(self, code, down):
        if not self.safe():
            raise RuntimeError("wctest-mouse is not held by the WayClick in "
                               "the sandbox; refusing to click")
        self.dev.key(code, down)

    def close(self):
        self.dev.close()


def main():
    import harness as h
    from t_sober_kwin import Keyboard, grab_probe
    shots = os.environ.get("WCTEST_SHOTS") or "/tmp/wayclick-aim-kwin"
    os.makedirs(shots, exist_ok=True)
    with kn.Bench(size=f"{W}x{H}", outputs=1) as b:
        with open(os.path.join(b.home, "game.py"), "w") as fh:
            fh.write(GAME)
        cfg = os.path.join(b.home, ".config")
        os.makedirs(cfg, exist_ok=True)
        with open(os.path.join(cfg, "wayclick.json"), "w") as fh:
            json.dump({
                "sound": False, "macro_sound": False, "language": "en_US",
                "delay": 0, "click_enabled": False,
                "crosshair": {"enabled": True, "style": "cross",
                              "color": "#ff0000", "size": 10,
                              "thickness": 2, "gap": 3, "outline": True,
                              "outline_px": 1, "outline_color": "#000000",
                              "only_full": True, "app": "org.wctest.Game",
                              "toggle_code": F11},
                "recoil": {"enabled": True, "down": 3, "every_ms": 10,
                           "only_app": True, "app": "org.wctest.Game",
                           "toggle_code": F10}}, fh)
        glog = os.path.join(b.home, "game.log")
        evlog = os.path.join(b.home, "rec", "events.jsonl")

        def game():
            return jsonl(glog)

        def states():
            return [e for e in jsonl(evlog) if e["k"] == "state"]

        def last_state():
            s = states()
            return s[-1] if s else {}

        def shot(name):
            _m, rgb = b.kwin.screenshot()
            kn.save_png(rgb, os.path.join(shots, name))
            return rgb

        def cross_in(rgb):
            """A cruz vermelha com borda preta, no meio da tela."""
            arm = [tuple(int(v) for v in rgb[CY, CX + d]) for d in (5, 8)]
            up = tuple(int(v) for v in rgb[CY - 6, CX])
            edge = tuple(int(v) for v in rgb[CY - 1, CX + 6])
            red = lambda p: p[0] > 200 and p[1] < 60 and p[2] < 60
            return all(red(p) for p in arm) and red(up) \
                and max(edge) < 40, (arm, up, edge)

        kb = Keyboard(h, os.path.join(b.home, "rec", "held.json"))
        ms = Mouse(h, kb)
        try:
            kb.wait_free()
            check("nothing outside holds the test mouse",
                  not grab_probe(ms.dev.node))
            r = b.request(op="spawn", name="wayclick", argv=[
                "python3", "-I", "-B", os.path.abspath(__file__),
                "--wayclick", f"/run/user/{UID}/wctest-bridge.sock"])
            check("WayClick opens in the box", r.get("ok") and until(
                lambda: any(e["k"] == "ready" for e in jsonl(evlog)), 40),
                b.tail("wayclick", 3000))
            until(lambda: any(x.get("caption") == "WayClick"
                              for x in b.kwin.windows()), 15, 0.2)
            kb.wait_grabbed()
            ms.wait_grabbed()
            time.sleep(1.0)
            st = last_state()
            check("with WayClick active (not a full screen game) the "
                  "crosshair is hidden", st.get("cross_on")
                  and not st.get("cross"), st)
            rgb = shot("1-sem-jogo.png")
            check("and nothing is drawn in the middle of the screen",
                  not cross_in(rgb)[0], cross_in(rgb)[1])

            r = b.request(op="spawn", name="game", argv=[
                "python3", "-I", "-B", BOX_HOME + "/game.py",
                BOX_HOME + "/game.log"])
            check("the full screen game opens", r.get("ok") and until(
                lambda: any(e["k"] == "ready" for e in game()), 30),
                b.tail("game"))
            ok = until(lambda: last_state().get("cross"), 10)
            st = last_state()
            check("the game in full screen and active: the crosshair shows, "
                  "as a layer-shell overlay", ok and st.get("layer")
                  and (st.get("active") or {}).get("full"), st)
            time.sleep(0.5)
            rgb = shot("2-mira-sobre-tela-cheia.png")
            ok, det = cross_in(rgb)
            check("the red cross with its black border is drawn above the "
                  "full screen game, in the middle", ok, det)
            wins = {x.get("caption"): x for x in b.kwin.windows()}
            check("the game is still the full screen, active window",
                  wins.get("Jogo", {}).get("fullscreen")
                  and wins.get("Jogo", {}).get("active"),
                  str(wins.get("Jogo")))

            n0 = len(game())
            b.fake.click(CX + 5, CY)
            time.sleep(0.4)
            press = [e for e in game()[n0:] if e["k"] == "press"]
            check("a click right on the crosshair reaches the game",
                  press and abs(press[0]["x"] - (CX + 5)) <= 1
                  and abs(press[0]["y"] - CY) <= 1, str(press))

            # --------------------------------------------- o recoil --
            b.fake.absolute(CX, CY - 200)
            time.sleep(0.3)
            n0 = len(game())
            ms.button(LEFT, True)
            time.sleep(0.5)
            ms.button(LEFT, False)
            time.sleep(0.3)
            got = game()[n0:]
            moves = [e for e in got if e["k"] == "move"]
            p0 = [e for e in got if e["k"] == "press"]
            dy = moves[-1]["y"] - (CY - 200) if moves else 0
            dx = moves[-1]["x"] - CX if moves else 0
            check("holding the left button in the game pulls the mouse down "
                  "while held", p0 and moves and dy >= 30 and abs(dx) <= 1,
                  f"dy {dy:.0f} dx {dx:.0f} in {len(moves)} moves")
            time.sleep(0.3)
            later = [e for e in game()[n0 + len(got):] if e["k"] == "move"]
            check("and stops when it is let go", not later, str(later[:3]))
            shot("3-recoil.png")

            kb.tap(F10)
            until(lambda: not last_state().get("recoil_on"), 3)
            b.fake.absolute(CX, CY - 200)
            time.sleep(0.3)
            n0 = len(game())
            ms.button(LEFT, True)
            time.sleep(0.4)
            ms.button(LEFT, False)
            time.sleep(0.3)
            moves = [e for e in game()[n0:] if e["k"] == "move"]
            check("F10 turns the recoil off: holding left moves nothing",
                  not last_state().get("recoil_on") and not moves,
                  str(moves[:3]))
            kb.tap(F10)
            check("and F10 turns it on again",
                  until(lambda: last_state().get("recoil_on"), 3))

            # --------------------------------- mostrar e esconder --
            kb.tap(F11)
            until(lambda: not last_state().get("cross"), 3)
            time.sleep(0.3)
            rgb = shot("4-f11-escondida.png")
            check("F11 hides the crosshair", not last_state().get("cross")
                  and not cross_in(rgb)[0], cross_in(rgb)[1])
            kb.tap(F11)
            until(lambda: last_state().get("cross"), 3)
            time.sleep(0.3)
            rgb = shot("5-f11-de-volta.png")
            check("F11 again shows it", last_state().get("cross")
                  and cross_in(rgb)[0], cross_in(rgb)[1])

            # ----------------------- fora da tela cheia e outro app --
            b.kwin.window_js("Jogo", "w.fullScreen = false; w.frameGeometry "
                             "= {x: 700, y: 400, width: 500, height: 300}; "
                             "report({});")
            ok = until(lambda: not last_state().get("cross"), 5)
            time.sleep(0.3)
            rgb = shot("6-jogo-em-janela.png")
            check("the game leaves full screen: the crosshair hides by "
                  "itself", ok and not cross_in(rgb)[0], last_state())
            b.kwin.window_js("WayClick", "workspace.activeWindow = w; "
                             "report({});")
            ok = until(lambda: not last_state().get("allowed"), 5)
            check("WayClick active: the recoil waits for the game", ok,
                  last_state())
            b.fake.absolute(200, 650)        # área de trabalho vazia
            time.sleep(0.3)
            before = b.kwin.cursor()
            ms.button(LEFT, True)
            time.sleep(0.4)
            ms.button(LEFT, False)
            time.sleep(0.3)
            after = b.kwin.cursor()
            check("and holding left there does not move the mouse",
                  before == after, f"{before} -> {after}")
            b.kwin.window_js("Jogo", "w.fullScreen = true; "
                             "workspace.activeWindow = w; report({});")
            ok = until(lambda: last_state().get("cross")
                       and last_state().get("allowed"), 5)
            time.sleep(0.3)
            rgb = shot("7-tela-cheia-de-novo.png")
            check("back in full screen: the crosshair and the recoil are "
                  "back", ok and cross_in(rgb)[0], last_state())
        finally:
            kb.close()
            ms.close()
            r = b.request(op="stop", name="wayclick")
            if r.get("code") not in (0, None):
                print(b.tail("wayclick", 3000))
    n, bad = len(RESULTS), RESULTS.count(False)
    print(f"\n{n - bad}/{n} passed   (shots in {shots})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
