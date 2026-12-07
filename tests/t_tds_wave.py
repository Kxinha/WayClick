"""As estratégias por onda do Tower Defense (o jeito do Tower Defense
Macro) sem compositor: as 16 prontas e os créditos, a normalização, o
arquivo .wayclick, a conta dos lugares na tela da Doca, o alinhamento pela
foto do mapa e a aba com elas. Nenhum KWin sobe, nenhum device é criado,
nada sai para a rede e tudo vive num diretório temporário.

    env -u DISPLAY -u WAYLAND_DISPLAY QT_QPA_PLATFORM=offscreen nice -n 19 \\
        dbus-run-session -- python3 -B tests/t_tds_wave.py
"""
import json, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="wctest-tds-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "data")
RT = os.path.join(TMP, "rt")
os.makedirs(RT, mode=0o700)
os.environ["XDG_RUNTIME_DIR"] = RT
import harness as h                                         # noqa: E402
from harness import a, check                                # noqa: E402
import numpy as np                                          # noqa: E402
from PySide6.QtWidgets import QApplication                  # noqa: E402

a.CFG = os.path.join(TMP, "wayclick.json")
with open(a.CFG, "w") as fh:
    json.dump({"sound": False, "language": "en_US"}, fh)
app = QApplication(sys.argv)
a.LANG = "en_US"

# ----------------------------------------------------- as prontas --
b = a.tds_builtin()
check("16 ready strategies come with WayClick", len(b) == 16, len(b))
check("all by wave, each with a timeline and towers",
      all(s["kind"] == "wave" and s["timeline"]
          and any(t["points"] for t in s["towers"]) for s in b))
owners = {s["credits"]["owner"] for s in b}
check("the credits keep who made them",
      {"SirLuxi", "Its_mia", "Sphrine", "SakNight", "Rainy", "Trix"}
      <= owners, sorted(owners))
check("each has its map photo for lining up the view",
      all(a.tds_ref_gray(s["ref"]) is not None for s in b))
check("every action points at a spot that exists",
      all(a_["point"] < len(s["towers"][a_["tower"]]["points"])
          for s in b for a_ in s["timeline"]))
check("spots are inside the 954x815 view",
      all(0 <= x <= 954 and 0 <= y <= 815 for s in b for t in s["towers"]
          for x, y in t["points"]))
pre = [x for x in b[1]["timeline"] if x["wave"] == 0]
check("towers before Ready are wave 0", pre and all(x.get("pre")
                                                    for x in pre), pre)
again = [a.normalize_tower_strategy(json.loads(json.dumps(s))) for s in b]
check("normalizing twice changes nothing", again == b)
n = a.normalize_tower({"strategies": b})
check("they fit in the tab settings", len(n["strategies"]) == 16)
data, missing = a.export_tower(b[5], {})
s2, _fill, notes = a.import_tower(json.loads(json.dumps(data)), {},
                                  folder=os.path.join(TMP, "img"))
check("a .wayclick file keeps the waves, the game and the credits",
      s2["timeline"] == b[5]["timeline"] and s2["game"] == b[5]["game"]
      and s2["credits"] == b[5]["credits"] and s2["ref"] == b[5]["ref"])
bad = a.normalize_tower_strategy({
    "kind": "wave", "towers": [{"name": "X", "points": [[10, 10]]}],
    "timeline": [{"wave": 1, "do": "place", "tower": 0, "point": 3},
                 {"wave": 2, "do": "upgrade", "tower": 0, "point": 0,
                  "count": 99, "path": "weird"},
                 {"wave": 3, "do": "explode", "tower": 0, "point": 0}],
    "game": {"win": "nope"}, "ref": "<script>"})
check("a broken strategy is cleaned up",
      bad["timeline"] == [{"wave": 2, "do": "upgrade", "tower": 0,
                           "point": 0, "count": 10, "path": "top"}]
      and bad["game"]["win"] == "play_again" and bad["ref"] == "",
      bad["timeline"])

# ------------------------------------------------- a conta da tela --
x, y = a.tds_to_screen((477, 407.5), 1280, 720)
check("the middle of the view is the middle of the Dock",
      (round(x), round(y)) == (640, 360))
x, y = a.tds_to_screen((477 + 815, 407.5), 1600, 900)
check("a view height to the right is a Dock height to the right",
      (round(x), round(y)) == (800 + 900, 450))
x2, y2 = a.tds_to_screen((477, 407.5), 1280, 720, (0.05, -0.1))
check("the shift found moves every spot",
      (round(x2), round(y2)) == (640 + 36, 360 - 72))

# ---------------------------------------- o alinhamento pela foto --
rng = np.random.default_rng(7)
blocks = rng.integers(0, 255, (90, 160, 3)).astype(np.uint8)
world = blocks.repeat(8, 0).repeat(8, 1)            # 720x1280
other = rng.integers(0, 255, (90, 160, 3)).astype(np.uint8) \
    .repeat(8, 0).repeat(8, 1)
