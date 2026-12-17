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
check("all settings round trip", dialog.cfg == {**a.FISCH_DEFAULTS, **a.FISCH_EXTRA})
dialog = a.FischSettings(page, page.cfg)
dialog.fields["theme"].setCurrentIndex(dialog.fields["theme"].findData("amoled"))
dialog.fields["precision"].setChecked(False)
dialog.save()
page.cfg = dialog.cfg
w._set_language("pt_BR")
check("translated and saved", page.start.text() == "Iniciar pesca"
      and w._cfg_state()["fisch"]["theme"] == "amoled" and not page.cfg["precision"])
check("legacy AMOLED setting", a.normalize_fisch({"amoled": True})["theme"] == "amoled")
check("preserve marked area", a.normalize_fisch({"cast_mode": "manual",
      "cast_region": [.26, .12, .48, .76]})["cast_region"] == [.26, .12, .48, .76])
page.infinite.setChecked(False)
page.limit.setValue(3)
check("session limit saved", not page.cfg["infinite"] and page.cfg["cycle_limit"] == 3)
editor = a.FischPresetEditor(page)
editor.name.setText("Coral")
editor.set_area([.1, .2, .55, .12])
editor.save()
profile = a.FischRunner(page.cfg, None, lambda *_: None)
check("custom track saved", page.cfg["rod"] == "custom:Coral"
      and profile.reel_region() == [.1, .2, .55, .12])
editor = a.FischPresetEditor(page, "custom:Coral")
editor.reset_area.click()
editor.save()
check("custom track reset", "reel_region" not in page.cfg["presets"]["custom:Coral"])
items = a.FischHotbarDialog(page)
items.rows["2"][1].setChecked(True)
items.save()
page.update_log("item", "2")
check("hotbar settings and counter saved", page.cfg["hotbar"]["slots"]["2"]["used"] == 1
      and page.cfg["hotbar"]["slots"]["2"]["enabled"])


def settle():
    for _ in range(5):
        app.processEvents()


wrap_rows = (page.cycle_row, page.rod_row)
w.show()
w.resize(1100, 700)
settle()
check("Fisch rows stay on one line in a wide window",
      not any(r.stacked for r in wrap_rows)
      and all(r.right.y() == r.left.y() for r in wrap_rows))
w.resize(470, 700)
settle()
check("and wrap instead of widening a narrow window", w.width() < 520
      and all(r.stacked and r.right.y() > r.left.y()
              and r.right.geometry().right() <= r.width() for r in wrap_rows), str(w.width()))
w.resize(1100, 700)
settle()
check("and join again when it widens", not any(r.stacked for r in wrap_rows))
w.hide()
w._set_language("en_US")
slots = a.FischHotbarDialog(page).findChild(a.QWidget, "slots").layout()
heads = [slots.itemAtPosition(0, col).widget().caption.text() for col in range(7)]
check("hotbar columns in English",
      heads == ["Slot", "Enabled", "Minutes", "Seconds", "Limit", "Uses", "Reset"], str(heads))
w._set_language("pt_BR")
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
                         "key_toggle": "KEY_F3"}) == {**a.FISCH_DEFAULTS, **a.FISCH_EXTRA})

blank = np.full((480, 800, 3), 65, np.uint8)
cast = blank.copy()
cast[120:230, 450] = cast[120:230, 457] = 0
cast[114:120, 451:457] = (80, 165, 65)
cast[135:230, 451:457] = 235
cast[135:150, 451:457] = np.linspace(110, 150, 6).astype(np.uint8)[None, :, None]
rect = a.fisch_locate(cast, 480)
check("shaded meter detected", rect and .79 < a.fisch_fill(cast, rect) < .85)

