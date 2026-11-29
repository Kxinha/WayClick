"""Os sons do atalho de armar, offscreen e isolado (ver harness.py).

Até 1.14.0 o bipe de ligar era um seno de 69 ms com pico em -13,4 dBFS
(medido gravando a saída muda de uma caixa isolada), e com o headset em 50%
sumia no som do jogo. Aqui: cada WAV novo (duração, pico), o volume do menu
Configurações e a config, e o F8 de um teclado falso com o atraso de 3 s
tocando ligar, tique, tique, começar e, no segundo F8, desligar. Nada toca de
verdade: o play do Beeper é trocado por uma lista.

    QT_QPA_PLATFORM=offscreen nice -n 19 dbus-run-session -- \\
        python3 -B tests/t_sounds_ui.py
"""
import json, math, os, sys, time, wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as h                                         # noqa: E402
from harness import a, check                                # noqa: E402
from PySide6.QtWidgets import QApplication                  # noqa: E402

a.CFG = "/tmp/wayclick-test-sounds-ui.json"
with open(a.CFG, "w") as fh:
    json.dump({"sound": True, "language": "en_US", "delay": 3,
               "click_enabled": False, "key_enabled": True,
               "hotkey": "F8", "hotkey_code": 66}, fh)
app = QApplication(sys.argv)
F8 = a.KEYS["F8"]
OLD_ON_PEAK_DB = 20 * math.log10(20000 * 0.35 / 32768)     # 1.14.0: -13,4


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


def wav(path):
    with wave.open(path) as w:
        n, rate = w.getnframes(), w.getframerate()
        data = w.readframes(n)
    vals = [int.from_bytes(data[i:i + 2], "little", signed=True)
            for i in range(0, len(data), 2)]
    loud = [i for i, v in enumerate(vals) if abs(v) > 300]
    ms = (loud[-1] - loud[0]) * 1000 / rate if loud else 0
    peak = max(abs(v) for v in vals) if vals else 0
    return ms, 20 * math.log10(max(peak, 1) / 32768)


# --------------------------------------------------------------- os WAVs --
b = a.Beeper()
got = {n: wav(p) for n, p in b.paths.items()}
check("six sounds, written in a folder of this sound revision",
      sorted(got) == ["go", "moff", "mon", "off", "on", "tick"]
      and all(f"sounds-{a.Beeper.REV}" in p for p in b.paths.values()),
      str(sorted(b.paths.values()))[:200])
for n in ("on", "off", "mon", "moff"):
    ms, db = got[n]
    check(f"'{n}' lasts at least 140 ms and peaks near -2 dBFS",
          ms >= 140 and -3.0 <= db <= -1.0, f"{ms:.0f} ms, {db:.1f} dBFS")
ms, db = got["on"]
check("the arm sound is at least 9 dB above the 1.14.0 one, at 75%",
      db + 20 * math.log10(0.75) - OLD_ON_PEAK_DB >= 9.0,
      f"{db + 20 * math.log10(0.75):.1f} vs {OLD_ON_PEAK_DB:.1f} dBFS")
check("the countdown tick is short and quieter",
      got["tick"][0] < 60 and got["tick"][1] < got["on"][1] - 5,
      str(got["tick"]))
check("'go' has two notes with a gap and sits between",
      100 <= got["go"][0] <= 140 and got["tick"][1] < got["go"][1]
      < got["on"][1] + 0.1, str(got["go"]))
check("the volume is clamped and starts at 75%",
      b.volume == 0.75 and a.Beeper.clamp(500) == 100
      and a.Beeper.clamp(-3) == 5 and a.Beeper.clamp("x") == 75)

# ------------------------------------------------------------ o app ------
kbd = h.fake_keyboard()
mouse = h.fake_mouse()
h.wait_grabbed(a.HUB(), [kbd])
w = a.App()
played = []
w.beeper.play = lambda n: played.append((n, round(time.monotonic(), 3)))
pump(0.3)
acts = w.m_vol.actions()
check("Settings has Sound volume with 25, 50, 75 and 100%, 75 ticked",
      [x.text() for x in acts] == ["25%", "50%", "75%", "100%"]
      and [x.isChecked() for x in acts] == [False, False, True, False])
acts[1].trigger()
pump(0.1)
check("picking 50% sets every sound to 0.5 and plays a sample",
      w.beeper.volume == 0.5 and all(e.volume() == 0.5
                                     for e in w.beeper.effects.values())
      and [p[0] for p in played] == ["on"]
      and [x.isChecked() for x in acts] == [False, True, False, False],
      str(played))
w._save_cfg()
with open(a.CFG) as fh:
    saved = json.load(fh)
check("the volume is saved", saved.get("sound_volume") == 50,
      str(saved.get("sound_volume")))

played.clear()
kbd.tap(F8)
pump(4.0)
names = [p[0] for p in played]
check("F8 with a 3 s delay: arm, a tick each second, then go",
      names == ["on", "tick", "tick", "go"] and w._state == "run",
      f"{played} state {w._state}")
gaps = [round(y[1] - x[1], 2) for x, y in zip(played, played[1:])]
check("about one second apart", all(0.85 <= g <= 1.2 for g in gaps),
      str(gaps))
kbd.tap(F8)
pump(0.3)
check("the second F8 plays the off sound",
      [p[0] for p in played][-1:] == ["off"] and not w.running,
      str(played))

played.clear()
w.delay.setValue(0)
kbd.tap(F8)
pump(0.6)
kbd.tap(F8)
pump(0.3)
check("with no delay only arm and off, no tick and no go",
      [p[0] for p in played] == ["on", "off"], str(played))

played.clear()
w.sound.setChecked(False)
kbd.tap(F8)
pump(0.6)
kbd.tap(F8)
pump(0.3)
check("Sound feedback on hotkey off silences them", played == [],
      str(played))

pt = a.TRANSLATIONS["pt_BR"]
check("Sound volume has its Portuguese text",
      pt.get("Sound volume") == "Volume dos sons")
w.cleanup()
kbd.close()
mouse.close()
sys.exit(h.finish())