ref = world[:, 640 - 421:640 + 421][..., 1]          # a foto, 842x720
moved = np.roll(np.roll(world, 36, 1), -18, 0)
du, dv, votes = a.tds_shift(ref, moved)
check("the photo finds how far the view moved",
      abs(du * 720 - 36) <= 4 and abs(dv * 720 + 18) <= 4 and votes >= 3,
      (du * 720, dv * 720, votes))
du, dv, votes = a.tds_shift(ref, other)
check("and says so when the map is another one", votes < 3, votes)

# ------------------------------------ a estratégia do mapa sorteado --
import base64                                                # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray, QIODevice    # noqa: E402
from PySide6.QtGui import QImage                             # noqa: E402


def jpeg(gray):
    g = np.ascontiguousarray(gray)
    img = QImage(g.data, g.shape[1], g.shape[0], g.shape[1],
                 QImage.Format_Grayscale8).scaled(234, 200)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "JPG", 90)
    return base64.b64encode(bytes(ba)).decode()


def strat(sid, name, ref, mode="easy"):
    return {"id": sid, "name": name, "kind": "wave", "ref": ref,
            "game": {"difficulty": mode}, "timeline": []}


class Stub:
    MIN_VOTES = a.TdsRunner.MIN_VOTES
    _match_ref = a.TdsRunner._match_ref
    _other_for_map = a.TdsRunner._other_for_map


frame = a.TdsEyes(moved)
here, there = jpeg(ref), jpeg(other[:, 219:1061][..., 1])
mine = strat("a", "Wrong map", there)
st = Stub()
st.plan = {"strategies": [mine, strat("b", "Other mode", here, "molten"),
                          strat("c", "Right map", here)]}
check("the photo of the chosen strategy says the map is another one",
      st._match_ref(mine, frame) is None)
got, why = st._other_for_map(mine, frame)
check("the strategy of the same mode with this map's photo takes the match",
      got is not None and got[0]["name"] == "Right map" and not why,
      (got and got[0]["name"], why))
st.plan["strategies"].pop()
got, why = st._other_for_map(mine, frame)
check("one of another mode is only told, not played",
      got is None and "Other mode" in why, why)

# ------------------------------------------- a torre na mão na neve --
snow = np.full((720, 1280, 3), 232, np.uint8)
check("snow with nothing in hand is not a tower in hand",
      not a.TdsEyes(snow).hand(560, 418))
for i in range(4):                       # Local, Girar, Cancelar, Rápida
    y0 = 418 + 27 + 33 * i
    snow[y0:y0 + 22, 573:660] = (52, 52, 54)
    snow[y0 + 3:y0 + 19, 577:593] = 240
check("the Local / Rotate / Cancel panel says a tower is in hand",
      a.TdsEyes(snow).hand(560, 418))

# ------------------------------------- "Você não pode colocar aqui" --
grass = np.full((720, 1280, 3), (70, 140, 60), np.uint8)
grass[100:300, 520:760] = (240, 90, 90)          # o caminho vermelho
check("the red path is not a can't-place line",
      a.TdsEyes(grass).nope() == 0)
for y0 in (124, 144):
    grass[y0:y0 + 6, 565:715] = (230, 20, 20)
check("each can't-place line is counted",
      a.TdsEyes(grass).nope() == 2, a.TdsEyes(grass).nope())

# ------------------------------------------------------- a aba --
dock = a.DOCK()
dock.state = "off"
tab = a.TowerTab({}, dock)
tab._add_builtin(a.tds_builtin())
check("the ready strategies go into the list",
      tab.strat.count() == 17, tab.strat.count())
tab.strat.setCurrentIndex(tab.strat.findText("Frost Simplicity"))
s = tab._strategy()
check("one of them shows its waves in the timeline",
      tab.timeline.count() == len(s["timeline"])
      and tab.timeline.item(0).text().startswith("before Ready"),
      tab.timeline.item(0).text())
check("and its credits",
      "Rainy" in tab.credits.text() and not tab.credits.isHidden())
check("it is not edited by hand (spots are of the TDM view)",
      not tab.b_add.isEnabled() and not tab.b_rec.isEnabled()
      and not tab.tower_rows[0][3].isEnabled())
tab._add_builtin(a.tds_builtin()[:1])
check("adding one again replaces it instead of doubling",
      tab.strat.count() == 17)
tab.strat.setCurrentIndex(0)
check("a strategy of yours still has the credits hidden",
      tab.credits.isHidden() and tab.b_add.isEnabled())
a.LANG = "pt_BR"
tab.retranslate()
tab.strat.setCurrentIndex(tab.strat.findText("Frost Simplicity"))
check("in Portuguese too",
      tab.timeline.item(0).text().startswith("antes do Pronto")
      and "estratégia de" in tab.credits.text(),
      tab.timeline.item(0).text())
a.LANG = "en_US"
tab.shutdown()
sys.exit(h.finish())
