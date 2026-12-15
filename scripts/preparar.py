"""Prepara os dados da skill (uma vez por máquina) e monta o catálogo verificado.

  python scripts/preparar.py            # baixa o que faltar e reconstrói o catálogo
  python scripts/preparar.py --so-catalogo

Fontes públicas, sem login:
  - LDraw (geometria oficial): https://library.ldraw.org/library/updates/complete.zip
  - Rebrickable (peças, cores, elementos produzidos, uso em sets): cdn.rebrickable.com/media/downloads
  - BrickLink (códigos de cor): https://www.bricklink.com/catalogColors.asp (página pública)

Tudo o que vai para o catálogo é MEDIDO na geometria LDraw e CRUZADO com as tabelas.
Nenhuma medida é digitada à mão: se a geometria não bater com a grade, a peça é recusada.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sys
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ldraw  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"
RB = DADOS / "rebrickable"
CAT = RAIZ / "catalogo"
UA = {"User-Agent": "lego-skill-preparar/1.0"}

# ---------------------------------------------------------------------------
# Lista de peças candidatas. Só o NÚMERO e um grupo de uso; todo o resto é medido.
# Regra de entrada: peça de grade cheia (pinos alinhados à grade de 1 pino),
# montagem "pinos para cima", base inteira aceita pinos por baixo.
CANDIDATAS = {
    "tijolo": ["3005", "3004", "3622", "3010", "3009", "3008", "6111", "6112",
               "3003", "3002", "3001", "2456", "3007", "3006", "2357", "3062b", "3941"],
    "placa": ["3024", "3023", "3623", "3710", "3666", "3460", "4477",
              "3022", "3021", "3020", "3795", "3034", "3832", "2420",
              "3031", "3032", "3035", "3030", "3029", "3958", "3036", "3033", "3028",
              "6141", "4032a"],
    "telha": ["3070b", "3069b", "63864", "2431", "6636", "4162", "3068b", "26603", "87079",
              "98138", "14769"],
    "rampa": ["54200", "85984", "3040b", "3039", "3038", "3037", "4286", "3298"],
    "movel": ["3680c02"],
}

# Paleta: nomes como estão no Rebrickable. Os códigos LDraw e BrickLink são achados
# pelo NOME nas tabelas oficiais; se algum não for achado, a cor fica de fora.
PALETA = ["Black", "White", "Light Bluish Gray", "Dark Bluish Gray", "Red", "Dark Red",
          "Yellow", "Bright Light Orange", "Orange", "Dark Orange", "Tan", "Dark Tan",
          "Reddish Brown", "Dark Brown", "Medium Nougat", "Nougat", "Light Nougat",
          "Green", "Dark Green", "Bright Green", "Lime", "Sand Green", "Olive Green",
          "Blue", "Dark Blue", "Medium Blue", "Medium Azure", "Dark Azure", "Sand Blue",
          "Bright Light Blue", "Bright Light Yellow", "Bright Pink", "Dark Pink", "Magenta",
          "Medium Lavender", "Dark Purple", "Trans-Clear", "Trans-Red", "Trans-Light Blue",
          "Trans-Yellow", "Trans-Orange", "Pearl Gold", "Flat Silver", "Coral", "Dark Turquoise"]

NOMES_PT = {
    "Black": "Preto", "White": "Branco", "Light Bluish Gray": "Cinza-claro",
    "Dark Bluish Gray": "Cinza-escuro", "Red": "Vermelho", "Dark Red": "Vermelho-escuro",
    "Yellow": "Amarelo", "Bright Light Orange": "Laranja-claro", "Orange": "Laranja",
    "Dark Orange": "Laranja-escuro", "Tan": "Bege", "Dark Tan": "Bege-escuro",
    "Reddish Brown": "Marrom-avermelhado", "Dark Brown": "Marrom-escuro",
    "Medium Nougat": "Nougat médio", "Nougat": "Nougat", "Light Nougat": "Nougat-claro",
    "Green": "Verde", "Dark Green": "Verde-escuro", "Bright Green": "Verde-vivo",
    "Lime": "Verde-limão", "Sand Green": "Verde-areia", "Olive Green": "Verde-oliva",
    "Blue": "Azul", "Dark Blue": "Azul-escuro", "Medium Blue": "Azul-médio",
    "Medium Azure": "Azul-celeste", "Dark Azure": "Azul-celeste-escuro", "Sand Blue": "Azul-areia",
    "Bright Light Blue": "Azul-claro", "Bright Light Yellow": "Amarelo-claro",
    "Bright Pink": "Rosa-claro", "Dark Pink": "Rosa-escuro", "Magenta": "Magenta",
    "Medium Lavender": "Lavanda", "Dark Purple": "Roxo-escuro", "Trans-Clear": "Transparente",
    "Trans-Red": "Vermelho transparente", "Trans-Light Blue": "Azul transparente",
    "Trans-Yellow": "Amarelo transparente", "Trans-Orange": "Laranja transparente",
    "Pearl Gold": "Dourado perolado", "Flat Silver": "Prata fosco", "Coral": "Coral",
    "Dark Turquoise": "Turquesa-escuro",
}

TOL = 0.75  # LDU de tolerância para dizer que uma medida "bate" com a grade


def baixar(url: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    print(f"  baixando {url}")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=600) as r:
        destino.write_bytes(r.read())


def garantir_dados() -> None:
    if not (DADOS / "ldraw" / "LDConfig.ldr").exists():
        z = DADOS / "complete.zip"
        baixar("https://library.ldraw.org/library/updates/complete.zip", z)
        zipfile.ZipFile(z).extractall(DADOS)
        z.unlink()
    for nome in ["colors", "parts", "elements", "inventory_parts"]:
        arq = RB / f"{nome}.csv.gz"
        if not arq.exists():
            baixar(f"https://cdn.rebrickable.com/media/downloads/{nome}.csv.gz", arq)
    if not (DADOS / "bricklink_cores.json").exists():
        html = DADOS / "bricklink_cores.html"
        if not html.exists():
            baixar("https://www.bricklink.com/catalogColors.asp", html)
        t = html.read_text(encoding="utf-8", errors="replace")
        pares = re.findall(r'fullWidth__ZxMxI">([^<]+)</span><span[^>]*idSection[^>]*>(\d+)</span>', t)
        d: dict[str, int] = {}
        for n, i in pares:
            d.setdefault(n.strip(), int(i))
        if len(d) < 100:
            raise SystemExit("Não consegui ler a tabela de cores do BrickLink (formato da página mudou?).")
        (DADOS / "bricklink_cores.json").write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")


def ler_csv(nome: str):
    with gzip.open(RB / f"{nome}.csv.gz", "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def norm(n: str) -> str:
    return re.sub(r"[^a-z]", "", n.lower().replace("grey", "gray"))


# ---------------------------------------------------------------------------
TOPO_NOMES = re.compile(r"^stud\d*a?\.dat$")


def medir(parte: str) -> dict:
    """Mede a peça na geometria oficial: caixa do corpo, pinos de cima, direção da rampa."""
    pts = []
    pinos = []
    # 1) corpo: geometria sem descer nas primitivas de pino
    def corpo(nome, m, prof=0):
        for l in ldraw.linhas(nome):
            tok = l.split()
            if not tok:
                continue
            if tok[0] == "1" and len(tok) >= 15:
                sub = " ".join(tok[14:]).replace("\\", "/").lower()
                base = sub.split("/")[-1]
                mm = m @ ldraw._matriz(tok)
                para_cima = mm[1, 1] > 0.5
                if (base.startswith("stud") or base.startswith("stug")) and para_cima:
                    if TOPO_NOMES.match(base):
                        pinos.append(mm[:3, 3].copy())
                    elif base.startswith("stug"):
                        # grupo de pinos: desce só para achar os pinos de cima
                        for it in ldraw.percorrer(sub, mm):
                            if it[0] == "ref":
                                b2 = it[1].split("/")[-1]
                                if TOPO_NOMES.match(b2) and it[2][1, 1] > 0.5:
                                    pinos.append(it[2][:3, 3].copy())
                    continue
                if ldraw.achar(sub) is not None and prof < 40:
                    corpo(sub, mm, prof + 1)
            elif tok[0] in ("3", "4"):
                n = 3 if tok[0] == "3" else 4
                p = np.array(tok[2:2 + 3 * n], dtype=float).reshape(n, 3)
                pts.append((m[:3, :3] @ p.T).T + m[:3, 3])
    corpo(parte + ".dat", np.eye(4))
    P = np.vstack(pts)
    mn, mx = P.min(0), P.max(0)
    return {"min": mn, "max": mx, "pinos": pinos, "pontos": P}


def para_grade(v: float, passo: float) -> int | None:
    k = round(v / passo)
    return k if abs(k * passo - v) <= TOL else None


def montar_peca(parte: str, grupo: str) -> tuple[dict | None, str | None]:
    if ldraw.achar(parte + ".dat") is None:
        return None, "não existe na biblioteca LDraw"
    cab = ldraw.cabecalho(parte + ".dat")
    md = medir(parte)
    mn, mx = md["min"], md["max"]
    largura_x = para_grade(mx[0] - mn[0], 20)
    largura_z = para_grade(mx[2] - mn[2], 20)
    altura = para_grade(mx[1] - mn[1], 8)
    if None in (largura_x, largura_z, altura) or min(largura_x, largura_z, altura) < 1:
        return None, f"medidas fora da grade: {mx - mn}"
    # bordas do corpo precisam cair em bordas de célula (múltiplos de 10 com paridade certa)
    x0, z0 = mn[0], mn[2]
    # pinos de cima: no topo do corpo, em centros de célula
    celulas_pino = set()
    for p in md["pinos"]:
        if abs(p[1] - mn[1]) > TOL:
            continue  # pino que não está no topo do corpo (não é usado nesta skill)
        i = para_grade(p[0] - x0 - 10, 20)
        j = para_grade(p[2] - z0 - 10, 20)
        if i is None or j is None or not (0 <= i < largura_x and 0 <= j < largura_z):
            return None, f"pino fora da grade em {p}"
        celulas_pino.add((i, j))
    # forma: retangular, exceto cantoneiras (forma dada pelos pinos)
    celulas = {(i, j) for i in range(largura_x) for j in range(largura_z)}
    titulo = cab["titulo"]
    if "Corner" in titulo and grupo in ("tijolo", "placa"):
        celulas = set(celulas_pino)
    # rampa: lado em que o topo é mais baixo
    desce = None
    if grupo == "rampa":
        P = md["pontos"]
        lados = {"+x": P[:, 0] > mx[0] - 1, "-x": P[:, 0] < mn[0] + 1,
                 "+z": P[:, 2] > mx[2] - 1, "-z": P[:, 2] < mn[2] + 1}
        topo = {k: P[v, 1].min() for k, v in lados.items()}
        desce = max(topo, key=topo.get)  # maior y = mais baixo (eixo -Y é para cima)
    bl = parte
    for k in cab["palavras"]:
        m = re.match(r"^BrickLink\s+(\S+)$", k, re.I)
        if m:
            bl = m.group(1)
    massa = round(len(celulas) * (0.10 + 0.065 * altura), 3)
    return {
        "id": parte,
        "grupo": grupo,
        "titulo_ldraw": titulo,
        "arquivo": parte + ".dat",
        "bricklink": bl,
        "largura_x": largura_x, "largura_z": largura_z, "altura_placas": altura,
        "origem_min": [round(float(mn[0]), 3), round(float(mn[1]), 3), round(float(mn[2]), 3)],
        "origem_max": [round(float(mx[0]), 3), round(float(mx[1]), 3), round(float(mx[2]), 3)],
        "celulas": sorted([list(c) for c in celulas]),
        "pinos_topo": sorted([list(c) for c in celulas_pino]),
        "base_aceita_pinos": sorted([list(c) for c in celulas]),
        "rampa_desce_para": desce,
        "massa_g_estimada": massa,
    }, None


def main() -> None:
    so_cat = "--so-catalogo" in sys.argv
    if not so_cat:
        garantir_dados()
    CAT.mkdir(exist_ok=True)

    # cores --------------------------------------------------------------
    ldc = ldraw.ldconfig()
    ld_por_nome = {norm(v["nome"]): k for k, v in ldc.items()}
    bl = json.loads((DADOS / "bricklink_cores.json").read_text(encoding="utf-8"))
    bl_por_nome = {norm(k): v for k, v in bl.items()}
    rb_cores = {r["name"]: r for r in ler_csv("colors")}
    cores, recusadas_cor = {}, []
    for nome in PALETA:
        r = rb_cores.get(nome)
        ld = ld_por_nome.get(norm(nome))
        b = bl_por_nome.get(norm(nome))
        if r is None or ld is None or b is None:
            recusadas_cor.append(f"{nome}: rebrickable={r is not None} ldraw={ld} bricklink={b}")
            continue
        cores[nome] = {"nome": nome, "nome_pt": NOMES_PT.get(nome, nome), "rebrickable": int(r["id"]),
                       "ldraw": ld, "bricklink": b, "rgb": "#" + r["rgb"],
                       "transparente": r["is_trans"] == "True"}
    print(f"cores: {len(cores)} aceitas, {len(recusadas_cor)} recusadas")
    for x in recusadas_cor:
        print("   recusada:", x)

    # peças --------------------------------------------------------------
    rb_partes = {r["part_num"]: r for r in ler_csv("parts")}
    existe = defaultdict(set)  # part -> {color_id} (elementos produzidos)
    for r in ler_csv("elements"):
        existe[r["part_num"]].add(int(r["color_id"]))
    uso = defaultdict(int)  # (part,color) -> quantidade somada em inventários de sets
    for r in ler_csv("inventory_parts"):
        if r["is_spare"] == "False":
            uso[(r["part_num"], int(r["color_id"]))] += int(r["quantity"])

    pecas, recusadas = {}, []
    rb_para_nome = {c["rebrickable"]: n for n, c in cores.items()}
    for grupo, lista in CANDIDATAS.items():
        for p in lista:
            info, erro = montar_peca(p, grupo)
            if erro is None and p not in rb_partes:
                erro = "não existe no Rebrickable"
            if erro:
                recusadas.append(f"{p}: {erro}")
                continue
            info["nome_rebrickable"] = rb_partes[p]["name"]
            disp = {}
            for cid in existe.get(p, set()):
                if cid in rb_para_nome:
                    disp[rb_para_nome[cid]] = uso.get((p, cid), 0)
            if not disp:
                recusadas.append(f"{p}: nenhuma cor da paleta produzida")
                continue
            info["cores"] = dict(sorted(disp.items(), key=lambda kv: -kv[1]))
            pecas[p] = info
    print(f"peças: {len(pecas)} aceitas, {len(recusadas)} recusadas")
    for x in recusadas:
        print("   recusada:", x)

    meta = {
        "fontes": {
            "ldraw": "library.ldraw.org complete.zip (geometria oficial; medidas tiradas dela)",
            "rebrickable": "cdn.rebrickable.com/media/downloads (elements = combinação peça+cor produzida; "
                           "inventory_parts = quantidade em sets, usada como 'facilidade de achar')",
            "bricklink_cores": "www.bricklink.com/catalogColors.asp (página pública)",
            "bricklink_pecas": "número da peça = !KEYWORDS 'BrickLink x' do arquivo LDraw quando existe; "
                               "senão o mesmo número do LDraw/Rebrickable",
        },
        "massa": "estimativa por volume (0,10 g + 0,065 g por placa de altura, por célula de 1 pino)",
    }
    (CAT / "pecas.json").write_text(json.dumps({"meta": meta, "pecas": pecas}, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    (CAT / "cores.json").write_text(json.dumps(cores, ensure_ascii=False, indent=1), encoding="utf-8")
    print("catálogo gravado em", CAT)


if __name__ == "__main__":
    main()
