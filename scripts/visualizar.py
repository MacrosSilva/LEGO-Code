"""Visualização 3D e imagens do modelo.

  python scripts/visualizar.py <pasta>            # gera modelo_3d.html + previa_*.png + previa.png
  python scripts/visualizar.py <pasta> --so-html

modelo_3d.html abre com dois cliques (sem internet): girar, aproximar, etapa por etapa,
girar a parte móvel. As imagens saem do mesmo visualizador, via Chromium sem janela.
"""
from __future__ import annotations

import base64
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ldraw  # noqa: E402
import mpd  # noqa: E402
import nucleo  # noqa: E402
import verificar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
VISOR = RAIZ / "visor"


# ---------------------------------------------------------------------------
def montar_roteiro(caminho_mpd) -> dict:
    """Peças no mundo + roteiro de etapas na ordem do manual (submontagem antes de ser usada)."""
    mp = mpd.ler(caminho_mpd)
    ped = {}
    pped = Path(caminho_mpd).parent / "pedido.json"
    if pped.exists():
        ped = json.loads(pped.read_text(encoding="utf-8"))
    titulos = ped.get("titulos_submontagens", {})
    pecas: list[dict] = []
    roteiro: list[dict] = []
    refs = Counter()
    for nome in mp["ordem"]:
        for et in mp["contextos"][nome]:
            for it in et:
                if it["tipo"] == "sub":
                    refs[it["nome"]] += 1
    ja = set()

    def titulo_de(nome):
        base = nome[:-4] if nome.endswith(".ldr") else nome
        if nome == mp["principal"]:
            return titulos.get("principal", ped.get("nome", "Modelo"))
        return titulos.get(base, base.replace("_", " ").capitalize())

    def instanciar(nome, M0, T0, emitir):
        visiveis: list[int] = []
        cels_ctx: set = set()
        for ei, etapa in enumerate(mp["contextos"][nome]):
            novas, setas = [], []
            for it in etapa:
                M = M0 @ it["M"]
                T = M0 @ it["T"] + T0
                if it["tipo"] == "sub":
                    primeira = it["nome"] not in ja
                    ja.add(it["nome"])
                    idx = instanciar(it["nome"], M, T, emitir and primeira)
                    unidade = idx
                else:
                    oc = nucleo.ocupacao(it["id"], M, T)
                    pecas.append({"id": it["id"], "arquivo": nucleo.catalogo()[it["id"]]["arquivo"]
                                  if it["id"] in nucleo.catalogo() else it["id"] + ".dat",
                                  "cor": it["cor"], "M": M.flatten().tolist(), "T": T.tolist(),
                                  "contexto": nome, "oc": oc})
                    unidade = [len(pecas) - 1]
                cs = [c for i in unidade for c in pecas[i]["oc"].get("celulas", [])]
                col = defaultdict(list)
                for (x, z, L) in cs:
                    col[(x, z)].append(L)
                ocup = defaultdict(list)
                for (x, z, L) in cels_ctx:
                    ocup[(x, z)].append(L)
                de_cima = all(all(L2 < min(Ls) for L2 in ocup.get(k, [])) for k, Ls in col.items())
                setas.append({"indices": unidade, "de": "cima" if de_cima else "baixo",
                              "levantar": 70 if it["tipo"] == "sub" else 0,
                              "sub": it["nome"] if it["tipo"] == "sub" else None})
                novas += unidade
                cels_ctx.update(cs)
            visiveis = visiveis + novas
            if emitir:
                roteiro.append({"contexto": nome, "titulo": titulo_de(nome), "etapa": ei + 1,
                                "total_etapas": len(mp["contextos"][nome]),
                                "principal": nome == mp["principal"],
                                "vezes": refs.get(nome, 1) if nome != mp["principal"] else 1,
                                "novas": novas, "visiveis": list(visiveis), "setas": setas})
        return visiveis

    instanciar(mp["principal"], np.eye(3), np.zeros(3), True)
    # partes móveis
    for p in pecas:
        p["M_"] = np.array(p["M"]).reshape(3, 3)
    pares = verificar.conexoes(pecas)
    moveis = []
    for mv in verificar.achar_moveis(pecas, pares):
        if mv["travada"] or not mv["giram"]:
            continue
        b = pecas[mv["base"]]
        ax = np.mean([a + 0.5 for a, _ in b["oc"]["planta"]]) * 20
        az = np.mean([c + 0.5 for _, c in b["oc"]["planta"]]) * 20
        moveis.append({"base": mv["base"], "giram": mv["giram"], "eixo": [ax, az]})
    for p in pecas:
        p.pop("M_", None)
    return {"pecas": pecas, "roteiro": roteiro, "moveis": moveis, "pedido": ped, "mp": mp}


def empacotar(arquivos: list[str]) -> str:
    vistos: set[str] = set()
    ordem: list[str] = []
    for a in arquivos:
        for dep in ldraw.todos_os_arquivos(a, vistos):
            ordem.append(dep)
    def nome_pacote(n: str) -> str:
        # o LDrawLoader procura subpeças como parts/s/... e primitivas de 48 como p/48/...
        if n.startswith("s/"):
            return "parts/" + n
        if n.startswith("48/"):
            return "p/" + n
        return n

    partes = []
    for nome in ordem:
        linhas = []
        for l in ldraw.linhas(nome):
            tok = l.split()
            if tok and tok[0] == "1" and len(tok) >= 15:
                ref = " ".join(tok[14:]).replace("\\", "/").lower()
                l = " ".join(tok[:14] + [ref])
            linhas.append(l)
        partes.append(f"0 FILE {nome_pacote(nome)}\n" + "\n".join(linhas) + "\n0 NOFILE")
    return "\n".join(partes) + "\n"