def meter(x, y, width, height, filled):
    # O cenário escuro continua abaixo da barra e confunde a busca pelas bordas.
    frame = np.full((820, 921, 3), 35, np.uint8)
    frame[y:y+height, x:x+width+2] = 0
    frame[y:y+height, x+1:x+width+1] = 62
    frame[y:y+width, x:x+width+2] = (80, 160, 65)
    frame[y+height-filled:y+height, x+1:x+width+1] = 235
    return frame


near = meter(744, 261, 20, 457, 318)
far = meter(566, 357, 7, 173, 156)
near_rect = (745, 261, 765, 718)
far_rect = (567, 357, 574, 530)
check("near camera on a dark background", a.fisch_locate(near, 1080) == near_rect)
check("far camera on a dark background", a.fisch_locate(far, 1080) == far_rect)
check("zoom reacquires the meter in the same frame",
      a.fisch_track(near, 1080, far_rect) == near_rect
      and a.fisch_track(far, 1080, near_rect) == far_rect)
check("do not track the old position after losing the meter",
      a.fisch_track(np.full_like(near, 35), 1080, near_rect) is None)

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
cfg = dict(a.FISCH_DEFAULTS, rod="normal", start_delay=0, cast_target=.8, shake_start_delay=0,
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


class KWin:
    h, w = blank.shape[:2]

    def __init__(self, offset):
        self.closed = False
        self.regions = []
        self.images = iter([cast, blank, reel, narrow, reel, blank])

    def grab_region(self, region):
        self.regions.append(region)
        x, y, width, height = region
        x, y = int(x * self.w), int(y * self.h)
        img = next(self.images, blank)
        return img[y:y + int(height * self.h), x:x + int(width * self.w)]

    def close(self):
        self.closed = True


with patch.dict(os.environ, XDG_CURRENT_DESKTOP="KDE"):
    stop.clear()
    events.clear()
    direct = KWin((0, 0))
    with patch.object(a, "FischKWin", return_value=direct), patch.object(
            screen, "start", side_effect=AssertionError("portal started")):
        runner.run_desktop(stop, threading.Event(), False, Input)
    check("KWin reads only the cast and reel regions during fishing",
          direct.regions[0] == cfg["cast_region"]
          and all(r == cfg["reel_region"] for r in direct.regions[1:])
          and direct.closed and events[-3:] == [False, "cycle", "closed"])
    stop.clear()
    events.clear()
    with patch.object(a, "FischKWin", side_effect=ImportError("dbus")):
        screen.images = iter([blank, blank, cast, blank, reel, narrow, reel, blank])
        runner.run_desktop(stop, threading.Event(), False, Input)
    check("portal fallback without dbus-python", events[-2:] == ["cycle", "closed"]
          and not screen.users)
    stop.clear()
    events.clear()
    with patch.object(a, "FischKWin", return_value=direct), patch.object(
            direct, "grab_region", side_effect=a.VisionError("lost")), patch.object(
            screen, "start", side_effect=AssertionError("restarted after failure")):
        try:
            runner.run_desktop(stop, threading.Event(), False, Input)
        except a.VisionError:
            pass
    check("lost KWin frame releases button without a second cast",
          events == [True, False, "closed"] and runner.kwin is None)
    with patch.object(a, "FischKWin") as backend, patch.object(
            stop, "wait", return_value=True) as wait:
        runner.run_desktop(stop, threading.Event(), True, Input)
        check("cancelling button delay opens no devices",
              wait.call_args.args == (cfg["start_delay"],) and not backend.called)

pink = np.zeros((78, 400, 3), np.uint8)
pink[18:59, 130:186] = [206, 180, 200]
pink[7:69, 142:150] = a.FISCH_DEFAULTS["fish_rgb"]
for rod in ("general", "merlin", "custom:Rose"):
    config = dict(a.FISCH_DEFAULTS, rod=rod, presets={
        "custom:Rose": {"rgb": [240, 240, 240], "end": [206, 180, 200], "tol": 4}})
    result = a.FischRunner(config, None, report).detect(pink)
    check("shrinking pink bar " + rod, result and result["fish_x"] == 145.5
          and result["bar_r"] - result["bar_l"] == 55)

hotbar = a.fisch_hotbar_defaults()
hotbar["immediate"] = True
hotbar["slots"]["2"].update(enabled=True, limit=1)
hotbar["slots"]["3"].update(enabled=True, limit=1)
events.clear()
stop.clear()
limited = a.FischRunner(dict(cfg, infinite=False, cycle_limit=2, hotbar=hotbar),
                        screen, lambda kind, text: events.append((kind, text)))
limited.kwin = object()
with patch.object(limited, "cast", side_effect=[True, True, False]) as cast_action, patch.object(
        limited, "shake", return_value=True), patch.object(limited, "reel", return_value=True), patch.object(
        stop, "wait", return_value=False), patch.object(Input, "tap", lambda self, key, delay: events.append(key)):
    limited._fish(stop, threading.Event(), Input)
check("two items, then rod", [e for e in events if type(e) is int] == [3, 4, 2]
      and events.count(("item", "2")) == events.count(("item", "3")) == 1
      and [e for e in events if type(e) is bool] == [True, False, True, False])
check("limit prevents another cast", cast_action.call_count == 2
      and events.count(("cycle", "")) == 2 and events[-1] == "closed")

# The band fades into the track. The marker is outside the moving bar.
metal = np.full((106, 806, 3), 15, np.uint8)
gradient = np.interp(np.arange(48), [0, 3, 8, 20, 33, 47], [100, 105, 85, 135, 72, 15])
metal[30:78, 230:570] = gradient[:, None, None]
general = a.FischRunner(dict(cfg, rod="general"), None, report)
check("metallic reflection alone is not a fish", general.detect(metal) is None)
metal[15:91, 666:674] = 195
editor = a.FischPresetEditor(page)
editor.custom_marker.setChecked(True)
editor.marker_tol.setValue(7)
preview = a.FischSkinPreview(editor, metal)
for label, result in [("general", general.detect(metal)), ("preview", preview.result)]:
    check("metallic bar and independent marker " + label, result
          and abs(result["bar_c"] - 400) < 3 and abs(result["fish_x"] - 670) < 2)
preview.close()
preset = editor.values()
a.fisch_validate_presets({"custom:Metal": preset})
check("shape and marker settings", preset["shapes"] and preset["fish_tol"] == 7)
check("legacy color-only preset", general.detect_preset(
    metal, dict(rgb=[241]*3, end=None, tol=10)) is None)
check("fullscreen extension respects calibration",
      general.capture_region()[3] > general.reel_region()[3]
      and general.preset_region(dict(preset, reel_region=[.1,.2,.5,.12])) == [.1,.2,.5,.12])

page.clear_count()
with patch.object(a.time, "monotonic", return_value=160.):
    page.update_log("started", "100")
    page.update_log("cycle", "")
    page.done()
check("active time and rate", "00:01:00" in page.stats.text()
      and "1.00" in page.stats.text().replace(",", "."))
page.clear_count()
check("reset clears time and rate", not page.active_seconds and not page.cycles)

events.clear()
stop.clear()
late = a.FischRunner(dict(cfg, max_fails=2, infinite=False, cycle_limit=2),
                     None, lambda k, v: events.append(k))
late.kwin = object()
with patch.object(late, "cast", side_effect=[True, a.FISCH_NO_RISE]) as launch, patch.object(
        late, "shake", return_value=True) as shake, patch.object(
        late, "reel", return_value=True), patch.object(
        late, "grab_region", return_value=reel[381:417]), patch.object(stop, "wait", return_value=False):
    late._fish(stop, threading.Event(), Input)
check("resume late minigame without another cast or long shake",
      events.count("cycle") == 2 and launch.call_count == 2 and shake.call_count == 1)

tmp.cleanup()
raise SystemExit(h.finish())
