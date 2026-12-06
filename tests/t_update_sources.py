"""De onde vem o aviso de versão nova, sem App e sem device nenhum.

Até a 1.16.1 as fontes tinham o nome antigo das contas: o GitLab
redirecionava para uma URL torta (404) e a API do GitHub sem login tem 60
perguntas por hora por IP. Aqui: nenhuma fonte usa nome de conta antigo, a
página releases/latest do GitHub (sem API) é a primeira, o GitLab vai pelo id
do projeto, e um servidor local prova que o Location do redirect vira a tag
sem seguir o redirect. A consulta de verdade, no fim, só é relatada (sem
rede não reprova).

    env -u DISPLAY -u WAYLAND_DISPLAY QT_QPA_PLATFORM=offscreen nice -n 19 \\
        dbus-run-session -- python3 -B tests/t_update_sources.py
"""
import http.server, os, sys, threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as h                                         # noqa: E402
a = h.a
from PySide6.QtCore import QCoreApplication                 # noqa: E402

app = QCoreApplication.instance() or QCoreApplication(sys.argv)
src = " ".join(a.UPDATE_SOURCES) + " " + a.HOMEPAGE
h.check("no source uses the old account names",
        "gabrielmf1998" not in src and "gabriel17166" not in src, src)
h.check("the GitHub page without API comes first",
        a.UPDATE_SOURCES[0] == "https://github.com/Kxinha/WayClick/releases/latest")
h.check("GitLab and the GitHub API go by id (a rename cannot break them)",
        "/projects/85452591/" in a.UPDATE_SOURCES[1]
        and "/repositories/1335975461/" in a.UPDATE_SOURCES[2])

hits = []


class H(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self):
        hits.append(self.path)
        if self.path == "/o/r/releases/latest":
            self.send_response(302)
            self.send_header("Location", "/o/r/releases/tag/v9.8.7")
        else:
            self.send_response(404)
        self.end_headers()

    def log_message(self, *_a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
got = a.UpdateCheck._tag_page(base + "/o/r/releases/latest", 3)
h.check("the redirect gives the tag and the release link, not followed",
        got == ("v9.8.7", base + "/o/r/releases/tag/v9.8.7")
        and hits == ["/o/r/releases/latest"], str((got, hits)))
h.check("no redirect is no answer",
        a.UpdateCheck._tag_page(base + "/nothing", 3) is None)

saved = a.UPDATE_SOURCES
a.UPDATE_SOURCES = (base + "/nothing", base + "/o/r/releases/latest")
res = []
uc = a.UpdateCheck()
uc.done.connect(lambda t, l: res.append((t, l)))
uc._run()
h.check("a source that fails falls to the next",
        res == [("v9.8.7", base + "/o/r/releases/tag/v9.8.7")], str(res))
srv.shutdown()

a.UPDATE_SOURCES = saved
for url in saved:
    one = []
    a.UPDATE_SOURCES = (url,)
    uc = a.UpdateCheck()
    uc.done.connect(lambda t, l, one=one: one.append((t, l)))
    uc._run()
    print(f"info  {url} -> {one}")
a.UPDATE_SOURCES = saved
sys.exit(h.finish())
