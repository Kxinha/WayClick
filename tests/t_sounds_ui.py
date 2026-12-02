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
check("the arm sound at 100% is at least 9 dB above the 1.14.0 one",
      db - OLD_ON_PEAK_DB >= 9.0, f"{db:.1f} vs {OLD_ON_PEAK_DB:.1f} dBFS")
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
b.set_volume(50)
# 1.15.0: a curva é cúbica como a do PipeWire (o mixer do KDE); 25% linear
# (-12 dB) ainda soava alto num headset
peak50 = max(abs(v) for v in array.array("h", b.scaled("on")))
check("50% follows the PipeWire cubic curve (-18 dB), 100% is untouched",
      abs(peak50 - FULL_ON * 0.125) <= 2 and FULL_ON == max(
          abs(v) for v in array.array("h", b.pcm["on"])),
      f"{peak50} of {FULL_ON}")
b.set_volume(25)
db25 = 20 * math.log10(max(abs(v) for v in array.array(
    "h", b.scaled("on"))) / 32768)
check("25% is now about -36 dB under full, far below the old 25%",
      -40.5 <= db25 - db <= -35.5, f"{db25:.1f} dBFS, full {db:.1f}")
check("the volume is clamped to 0..100 and starts at 50%",
      a.Beeper().percent == 50 and a.Beeper.clamp(500) == 100
      and a.Beeper.clamp(-3) == 0 and a.Beeper.clamp("x") == 50)
z = a.Beeper(0)
z.warm = True
z._qt, z.player = None, "/bin/false-player-should-not-run"
z.play("on")
check("0% plays nothing at all (not even a silent stream)",
      z.percent == 0 and not z.live)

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
sl = w.vol_slider
check("Settings > Sound volume holds a 0 to 100 slider at 50%",
      len(acts) == 1 and isinstance(acts[0], a.QWidgetAction)
      and sl.minimum() == 0 and sl.maximum() == 100 and sl.value() == 50
      and w.vol_label.text() == "50%"
      and w.m_vol.title() == "Sound volume  (50%)", w.m_vol.title())
sl.setSliderDown(True)
for v in range(50, 19, -3):
    sl.setValue(v)
pump(0.4)
check("dragging changes the volume at once but plays nothing yet",
      played == [] and w.sound_volume == 20 and w.beeper.percent == 20
      and w.vol_label.text() == "20%", str(played))
sl.setSliderDown(False)
sl.sliderReleased.emit()
pump(0.4)
check("letting go plays one sample", [p[0] for p in played] == ["on"],
      str(played))
played.clear()
for v in (21, 22, 23):              # teclado ou roda: passos soltos
    sl.setValue(v)
    pump(0.05)
pump(0.4)
check("keyboard steps play one sample after they stop",
      [p[0] for p in played] == ["on"] and w.sound_volume == 23,
      str(played))
peak = max(abs(v) for v in array.array("h", w.beeper.scaled("on")))
check("the samples follow the slider",
      abs(peak - FULL_ON * 0.23 ** 3) <= 2, f"{peak}")
sl.setValue(0)
pump(0.4)
check("0 reads Off", w.vol_label.text() == "Off"
      and w.beeper.percent == 0, w.vol_label.text())
sl.setValue(37)
pump(0.4)
w._save_cfg()
with open(a.CFG) as fh:
    saved = json.load(fh)
check("the volume is saved", saved.get("sound_volume") == 37,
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
      pt.get("Sound volume") == "Volume dos sons"
      and pt.get("Off") == "Desligado")
w.cleanup()
kbd.close()
mouse.close()
sys.exit(h.finish())
