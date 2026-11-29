"""Os sons do F8 saindo de verdade, numa caixa isolada (ver kwin_nested.py)
com PipeWire e WirePlumber próprios, e o "Sons de notificação" mudo como no
KDE de quem relatou "sem som".

Até 1.14.1 os sons iam por um QSoundEffect, que o Qt 6.12 abre com
media.role = Notification, e o WirePlumber guarda o mudo de todos esses numa
chave só: com esse mudo, o F8 tocava e a gravação da saída ficava em
silêncio total. Aqui o WayClick da caixa recebe F8 de um teclado falso (só
com ele segurando o teclado) e a saída muda da caixa é gravada: os cinco
sons (ligar, tique, tique, começar, desligar) têm de sair inteiros, no
volume cheio, e cada stream tem de fechar depois de tocar.

    nice -n 19 python3 -B tests/t_sounds_kwin.py
"""
import json, math, os, struct, sys, time, wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kwin_nested as kn                                    # noqa: E402
import harness as h                                         # noqa: E402
from t_sober_kwin import Keyboard                           # noqa: E402

T = os.path.dirname(os.path.abspath(__file__))
BOX = "/home/wctest"
UID = os.getuid()
F8 = 66
RESULTS = []


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail
                                                     else ""))
    sys.stdout.flush()


INSIDE = r'''
import json, os, signal, sys, time
sys.path.insert(0, %(T)r)
import harness as h
import kwin_nested as K
a = h.a
a.NEW_NODE_HOOK = K.wayclick_hook(sys.argv[1])
REC = "/home/wctest/rec"
os.makedirs(REC, exist_ok=True)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(["wayclick"])
w = a.App()
def log(**kw):
    kw["t"] = round(time.monotonic(), 4)
    open(REC + "/ev.jsonl", "a").write(json.dumps(kw) + "\n")
orig = w.beeper.play
def play(n):
    log(k="beep", n=n)
    orig(n)
w.beeper.play = play
def tick():
    hub = w.watcher.hub
    with hub.lock:
        held = sorted(p for p, d in hub.devs.items() if d.grabbed and not d.dead)
    json.dump({"t": time.monotonic(), "held": held}, open(REC + "/held.tmp", "w"))
    os.replace(REC + "/held.tmp", REC + "/held.json")
    st = (w.running, getattr(w, "_state", ""), len(w.beeper.live))
    if st != getattr(tick, "last", None):
        tick.last = st
        log(k="state", running=st[0], state=st[1], live=st[2])
timer = QTimer(); timer.setInterval(50); timer.timeout.connect(tick); timer.start()
signal.signal(signal.SIGTERM, lambda *_: app.quit())
app.aboutToQuit.connect(w.cleanup)
w.show()
QTimer.singleShot(0, lambda: log(k="ready", sound=w.sound.isChecked()))
sys.exit(app.exec())
''' % {"T": T}

NOTIFY_MUTED = ('Output/Audio:media.role:Notification={"channelMap":["MONO"], '
                '"channelVolumes":[1.000000], "mute":true, '
                '"volume":1.000000}')


