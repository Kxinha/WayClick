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
    MIN_NCC = a.TdsRunner.MIN_NCC
    NCC_TIE = a.TdsRunner.NCC_TIE
    NCC_MARGIN = a.TdsRunner.NCC_MARGIN
    _pick_map = a.TdsRunner._pick_map


# um mapa de verdade tem formas grandes (o caminho, a grama, as pedras)
big = rng.integers(0, 255, (16, 28, 3)).astype(np.uint8)
world = big.repeat(48, 0).repeat(48, 1)[:720, :1280]
other = rng.integers(0, 255, (16, 28, 3)).astype(np.uint8) \
    .repeat(48, 0).repeat(48, 1)[:720, :1280]
ref = world[:, 640 - 421:640 + 421][..., 1]
moved = np.roll(np.roll(world, 36, 1), -18, 0)
far = np.roll(np.roll(world, -216, 1), 144, 0)      # 0,3 e 0,2 de tela
r, du, dv = a.tds_coarse(ref, far)
check("the long range photo search finds a view far from the spot",
      abs(du * 720 + 216) <= 14 and abs(dv * 720 - 144) <= 14 and r > 0.4,
      (r, du * 720, dv * 720))
r2, _du, _dv = a.tds_coarse(ref, other)
check("and scores another map lower", r2 < r - 0.1, (r, r2))

frame = a.TdsEyes(moved)
here, there = jpeg(ref), jpeg(other[:, 219:1061][..., 1])
mine = strat("a", "Wrong map", there)
mine["game"]["map"] = "Elsewhere"
st = Stub()
right = strat("c", "Right map", here)
right["game"]["map"] = "Here"
st.plan = {"strategies": [mine, strat("b", "Other mode", here, "molten"),
                          right]}
got, why = st._pick_map(mine, frame)
check("the strategy of the same mode with this map's photo takes the match",
      got is not None and got[0]["name"] == "Right map" and not why,
      (got and got[0]["name"], why))
st.plan["strategies"].pop()
got, why = st._pick_map(mine, frame)
check("one of another mode is only told, not played",
      got is None and "Other mode" in why, why)
got, why = st._pick_map(right, frame)
check("the chosen strategy on its own map plays it",
      got is not None and got[0] is right, why)
# meio tapado (torres e inimigos de uma partida em andamento): bate menos
# que a foto limpa de outra estratégia, mas o farm começou nesta partida
half = ref.copy()
half[:, :300] = other[:, 219:519][..., 1]
part = strat("d", "Mine mid match", jpeg(half))
part["game"]["map"] = "Mine"
st.plan["strategies"].append(right)
st.plan["strategies"].append(part)
got, why = st._pick_map(part, frame)
check("a weaker photo of the chosen map is not trusted after a lobby",
      got is None or got[0] is not part, (got and got[0]["name"], why))
st.trust_mine = True
got, why = st._pick_map(part, frame)
check("but it is when the farm started inside the match",
      got is not None and got[0] is part, why)
st.trust_mine = False

# ------------------------------------ placas andando de lado --
s = a.tds_shift_1d([572, 778, 979, 1246], [796, 998, 1260], 22)
check("the boards' sideways shift is found with one board hidden",
      abs(s - 17) < 6, s)
s = a.tds_shift_1d([896, 1100], [698, 898, 1103], 22)
check("a board coming back into view does not fool the shift",
      abs(s) < 6, s)
check("no boards in common is no shift",
      a.tds_shift_1d([], [500], 20) == 0.0)

# ------------------------------------ placas gêmeas na votação --
# três placas do mesmo mapa; a escolhida some atrás do nome do personagem
# quando chega no meio (visto ao vivo: o passo ia e voltava entre as gêmeas)
class Walker:
    SIG_TRACK, E_HOLD, STRAFE_Z = (a.TdsRunner.SIG_TRACK,
                                   a.TdsRunner.E_HOLD, a.TdsRunner.STRAFE_Z)
    _vote_board = a.TdsRunner._vote_board

    def __init__(self):
        self.off, self.z, self.pressed, self.e_on = 0.0, 33.0, None, None
        self.world = [372.0, 584.0, 775.0, 1008.0]
        self.walks = []

    def view(self):
        return [(x - self.off, 310.0, self.z) for x in self.world]

    def _eyes(self):
        w = self

        class Eyes:
            s, W = 1.0, 1280

            def vote_boards(self):
                v = w.view()
                return [o for i, o in enumerate(v)
                        if not (i == 1 and abs(o[0] - 640) < 90)]

            def board_sig(self, o):
                i = min(range(4), key=lambda k: abs(w.view()[k][0] - o[0]))
                return np.full(4, 1.0 if i else 0.0)

            def vote_prompt(self):
                t = w.view()[1]
                return (t[0] - 2 * t[2], 300, 40) \
                    if abs(t[0] - 2 * t[2] - 640) < 50 else None
        return Eyes()

    def _walk(self, key, secs, jump=False):
        self.walks.append(key)
        if key in "AD":
            # ao vivo um passo curto andou só um quinto do previsto
            self.off += (-1 if key == "A" else 1) * secs * 0.2 * self.STRAFE_Z \
                * self.z
        elif key == "W":
            self.z = min(45.0, self.z + 2)

    def _set(self, code, down):
        if down and code == a.KEYS["E"]:
            p = self._eyes().vote_prompt()
            self.e_on = p is not None

    def _voted(self):
        return bool(self.e_on)

    def _sleep(self, t):
        pass

    def _hop(self):
        pass