def gerar_html(pasta: Path, dados: dict) -> Path:
    pecas = dados["pecas"]
    unicos = sorted({(p["arquivo"].lower(), p["cor"]) for p in pecas})
    cores_usadas = sorted({p["cor"] for p in pecas})
    ldc = ldraw.ldconfig()
    # todas as cores oficiais: peças compostas (ex.: base giratória) trazem cores próprias por dentro
    cores_lines = [v["linha"] for v in ldc.values()]
    biblioteca = empacotar([u[0] for u in unicos])
    ped = dados["pedido"]
    n = len(pecas)
    todas = np.array([c for p in pecas for c in p["oc"].get("celulas", [])])
    alt = (todas[:, 2].max() - todas[:, 2].min() + 1) * 0.32
    resumo = f"{n} peças · {alt:.1f} cm de altura · {len(dados['roteiro'])} etapas"
    D = {
        "titulo": ped.get("nome", "Modelo"),
        "resumo": resumo,
        "unicos": [list(u) for u in unicos],
        "cores_ldconfig": cores_lines,
        "pecas": [{"arquivo": p["arquivo"].lower(), "cor": p["cor"], "M": p["M"], "T": p["T"]} for p in pecas],
        "roteiro": [{"titulo": f"{r['titulo']} · etapa {r['etapa']}", "novas": r["novas"], "visiveis": r["visiveis"]}
                    for r in dados["roteiro"]],
        "moveis": dados["moveis"],
    }

    def js(obj):
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    html = (VISOR / "visor.html").read_text(encoding="utf-8")
    bundle = (VISOR / "three-bundle.js").read_text(encoding="utf-8")
    html = html.replace("__TITULO__", D["titulo"] + " — modelo 3D")
    html = html.replace("__DADOS__", js(D)).replace("__BIBLIOTECA__", js(biblioteca))
    html = html.replace("<script>__BUNDLE__</script>", "<script>" + bundle.replace("</script", "<\\/script") + "</script>")
    saida = pasta / "modelo_3d.html"
    saida.write_text(html, encoding="utf-8")
    return saida


# ---------------------------------------------------------------------------
class Renderizador:
    """Abre o modelo_3d.html no Chromium sem janela e devolve imagens PNG."""

    def __init__(self, html: Path):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self.nav = self._pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        self.pag = self.nav.new_page(viewport={"width": 1600, "height": 1200})
        erros = []
        self.pag.on("pageerror", lambda e: erros.append(str(e)))
        self.pag.goto(html.resolve().as_uri() + "#render")
        self.pag.wait_for_function("window.API !== undefined", timeout=120000)
        self.pag.evaluate("window.API.pronto")
        if erros:
            raise RuntimeError("erro no visualizador: " + "; ".join(erros))

    def mostrar(self, cfg: dict) -> dict:
        r = self.pag.evaluate("(cfg) => window.API.mostrar(cfg)", cfg)
        r["png"] = base64.b64decode(r.pop("imagem").split(",", 1)[1])
        return r

    def miniatura(self, chave: str, w=240, h=240) -> bytes:
        url = self.pag.evaluate("([c,w,h]) => window.API.miniatura(c,w,h)", [chave, w, h])
        return base64.b64decode(url.split(",", 1)[1])

    def fechar(self):
        self.nav.close()
        self._pw.stop()


def _em_branco(png: bytes, destino: Path):
    """As imagens do visualizador vêm com fundo transparente; a prévia vai em fundo branco."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    fundo = Image.new("RGBA", im.size, (255, 255, 255, 255))
    Image.alpha_composite(fundo, im).convert("RGB").save(destino)


def previa(pasta: Path, dados: dict, html: Path) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont
    r = Renderizador(html)
    saidas = []
    nomes = [("frente", "Frente"), ("direita", "Lado direito"), ("costas", "Costas"), ("tres_quartos", "3/4")]
    try:
        for v, _ in nomes:
            out = r.mostrar({"vista": v, "largura": 900, "altura": 900, "destaque": False})
            p = pasta / f"previa_{v}.png"
            _em_branco(out["png"], p)
            saidas.append(p)
        for mv in dados["moveis"]:
            out = r.mostrar({"vista": "tres_quartos", "largura": 900, "altura": 900, "destaque": False,
                             "giro": {str(mv["base"]): 1.5708}})
            p = pasta / f"previa_girada_{mv['base']}.png"
            _em_branco(out["png"], p)
    finally:
        r.fechar()
    # folha 2x2 com legendas
    folha = Image.new("RGB", (1800, 1860), "white")
    d = ImageDraw.Draw(folha)
    try:
        fonte = ImageFont.truetype("arial.ttf", 34)
    except OSError:
        fonte = ImageFont.load_default()
    for k, (v, rot) in enumerate(nomes):
        im = Image.open(pasta / f"previa_{v}.png")
        x, y = (k % 2) * 900, (k // 2) * 930 + 60
        folha.paste(im, (x, y))
        d.text((x + 24, y - 46), rot, fill=(30, 34, 41), font=fonte)
    folha.save(pasta / "previa.png")
    saidas.append(pasta / "previa.png")
    return saidas


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    pasta = Path(sys.argv[1])
    mpd_path = pasta / "modelo.mpd" if pasta.is_dir() else pasta
    pasta = mpd_path.parent
    dados = montar_roteiro(mpd_path)
    html = gerar_html(pasta, dados)
    print("visualizador 3D:", html, f"({html.stat().st_size / 1e6:.1f} MB)")
    if "--so-html" not in sys.argv:
        for p in previa(pasta, dados, html):
            print("imagem:", p)


if __name__ == "__main__":
    main()
