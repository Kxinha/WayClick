"""Fisch without a game, portal or real input. Run with python3 tests/t_fisch.py."""
import json
import os
import tempfile
import threading
from unittest.mock import patch

import numpy as np

tmp = tempfile.TemporaryDirectory()
for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR"):
    os.environ[key] = os.path.join(tmp.name, key)
    os.mkdir(os.environ[key], 0o700)
import harness as h
from harness import a, check

# Simulated events only. Do not attach to devices owned by other test runs.
a.DEVICE_FILTER = b"wayclick-fisch-no-devices"
app = a.QApplication([])
a.CFG = os.path.join(tmp.name, "settings.json")
with open(a.CFG, "w") as stream:
    json.dump({"sound": False, "language": "en_US"}, stream)
w = a.App()
page = w.fisch
check("no Fisch hotkeys outside its page", not page.watchers)
w.tabs.setCurrentWidget(w.roblox)
app.processEvents()
check("Games > Roblox > Fisch", w.roblox.currentWidget() is page
      and w.roblox.tabText(0) == "Fisch" and w.tabs.indexOf(page) == -1
      and "fisch" in w.tabs._haystack(w.tabs.indexOf(w.roblox)))
check("F2 and F3 leave the clicker and recorder keys free",
      set(page.watchers) == {a.KEYS["F2"], a.KEYS["F3"]}
      and not page.claims(w.hk.code) and not page.claims(a.KEYS["F10"]))
with patch.object(page, "toggle") as toggle, patch.object(w, "set_running") as clicker:
    w.watcher.on_key(type("Keyboard", (), {"kbd": True})(), a.KEYS["F8"], 1)
    app.processEvents()
    check("F8 controls only the clicker", clicker.call_count == 1 and not toggle.called)
    page.watchers[a.KEYS["F2"]].pressed.emit()
    app.processEvents()
    check("F2 controls only fishing", toggle.call_count == 1 and clicker.call_count == 1)
page.stop.clear()
page.watchers[a.KEYS["F3"]].pressed.emit()
check("F3 stops fishing", page.stop.is_set())
dialog = a.FischSettings(page, page.cfg)
dialog.fields["key_toggle"].setCurrentText("F8")
dialog.save()
check("reject the clicker shortcut", bool(dialog.note.text()) and not dialog.result())
dialog = a.FischSettings(page, page.cfg)
check("all defaults editable", set(dialog.fields) == set(a.FISCH_DEFAULTS))
dialog.save()
check("all settings round trip", dialog.cfg == a.FISCH_DEFAULTS)
dialog = a.FischSettings(page, page.cfg)
dialog.fields["amoled"].setChecked(True)
dialog.fields["precision"].setChecked(False)
dialog.save()
page.cfg = dialog.cfg
w._set_language("pt_BR")
check("translated and saved", page.start.text() == "Iniciar pesca"
      and w._cfg_state()["fisch"]["amoled"] and not page.cfg["precision"])
page.stop.clear()
check("only fishing requests 60 FPS", page.capture.fps == 60 and a.SCREEN().fps == 10)
page.update_log("cycle", "")
check("cycle counter", page.cycles == 1)
page.clear_count()
check("reset counter", page.cycles == 0)
w.tabs.setCurrentIndex(0)
check("leaving stops and releases shortcuts", page.stop.is_set() and not page.watchers)
w.cleanup()
a.LANG = "en_US"
check("malformed settings fall back safely",
      a.normalize_fisch({"cast_region": [0, 1, 0, 2], "precision": "off",
                         "key_toggle": "KEY_F3"}) == a.FISCH_DEFAULTS)

blank = np.full((480, 800, 3), 65, np.uint8)
cast = blank.copy()
cast[120:230, 450] = cast[120:230, 457] = 0
cast[114:120, 451:457] = (80, 165, 65)
cast[135:230, 451:457] = 235
cast[135:150, 451:457] = np.linspace(110, 150, 6).astype(np.uint8)[None, :, None]
rect = a.fisch_locate(cast, 480)
check("shaded meter detected", rect and .79 < a.fisch_fill(cast, rect) < .85)
peak = a.FischPeak(1., .008)
for i in range(16):
    t = .52 + i * .02
    peak.delay(t, t, t)
check("peak prediction survives obscured top", abs(peak.remaining(.97) - .022) < .005)
reel = blank.copy()
reel[383:417, 320:465] = 241
reel[382:417, 426:434] = a.FISCH_DEFAULTS["fish_rgb"]
narrow = reel.copy()
narrow[383:417, 320:388] = narrow[383:417, 422:465] = 65
narrow[382:417, 426:434] = a.FISCH_DEFAULTS["fish_rgb"]
events = []
stop = threading.Event()


class Input:
    def hold(self, down):
        events.append(down)

    def tap(self, key):
        events.append(key)

    def close(self):
        events.append("closed")


class Screen:
    state = "on"
    users = 0

    def start(self):
        pass

    def acquire(self):
        self.users += 1

    def release(self):
        self.users -= 1

    def frames(self):
        return [a.Frame(next(self.images, blank))]


def report(kind, text):
    if kind == "cycle":
        events.append("cycle")
        stop.set()


screen = Screen()
cfg = dict(a.FISCH_DEFAULTS, start_delay=0, cast_target=.8, shake_start_delay=0,
           reel_end_grace=.015, loop_sleep=.002, shake_timeout=.2, max_fails=1)
runner = a.FischRunner(cfg, screen, report)
track = runner.detect(narrow[381:417], tracking=True)
check("narrow bar tracked only after start", track and track["fish_x"] == 429.5
      and runner.detect(narrow[381:417]) is None)
screen.images = iter([blank, blank, cast, blank, reel, narrow, reel, blank])
runner.run(stop, threading.Event(), Input)
check("cast, Enter, reel, cycle and cleanup",
      events[:4] == [True, False, 28, True] and events[-3:] == [False, "cycle", "closed"]
      and not screen.users, str(events))
events.clear()
stop.clear()
screen.images = iter([blank, blank, np.zeros((80, 80, 3), np.uint8)])
try:
    runner.run(stop, threading.Event(), Input)
except a.VisionError:
    pass
check("lost capture releases held click and portal",
      events == [True, False, "closed"] and not screen.users)
tmp.cleanup()
raise SystemExit(h.finish())