real_sim = a.tds_sig_sim
a.tds_sig_sim = lambda x, y: 1.0 if (x == y).all() else 0.0
wk = Walker()
ok = wk._vote_board(wk.view()[1], np.full(4, 1.0))
a.tds_sig_sim = real_sim
check("a board whose map is also on its neighbours still gets the vote",
      ok, (wk.walks[-12:], wk.off))
check("without going back and forth between the twins",
      "".join(wk.walks).count("AD") + "".join(wk.walks).count("DA") <= 1,
      "".join(wk.walks))

# ------------------------------------ o aviso E Votar do jogo --
snow = np.full((720, 1280, 3), (190, 205, 225), np.uint8)
eyes0 = a.TdsEyes(snow.copy())
check("no vote prompt on plain snow", eyes0.vote_prompt() is None,
      eyes0.vote_prompt())
pr = snow.copy()
pr[280:323, 600:648] = (207, 219, 232)
pr[288:315, 614:620] = (124, 124, 124)          # o E
pr[288:292, 614:634] = (124, 124, 124)
pr[300:303, 614:630] = (124, 124, 124)
pr[311:315, 614:634] = (124, 124, 124)
pr[323:328, 600:648] = (161, 179, 202)          # a borda de baixo
got = a.TdsEyes(pr).vote_prompt()
check("the E Vote prompt is found where it is",
      got is not None and abs(got[0] - 623.5) < 3 and abs(got[1] - 301) < 3,
      got)
flat = snow.copy()
flat[280:323, 600:648] = (207, 219, 232)        # quadrado liso, sem o E
check("a plain square of that color is not the prompt",
      a.TdsEyes(flat).vote_prompt() is None)

# ------------------------------------ as placas da sala de votação --
salmon = (252, 110, 118)
room = np.full((720, 1280, 3), 200, np.uint8)
thumbs = [rng.integers(0, 200, (4, 8, 3)).astype(np.uint8)
          .repeat(18, 0).repeat(16, 1) for _i in range(4)]
for i, x in enumerate((300, 520, 740, 960)):
    room[282 - 16:282 + 16, x - 16:x + 16] = salmon
    room[282 - 75:282 - 3, x - 128:x] = thumbs[i]
eyes = a.TdsEyes(room)
bs = eyes.vote_boards()
check("the four vote buttons are found",
      [round(b[0]) for b in bs] == [300, 520, 740, 960], bs)
sigs = [eyes.board_sig(b) for b in bs]
room2 = np.roll(room, 3, 1)
sigs2 = [a.TdsEyes(room2).board_sig(b)
         for b in a.TdsEyes(room2).vote_boards()]
sim = np.array([[a.tds_sig_sim(p, q) for q in sigs2] for p in sigs])
check("a board looks like itself a little moved and not like the others",
      all(sim[i, i] > a.TDS_SIG_SAME for i in range(4)) and
      all(sim[i, j] < a.TDS_SIG_SAME for i in range(4) for j in range(4)
          if i != j), str(np.round(sim, 2)))
a.tds_board_learn("Here", sigs[2])
lib = a.tds_board_lib()
check("a learned board is kept in the library",
      any(n == "Here" for n, _g in lib), [n for n, _g in lib])
check("and names that board later",
      a.TdsRunner._label(None, sigs2[2], lib) == "Here")
banner = room.copy()
banner[172:198, 270:1010] = (230, 30, 30)
check("the red vote banner is seen, and not without it",
      a.TdsEyes(banner).vote_banner() > 0.9 and eyes.vote_banner() < 0.1)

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
