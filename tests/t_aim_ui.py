"""Mira, recoil e as teclas de ligar e desligar de cada macro, offscreen e
isolado (ver harness.py): só devices falsos "wctest", tudo capturado.

* a mira: valores fora da faixa, o desenho pixel a pixel (cruz, ponto,
  círculo, T, borda, deslocamento), o alcance, a página (campos por forma,
  config salva e relida, idioma);
* o recoil: segurando o esquerdo do mouse falso, o mouse virtual do WayClick
  desce no ritmo pedido; solto, para; frações somam; atraso, limite, só
  mirando, só com o app ativo, a tecla que liga e desliga;
* os macros: a tecla de ligar e desligar de um macro (some do jogo, liga e
  desliga só ele, liga os macros de atalho junto), e o importador com as
  teclas trocadas antes de acrescentar (o F1 de um script vira F3).

    env -u DISPLAY -u WAYLAND_DISPLAY QT_QPA_PLATFORM=offscreen nice -n 19 \\
        dbus-run-session -- python3 -B tests/t_aim_ui.py
"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as h                                         # noqa: E402
from harness import a, check                                # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter          # noqa: E402
from PySide6.QtCore import Qt                               # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog         # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
a.CFG = "/tmp/wayclick-test-aim-ui.json"
with open(a.CFG, "w") as fh:
    json.dump({"sound": False, "language": "en_US", "delay": 0,
               "click_enabled": False}, fh)
app = QApplication(sys.argv)
K = a.KEYS
LEFT, RIGHT = a.BTN["Left"], a.BTN["Right"]


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


# ------------------------------------------------------------ a mira --
n = a.normalize_crosshair({"style": "nope", "color": "red", "size": 9999,
                           "gap": -4, "x": 99999, "toggle_code": a.BTN["Left"],
                           "opacity": 3})
check("bad crosshair values fall back or are clamped",
      n["style"] == "cross" and n["color"] == "#00ff00"
      and n["size"] == a.CROSS_MAX and n["gap"] == 0
      and n["x"] == a.CROSS_OFFSET_MAX and n["toggle_code"] == 0
      and n["opacity"] == 10, n)


def render(c, side=81):
    c = a.normalize_crosshair(c)
    img = QImage(side, side, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    mid = side // 2
    a.paint_crosshair(p, c, mid, mid, a.crosshair_image(c))
    p.end()
    return img, mid


def px(img, x, y):
    return QColor(img.pixel(x, y))


def alpha(img, x, y):
    return QColor.fromRgba(img.pixel(x, y)).alpha()


img, m = render({"style": "cross", "color": "#ff0000", "size": 8,
                 "thickness": 1, "gap": 3, "outline": False})
right = [x - m for x in range(m + 1, m + 20) if alpha(img, x, m)]
check("a 1 px cross with gap 3 and arm 8: the right arm covers pixels 4 to "
      "11 from the center, red", right == list(range(4, 12))
      and px(img, m + 5, m).name() == "#ff0000", right)
check("the gap and the center stay empty, and the arm is 1 px thick",
      not alpha(img, m, m) and not alpha(img, m + 2, m)
      and not alpha(img, m + 5, m + 1) and not alpha(img, m + 5, m - 1))
up = [m - y for y in range(m - 20, m) if alpha(img, m, y)]
check("the other three arms mirror it", sorted(up) == list(range(4, 12))
      and alpha(img, m - 5, m) and alpha(img, m, m + 5))
img, m = render({"style": "t", "size": 8, "thickness": 1, "gap": 3,
                 "outline": False})
check("the T has no top arm", not alpha(img, m, m - 5)
      and alpha(img, m, m + 5) and alpha(img, m + 5, m))
img, m = render({"style": "cross", "size": 6, "thickness": 3, "gap": 0,
                 "outline": True, "outline_px": 1, "color": "#00ff00",
                 "outline_color": "#0000ff"})
check("a 3 px cross with no gap is solid in the middle",
      px(img, m, m).name() == "#00ff00"
      and px(img, m + 1, m + 1).name() == "#00ff00")
check("and its border is 1 px of the border color around it",
      px(img, m + 3, m - 2).name() == "#0000ff"
      and px(img, m + 7, m).name() == "#0000ff"
      and not alpha(img, m + 8, m) and not alpha(img, m + 3, m - 3),
      f"{px(img, m + 3, m - 2).name()} {px(img, m + 7, m).name()}")
img, m = render({"style": "dot", "dot": 3, "outline": False,
                 "color": "#ffffff"})
dots = [(x - m, y - m) for x in range(m - 4, m + 5)
        for y in range(m - 4, m + 5) if alpha(img, x, y)]
check("a 3 px dot is a sharp 3x3 square on the center",
      sorted(dots) == [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)],
      dots)
img, m = render({"style": "circle", "radius": 10, "thickness": 2,
                 "outline": False, "color": "#ffff00"})
check("a circle of radius 10 has its ring at 10 px and is empty inside",
      alpha(img, m + 10, m) > 128 and alpha(img, m, m - 10) > 128
      and not alpha(img, m, m) and not alpha(img, m + 5, m)
      and not alpha(img, m + 13, m))
img, m = render({"style": "cross", "opacity": 50, "outline": False,
                 "color": "#ff0000"})
check("opacity 50% draws it half transparent",
      100 < alpha(img, m + 5, m) < 160, alpha(img, m + 5, m))
c1 = a.normalize_crosshair({"rgb": True, "rgb_s": 4.0})
h1 = a.crosshair_color(c1, 0.0).hue()
h2 = a.crosshair_color(c1, 1.0).hue()
check("RGB turns the hue a quarter of the way in a quarter of the cycle",
      abs(((h2 - h1) % 360) - 90) <= 2, (h1, h2))
pic = "/tmp/wctest-cross.png"
sq = QImage(9, 5, QImage.Format_ARGB32)
sq.fill(QColor("#123456"))
sq.save(pic)
img, m = render({"style": "image", "image": pic, "image_scale": 200})
check("an image is drawn centered, at the chosen scale",
      px(img, m, m).name() == "#123456"
      and alpha(img, m + 8, m) and not alpha(img, m + 10, m)
      and alpha(img, m, m + 4) and not alpha(img, m, m + 6))
r = a.crosshair_reach(a.normalize_crosshair({"size": 8, "gap": 3,
                                             "outline_px": 2}))
check("the window reaches past the arm and the border", 14 <= r <= 16, r)

# --------------------------------------------------------- o recoil --
n = a.normalize_recoil({"down": -5, "every_ms": 0, "side": 500,
                        "toggle_code": a.BTN["Left"]})
check("bad recoil values are clamped", n["down"] == 0.0
      and n["every_ms"] == 1 and n["side"] == 100.0
      and n["toggle_code"] == 0, n)

kbd = h.fake_keyboard()
mouse = h.fake_mouse()
hub = a.HUB()
keep = h.KeepMice()
hub.add(keep)
h.wait_grabbed(hub, [kbd, mouse])
ctl = a.RecoilControl(hub)
ctl.configure({"enabled": True, "down": 2, "every_ms": 10})
check("the recoil control starts and makes its own virtual mouse",
      ctl.start() and ctl.out is not None)
rec = h.Recorder(ctl.out.node)


def hold(seconds, button=LEFT, also=None):
    rec.clear()
    if also:
        mouse.key(also, True)
    mouse.key(button, True)
    time.sleep(seconds)
    mouse.key(button, False)
    hold.up = time.time()
    if also:
        mouse.key(also, False)
    time.sleep(0.1)
    rec.poll()
    ys = [e[2] for e in rec.events if e[0] == 2 and e[1] == 1]
    xs = [e[2] for e in rec.events if e[0] == 2 and e[1] == 0]
    return sum(ys), sum(xs), ys


dy, dx, ys = hold(0.5)
check("holding left pulls down 2 px every 10 ms, about 100 px in 0.5 s",
      80 <= dy <= 104 and dx == 0 and set(ys) == {2}, f"{dy} {set(ys)}")
time.sleep(0.2)
rec.poll()
late = [e for e in rec.events if e[0] == 2 and e[3] > hold.up + 0.02]
check("letting go stops at once (nothing 20 ms after the release)",
      not late, late[:3])
dy, dx, ys = hold(0.3, RIGHT)
check("the right button alone does not pull", dy == 0)
ctl.configure({"enabled": True, "down": 0.5, "side": -0.25, "every_ms": 10})
dy, dx, ys = hold(0.5)
check("fractions add up: 0.5 every 10 ms is 1 px every 20 ms, and -0.25 "
      "sideways is 1 px left every 40 ms", 20 <= dy <= 26
      and -13 <= dx <= -10 and set(ys) == {1}, f"{dy} {dx}")
ctl.configure({"enabled": True, "down": 2, "every_ms": 10, "delay_ms": 200})
dy, dx, ys = hold(0.4)
check("with a 200 ms delay only the second half pulls", 30 <= dy <= 44, dy)
ctl.configure({"enabled": True, "down": 2, "every_ms": 10, "for_ms": 150})
dy, dx, ys = hold(0.5)
check("stop pulling after 150 ms", 24 <= dy <= 34, dy)
ctl.configure({"enabled": True, "down": 2, "every_ms": 10, "aim": True})
dy, _x, _y = hold(0.3)
dy2, _x, _y = hold(0.3, also=RIGHT)
check("only while aiming: nothing without the right button, pulls with it",
      dy == 0 and dy2 >= 40, (dy, dy2))
ctl.configure({"enabled": True, "down": 2, "every_ms": 10})
ctl.allowed = False
dy, _x, _y = hold(0.3)
ctl.allowed = True
check("another app active: no pull", dy == 0, dy)
ck = h.clone_of(hub, mouse)
ck.clear()
mouse.move(7)
mouse.key(LEFT, True)
time.sleep(0.05)
mouse.key(LEFT, False)
time.sleep(0.05)
ck.poll()
check("the real mouse is not touched: its move and click still reach the "
      "desktop as they were", any(e[:3] == (2, 0, 7) for e in ck.events)
      and any(e[:3] == (1, LEFT, 1) for e in ck.events)
      and not any(e[0] == 2 and e[1] == 1 for e in ck.events), ck.events)
ctl.close()
hub.remove(keep)

# ------------------------------------------------- a janela do app --
w = a.App()
w.sound.setChecked(False)
pump(0.3)
names = [w.tabs.tabText(i) for i in range(w.tabs.count())]
check("the Crosshair and Recoil pages are in the list",
      "Crosshair" in names and "Recoil" in names, names)
cp, rp = w.cross_page, w.recoil_page
check("nothing shows and nothing pulls at first",
      not cp.enabled.isChecked() and not cp.visible_now()
      and not rp.enabled.isChecked()
      and (rp.ctl is None or not rp.ctl._on))
cp.style.setCurrentIndex(cp.style.findData("circle"))
pump(0.05)
check("a circle shows its radius and hides the arm and the gap",
      cp.lbl["radius"].isVisibleTo(cp) and not cp.lbl["size"].isVisibleTo(cp)
      and not cp.lbl["gap"].isVisibleTo(cp)
      and not cp.lbl["image"].isVisibleTo(cp))
cp.style.setCurrentIndex(cp.style.findData("cross_dot"))
cp.size.setValue(12)
cp.off_x.setValue(-30)
cp.off_y.setValue(15)
cp.rgb.setChecked(True)
cp.enabled.setChecked(True)
pump(0.1)
check("turning it on shows the overlay (offscreen: a plain window)",
      cp.visible_now())
check("RGB animates the overlay and greys out the color",
      cp.overlay.timer.isActive() and not cp.color.isEnabled())
ov = cp.overlay
check("the overlay sits at the center plus the offset",
      ov.cfg["x"] == -30 and ov.cfg["y"] == 15
      and ov.width() == 2 * ov.reach + 1)
cp.only_full.setChecked(True)
pump(0.1)
check("only in full screen with no active window known: still shows and "
      "says why (no KDE here)", cp.visible_now() or not cp.err.isHidden())
cp.only_full.setChecked(False)

rp.down.setValue(3.5)
rp.every.setValue(7)
rp.toggle.set_key(K["F10"], "F10")
pump(0.05)
check("the rate under the fields is per second", "500" in rp.rate.text(),
      rp.rate.text())
rp.enabled.setChecked(True)
pump(0.6)
check("turning the recoil on starts its control",
      rp.ctl is not None and rp.ctl._on and rp.ctl.cfg["down"] == 3.5
      and rp.ctl.cfg["every_ms"] == 7)
ck = h.clone_of(w.watcher.hub, kbd)
ck.clear()
kbd.tap(K["F10"])
pump(0.15)
ck.poll()
check("its hotkey turns it off and the game never sees F10",
      not rp.enabled.isChecked() and not rp.ctl._on
      and not ck.keys(K["F10"]), ck.keys())
kbd.tap(K["F10"])
pump(0.6)
check("and on again", rp.enabled.isChecked() and rp.ctl._on)
cp.toggle.set_key(K["F11"], "F11")
pump(0.05)
kbd.tap(K["F11"])
pump(0.15)
check("the crosshair hotkey hides it", not cp.enabled.isChecked()
      and not cp.visible_now())
kbd.tap(K["F11"])
pump(0.15)
check("and shows it again", cp.enabled.isChecked() and cp.visible_now())

w._save_cfg()
with open(a.CFG) as fh:
    saved = json.load(fh)
check("both are saved in the config",
      saved["crosshair"]["style"] == "cross_dot"
      and saved["crosshair"]["x"] == -30 and saved["crosshair"]["rgb"]
      and saved["crosshair"]["toggle_code"] == K["F11"]
      and saved["recoil"]["down"] == 3.5 and saved["recoil"]["enabled"]
      and saved["recoil"]["toggle_code"] == K["F10"])

# ------------------------------- macros: tecla de ligar e desligar --
m1 = a.normalize_macro({"name": "E", "code": K["F1"], "mode": "toggle",
                        "steps": [{"op": "tap", "code": K["E"]}],
                        "switch": K["F2"]})
m2 = a.normalize_macro({"name": "Q", "code": K["F3"], "mode": "toggle",
                        "steps": [{"op": "tap", "code": K["Q"]}]})
check("a macro keeps its on/off hotkey, and one without it has no key",
      m1.get("switch") == K["F2"] and "switch" not in m2)
check("a mouse button is not an on/off hotkey",
      "switch" not in a.normalize_macro({"switch": LEFT}))
w.macros = [m1, m2]
w._fill_macros()
w._apply_macros()
pump(0.3)
check("the list shows it", "on/off: F2" in w.macro_list.item(0).text(),
      w.macro_list.item(0).text())
ck.clear()
kbd.tap(K["F2"])
pump(0.2)
ck.poll()
check("F2 turns only that macro off, and the game never sees F2",
      not w.macros[0]["enabled"] and w.macros[1]["enabled"]
      and w.macro_list.item(0).checkState() == Qt.Unchecked
      and not ck.keys(K["F2"]), ck.keys())
w.macro_box.setChecked(False)
pump(0.1)
kbd.tap(K["F2"])
pump(0.2)
check("F2 turns it on again even with the hotkey macros off, and turns "
      "those on too", w.macros[0]["enabled"] and w.macro_box.isChecked())
w.macros[1].update(code=K["F2"], key="F2")
w._fill_macros()
check("an on/off key that is also a macro hotkey is warned about",
      "F2 turns a macro on and off" in w.macro_clash.text(),
      w.macro_clash.text())
w.macros[1].update(code=K["F3"], key="F3")
w._fill_macros()

dlg = a.MacroDialog(w, m1)
check("the macro editor shows the on/off hotkey",
      dlg.switch.code == K["F2"] and dlg.switch_clear.isEnabled())
dlg.switch_clear.click()
check("and × clears it", "switch" not in dlg.macro())
dlg.switch.set_key(K["F6"])
check("and a new one is kept", dlg.macro()["switch"] == K["F6"])
dlg.deleteLater()

# ----------------------------------- importar com as teclas trocadas --
src = "/tmp/wctest-import-keys.ahk"
with open(src, "w") as fh:
    fh.write("F1::Suspend\nF2::\nLoop {\n  Send {Space}\n  Sleep 100\n}\n"
             "return\n")
imp = a.import_ahk_file(src)
dlg = a.ImportDialog(w, imp, src, 10)
rows = dlg.rows
check("the import shows one row per macro and the script's Suspend key",
      len(rows) == 1 and rows[0][1].code == K["F2"]
      and dlg.sus.code == K["F1"])
rows[0][1].set_key(K["F3"], "F3")
rows[0][2].set_key(K["F4"], "F4")
dlg.sus.set_key(K["F9"], "F9")
dlg.apply()
check("the keys picked there go to the macro and to the Suspend",
      imp.macros[0]["code"] == K["F3"] and imp.macros[0]["key"] == "F3"
      and imp.macros[0]["switch"] == K["F4"]
      and imp.suspend[0] == K["F9"], (imp.macros[0], imp.suspend))
imp2 = a.import_ahk_file(src)
dlg2 = a.ImportDialog(w, imp2, src, 10)
dlg2.apply()
check("untouched, the script's keys stay as they were",
      imp2.macros[0]["code"] == K["F2"] and "switch" not in imp2.macros[0]
      and imp2.suspend[0] == K["F1"])

# ------------------------------------------------------------ idioma --
a.LANG = "pt_BR"
w.retranslate()
names = [w.tabs.tabText(i) for i in range(w.tabs.count())]
check("in Portuguese the pages are Mira and Recoil",
      any("Mira" in n for n in names) and any("Recoil" in n for n in names)
      and cp.enabled.text() == "Mostrar a mira", (names, cp.enabled.text()))
a.LANG = "en_US"

w.cleanup()
check("closing hides the crosshair and stops the recoil",
      not cp.visible_now() and not rp.ctl._on)
kbd.close()
mouse.close()
sys.exit(h.finish())
