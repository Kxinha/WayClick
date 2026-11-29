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
import array, inspect, json, math, os, sys, time, wave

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
# 1.14.1 tocava pelo QSoundEffect, que no Qt 6.12 sai como Notification e
# o WirePlumber muta junto com "Sons de notificação" do KDE
check("it plays through a QAudioSink, never a QSoundEffect",
      b._qt is not None and b._qt[3].__name__ == "QAudioSink"
      and "QSoundEffect(" not in inspect.getsource(a.Beeper),
      str(b._qt))
check("stereo, the same on both sides (mono came 6 dB lower in the box)",
      b.format.channelCount() == 2 and len(b.pcm["on"]) % 2 == 0
      and b.pcm["on"][0::2] == b.pcm["on"][1::2]
      and max(b.pcm["on"]) > 20000)
b.set_volume(100)
FULL_ON = max(abs(v) for v in array.array("h", b.scaled("on")))
tail = b.pcm["on"][-int(a.Beeper.RATE * a.Beeper.TAIL_MS / 1000) * 2:]
check("each sound ends in silence, so stopping its stream cuts nothing",
      tail and not any(tail), str(len(tail)))
b.set_volume(75)
check("75% scales the samples, 100% leaves them as they are",
      abs(max(abs(v) for v in array.array("h", b.scaled("on")))
          - FULL_ON * 0.75) <= 2 and FULL_ON == max(
          abs(v) for v in array.array("h", b.pcm["on"])), str(FULL_ON))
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
t0 = time.monotonic()
w.beeper._qt[4].defaultAudioOutput()
dt = (time.monotonic() - t0) * 1000
# a primeira pergunta leva uns 600 ms: no primeiro F8 travaria a janela
check("the sound output is looked up right after opening, not on the first F8",
      w.beeper.warm and dt < 50, f"{dt:.1f} ms")
acts = w.m_vol.actions()
check("Settings has Sound volume with 25, 50, 75 and 100%, 75 ticked",
      [x.text() for x in acts] == ["25%", "50%", "75%", "100%"]
      and [x.isChecked() for x in acts] == [False, False, True, False])
acts[1].trigger()
pump(0.1)
half = max(abs(v) for v in array.array("h", w.beeper.scaled("on")))
check("picking 50% halves the samples and plays a sample",
      w.beeper.volume == 0.5 and abs(half - FULL_ON / 2) <= 2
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