def jsonl(p):
    out = []
    try:
        for line in open(p):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def until(f, s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        v = f()
        if v:
            return v
        time.sleep(0.1)
    return f()


def segments(path):
    with wave.open(path) as w:
        fr, n = w.getframerate(), w.getnframes()
        vals = struct.unpack(f"<{n}h", w.readframes(n))
    loud = [i for i, v in enumerate(vals) if abs(v) > 300]
    segs = []
    if loud:
        start = last = loud[0]
        for i in loud[1:]:
            if i - last > fr * 0.05:
                segs.append((start, last))
                start = i
            last = i
        segs.append((start, last))
    return [((s1 - s0) * 1000 / fr,
             20 * math.log10(max(abs(v) for v in vals[s0:s1 + 1]) / 32768))
            for s0, s1 in segs]


b = kn.Bench(size="1280x720", outputs=1)
state = os.path.join(b.home, ".local", "state", "wireplumber")
os.makedirs(state)
with open(os.path.join(state, "stream-properties"), "w") as fh:
    fh.write("[stream-properties]\n" + NOTIFY_MUTED + "\n")
cfgd = os.path.join(b.home, ".config")
os.makedirs(cfgd)
with open(os.path.join(cfgd, "wayclick.json"), "w") as fh:
    json.dump({"sound": True, "sound_volume": 100, "delay": 3,
               "language": "en_US", "update_check": False,
               "click_enabled": False, "key_enabled": True,
               "hotkey": "F8", "hotkey_code": F8, "targets": []}, fh)
with open(os.path.join(b.home, "inside.py"), "w") as fh:
    fh.write(INSIDE)
b.start()
try:
    b.request(op="spawn", name="rec", argv=[
        "pw-record", "-P", "stream.capture.sink=true", "--target",
        "wctest-null", "--rate", "48000", "--channels", "1",
        BOX + "/rec.wav"])
    kb = Keyboard(h, os.path.join(b.home, "rec", "held.json"))
    ev = os.path.join(b.home, "rec", "ev.jsonl")
    try:
        kb.wait_free()
        b.request(op="spawn", name="wayclick", argv=[
            "python3", "-I", "-B", BOX + "/inside.py",
            f"/run/user/{UID}/wctest-bridge.sock"])
        ready = until(lambda: [e for e in jsonl(ev) if e["k"] == "ready"], 40)
        check("the box WayClick opened with sound on",
              ready and ready[0].get("sound"), str(ready))
        kb.wait_grabbed()
        time.sleep(1.0)
        kb.tap(F8)
        time.sleep(5.0)
        kb.tap(F8)
        time.sleep(1.5)
    finally:
        kb.close()
    events = jsonl(ev)
    beeps = [e["n"] for e in events if e["k"] == "beep"]
    check("F8, the 3 s delay, then F8 again ask for the five sounds",
          beeps == ["on", "tick", "tick", "go", "off"], str(beeps))
    lives = [e["live"] for e in events if e["k"] == "state"]
    check("each sound opens a stream and closes it after playing",
          lives and max(lives) >= 1 and lives[-1] == 0, str(lives))
    b.request(op="stop", name="wayclick")
    time.sleep(0.5)
    b.request(op="stop", name="rec")
    time.sleep(0.5)
    segs = segments(os.path.join(b.home, "rec.wav"))
    got = [(round(ms), round(db, 1)) for ms, db in segs]
    check("with Notification Sounds muted, all five come out of the speaker",
          len(segs) == 5, str(got))
    want = [150, 30, 30, 115, 150]
    check("each one whole (no start or end eaten by opening the stream)",
          len(segs) == 5 and all(abs(ms - w) <= 8
                                 for (ms, _), w in zip(segs, want)),
          str(got))
    check("arm and off at the full level of the sound (-1.9 dBFS at 100%)",
          len(segs) == 5 and all(-2.5 <= segs[i][1] <= -1.0
                                 for i in (0, 4)), str(got))
    stored = open(os.path.join(state, "stream-properties")).read()
    mine = [ln for ln in stored.splitlines()
            if ln.startswith("Output/Audio:") and "wayclick" in ln.lower()]
    check("WayClick has its own entry in the mixer, not muted",
          len(mine) == 1 and '"mute":false' in mine[0], str(mine))
    notif = [ln for ln in stored.splitlines()
             if ln.startswith("Output/Audio:media.role:Notification=")]
    check("the user's muted Notification Sounds stay as they were",
          len(notif) == 1 and '"mute":true' in notif[0], str(notif))
finally:
    b.stop()

print(f"\n{sum(RESULTS)}/{len(RESULTS)} passed")
sys.exit(0 if RESULTS and all(RESULTS) else 1)
