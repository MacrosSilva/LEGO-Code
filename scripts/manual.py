"""Gera o manual de montagem (PDF) e as páginas como imagem para conferência.

  python scripts/manual.py <pasta>

Saídas na pasta:
  manual.pdf              manual completo (A4 deitado)
  manual_paginas/*.png    cada página como imagem (para conferir uma por uma)
  manual_conferencia.json visibilidade de cada peça nova em cada etapa, número de páginas etc.
"""
from __future__ import annotations

import html as H
import json
import sys
from collections import Counter, OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nucleo  # noqa: E402
import visualizar as V  # noqa: E402

AVISO = ("Manual não oficial, gerado por computador. LEGO® é marca registrada do Grupo LEGO, "
         "que não patrocina, autoriza nem endossa este projeto.")

CSS = """
@page { size: 297mm 210mm; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: Arial, Helvetica, sans-serif; color: #1b1f24; }
.pg { width: 297mm; height: 210mm; position: relative; overflow: hidden; page-break-after: always;
      background: #ffffff; }
.pg.sub { background: #dde9f6; }
.rodape { position: absolute; bottom: 6mm; right: 10mm; font-size: 13pt; font-weight: 700; color: #1b1f24; }
.rodape.esq { left: 10mm; right: auto; font-size: 8pt; font-weight: 400; color: #6b7480; max-width: 200mm; }
.capa { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%;
        background: linear-gradient(180deg, #ffffff 0%, #eef3f9 100%); }
.capa h1 { font-size: 34pt; margin: 0 0 3mm; letter-spacing: -0.5px; text-align:center; }
.capa .info { font-size: 13pt; color: #444c56; margin-bottom: 4mm; }
.capa img { max-height: 135mm; max-width: 250mm; }
.etapas { display: flex; height: 100%; padding: 8mm 9mm 13mm; gap: 7mm; }
.etapa { flex: 1; position: relative; display: flex; flex-direction: column; min-width: 0; }
.etapa.sozinha { flex: 1; }
.cab { display: flex; align-items: flex-start; gap: 4mm; min-height: 30mm; }
.num { font-size: 30pt; font-weight: 700; line-height: 1; min-width: 14mm; }
.callout { background: #fff; border: 0.5mm solid #b9c3cf; border-radius: 3mm; padding: 2mm 3mm;
           display: flex; flex-wrap: wrap; gap: 2mm 4mm; align-items: flex-end; max-width: 120mm; }
.pc { display: flex; flex-direction: column; align-items: center; font-size: 10pt; font-weight: 700; }
.pc img { width: 17mm; height: 17mm; object-fit: contain; }
.pc .med { font-size: 7pt; font-weight: 400; color: #5d6672; }
.figura { flex: 1; display: flex; align-items: center; justify-content: center; min-height: 0; position: relative; }
.figura img { max-width: 100%; max-height: 100%; object-fit: contain; }
.gire { position: absolute; top: 0; right: 0; background: #fff3c4; border: 0.4mm solid #e0b300; border-radius: 2mm;
        padding: 1mm 2.5mm; font-size: 9pt; font-weight: 700; }
.subtit { position: absolute; top: 3mm; left: 9mm; font-size: 11pt; font-weight: 700; color: #2a5d93; }
.sub .etapas { padding-top: 11mm; }
.encaixe { font-size: 11pt; font-weight: 700; background: #fff; border: 0.5mm solid #2a5d93; border-radius: 3mm;
           padding: 2mm 3mm; color: #2a5d93; }
.vezes { font-size: 20pt; font-weight: 700; color: #2a5d93; margin-left: 3mm; }
.legenda { padding: 14mm 18mm; font-size: 12pt; line-height: 1.5; }
.legenda h2 { font-size: 20pt; margin: 0 0 6mm; }
.legenda .item { display: flex; gap: 6mm; align-items: center; margin-bottom: 5mm; }
.amostra { width: 30mm; text-align: center; }
.lista { padding: 10mm 12mm 14mm; }
.lista h2 { font-size: 18pt; margin: 0 0 5mm; }
.grade { display: grid; grid-template-columns: repeat(8, 1fr); gap: 3mm; }
.cel { border: 0.3mm solid #d3d9e0; border-radius: 2mm; padding: 1.5mm; text-align: center; font-size: 7.5pt; }
.cel img { width: 20mm; height: 20mm; object-fit: contain; }
.cel b { display: block; font-size: 11pt; }
"""


def gerar(pasta: Path):
    mpd_path = pasta / "modelo.mpd"
    dados = V.montar_roteiro(mpd_path)
    html_3d = V.gerar_html(pasta, dados)
    pecas = dados["pecas"]
    roteiro = dados["roteiro"]
    ped = dados["pedido"]
    img_dir = pasta / "manual_imagens"
    img_dir.mkdir(exist_ok=True)
    for f in img_dir.glob("*.png"):
        f.unlink()
    conf = {"etapas": [], "problemas": []}

    r = V.Renderizador(html_3d)
    try:
        # miniaturas de cada peça+cor
        chaves = sorted({(p["arquivo"].lower(), p["cor"]) for p in pecas})
        mini = {}
        for k, (arq, cor) in enumerate(chaves):
            nome = f"peca_{k:03d}.png"
            (img_dir / nome).write_bytes(r.miniatura(f"{arq}|{cor}", 240, 240))
            mini[(arq, cor)] = nome
        # capa
        capa = r.mostrar({"vista": "tres_quartos", "largura": 1500, "altura": 1100, "destaque": False})
        (img_dir / "capa.png").write_bytes(capa["png"])
        # etapas
        vista_ant = None
        ctx_ant = None
        for k, et in enumerate(roteiro):
            cfg = {"visiveis": et["visiveis"], "novas": et["novas"], "setas": et["setas"], "vista": "auto",
                   "largura": 1400, "altura": 1050}
            pref = ["tres_quartos", "tres_quartos_esq", "tres_quartos_costas", "tres_quartos_costas_esq", "de_baixo"]
            if vista_ant and et["contexto"] == ctx_ant:
                pref = [vista_ant] + [v for v in pref if v != vista_ant]
            if any(s["de"] == "baixo" for s in et["setas"]):
                pref = ["de_baixo"] + [v for v in pref if v != "de_baixo"]  # peça entra por baixo
            cfg["preferidas"] = pref
            out = r.mostrar(cfg)
            nome = f"etapa_{k:03d}.png"
            (img_dir / nome).write_bytes(out["png"])
            vis = {int(i): v for i, v in out["visibilidade"].items()}
            invis = [i for i in et["novas"] if vis.get(i, 0) == 0]
            fracas = [i for i in et["novas"] if 0 < vis.get(i, 0) < 15]
            et["_img"] = nome
            et["_vista"] = out["vista"]
            et["_gire"] = (vista_ant is not None and et["contexto"] == ctx_ant and out["vista"] != vista_ant)
            conf["etapas"].append({"n": k + 1, "contexto": et["contexto"], "etapa": et["etapa"],
                                   "vista": out["vista"], "pecas_novas": len(et["novas"]),
                                   "pixels_por_peca_nova": {str(i): vis.get(i, 0) for i in et["novas"]}})
            for i in invis:
                conf["problemas"].append(f"etapa {k + 1}: peça #{i} {pecas[i]['id']} não aparece na imagem")
            for i in fracas:
                conf["problemas"].append(f"etapa {k + 1}: peça #{i} {pecas[i]['id']} aparece pouco "
                                         f"({vis[i]} px de 300) — confira a imagem")
            vista_ant, ctx_ant = out["vista"], et["contexto"]
    finally:
        r.fechar()

    # ---- monta as páginas -------------------------------------------------------------
    n_pecas = len(pecas)
    todas = [c for p in pecas for c in p["oc"]["celulas"]]
    alt = (max(c[2] for c in todas) - min(c[2] for c in todas) + 1) * 0.32
    titulo = ped.get("nome", "Modelo")
    paginas = []
    paginas.append(f"""<section class="pg"><div class="capa"><h1>{H.escape(titulo)}</h1>
      <div class="info">{n_pecas} peças · {alt:.1f} cm de altura · {len(roteiro)} etapas</div>
      <img src="manual_imagens/capa.png"></div><div class="rodape esq">{AVISO}</div></section>""")
    paginas.append(f"""<section class="pg"><div class="legenda"><h2>Como ler este manual</h2>
      <div class="item"><div class="amostra"><span class="callout" style="display:inline-flex">2x ▢</span></div>
        <div>A caixa branca no alto de cada etapa mostra <b>as peças novas daquela etapa</b> e quantas usar.</div></div>
      <div class="item"><div class="amostra"><span style="display:inline-block;width:18mm;height:9mm;border:1.2mm solid #ffc400;border-radius:1mm"></span></div>
        <div>As peças novas aparecem com <b>contorno amarelo</b> no desenho.</div></div>
      <div class="item"><div class="amostra" style="color:#d01012;font-size:22pt;font-weight:700">↓</div>
        <div>A <b>seta vermelha</b> mostra por onde a peça entra: de cima para baixo ou, quando indicado, por baixo.</div></div>
      <div class="item"><div class="amostra"><span style="display:inline-block;width:22mm;height:12mm;background:#dde9f6;border-radius:2mm"></span></div>
        <div>Páginas com <b>fundo azul</b> são submontagens: monte a parte separada e depois encaixe no modelo.</div></div>
      <div class="item"><div class="amostra"><span class="gire" style="position:static">Gire o modelo</span></div>
        <div>Quando o ângulo do desenho muda, aparece o aviso <b>Gire o modelo</b>.</div></div>
      <div class="item"><div class="amostra"></div><div>A lista completa de peças está nas últimas páginas.</div></div>
      </div><div class="rodape esq">{AVISO}</div></section>""")

    def medida(arquivo):
        pid = arquivo[:-4] if arquivo.endswith(".dat") else arquivo
        p = nucleo.catalogo().get(pid)
        if not p:
            return ""
        a, b = sorted((p["largura_x"], p["largura_z"]))
        return f"{a}x{b}"

    def bloco_etapa(et):
        cont = Counter((pecas[i]["arquivo"].lower(), pecas[i]["cor"]) for i in et["novas"]
                       if not any(s["sub"] and i in s["indices"] for s in et["setas"]))
        subs = [s for s in et["setas"] if s["sub"]]
        itens = "".join(f'<div class="pc"><img src="manual_imagens/{mini[k]}">{q}x'
                        f'<span class="med">{medida(k[0])}</span></div>' for k, q in
                        sorted(cont.items(), key=lambda kv: (kv[0][1], kv[0][0])))
        if subs:
            nomes = ", ".join(H.escape(next((r["titulo"] for r in roteiro if r["contexto"] == s["sub"]), s["sub"]))
                              for s in subs)
            itens += f'<div class="encaixe">Encaixe: {nomes}</div>'
        gire = '<div class="gire">Gire o modelo</div>' if et.get("_gire") else ""
        return (f'<div class="etapa"><div class="cab"><div class="num">{et["etapa"]}</div>'
                f'<div class="callout">{itens}</div></div>'
                f'<div class="figura">{gire}<img src="manual_imagens/{et["_img"]}"></div></div>')

    # agrupa etapas do mesmo contexto, 2 por página
    grupos: list[list[dict]] = []
    for et in roteiro:
        if grupos and grupos[-1][0]["contexto"] == et["contexto"] and len(grupos[-1]) < 2:
            grupos[-1].append(et)
        else:
            grupos.append([et])
    for g in grupos:
        et0 = g[0]
        if et0["principal"]:
            paginas.append(f'<section class="pg"><div class="etapas">{"".join(bloco_etapa(e) for e in g)}</div>'
                           f'<div class="rodape">{len(paginas) + 1}</div></section>')
        else:
            vz = f'<span class="vezes">monte {et0["vezes"]}x</span>' if et0["vezes"] > 1 else ""
            paginas.append(f'<section class="pg sub"><div class="subtit">Submontagem: {H.escape(et0["titulo"])}{vz}</div>'
                           f'<div class="etapas">{"".join(bloco_etapa(e) for e in g)}</div>'
                           f'<div class="rodape">{len(paginas) + 1}</div></section>')

    # lista completa
    cont_total = Counter((p["arquivo"].lower(), p["cor"], p["id"]) for p in pecas)
    cores = nucleo.cor_por_ldraw()
    itens = sorted(cont_total.items(), key=lambda kv: (cores.get(kv[0][1], {}).get("nome_pt", ""), kv[0][2]))
    por_pagina = 32
    for k in range(0, len(itens), por_pagina):
        cel = ""
        for (arq, cor, pid), q in itens[k:k + por_pagina]:
            c = cores.get(cor, {"nome_pt": str(cor), "bricklink": "?"})
            blid = nucleo.catalogo()[pid]["bricklink"] if pid in nucleo.catalogo() else pid
            cel += (f'<div class="cel"><img src="manual_imagens/{mini[(arq, cor)]}"><b>{q}x</b>'
                    f'{H.escape(blid)}<br>{H.escape(c["nome_pt"])}</div>')
        tit = "Lista completa de peças" + (" (continuação)" if k else f" — {n_pecas} peças")
        paginas.append(f'<section class="pg"><div class="lista"><h2>{tit}</h2><div class="grade">{cel}</div></div>'
                       f'<div class="rodape">{len(paginas) + 1}</div></section>')

    doc = f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><style>{CSS}</style></head><body>' \
          + "".join(paginas) + "</body></html>"
    html_manual = pasta / "manual.html"
    html_manual.write_text(doc, encoding="utf-8")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        pg = nav.new_page()
        pg.goto(html_manual.resolve().as_uri())
        pg.wait_for_load_state("networkidle")
        pg.pdf(path=str(pasta / "manual.pdf"), width="297mm", height="210mm", print_background=True,
               margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        nav.close()

    # páginas como imagem
    import pymupdf
    out_dir = pasta / "manual_paginas"
    out_dir.mkdir(exist_ok=True)
    for f in out_dir.glob("*.png"):
        f.unlink()
    doc_pdf = pymupdf.open(pasta / "manual.pdf")
    for i, page in enumerate(doc_pdf, 1):
        page.get_pixmap(dpi=80).save(out_dir / f"pagina_{i:02d}.png")
    conf["paginas"] = doc_pdf.page_count
    conf["paginas_esperadas"] = len(paginas)
    if doc_pdf.page_count != len(paginas):
        conf["problemas"].append(f"PDF tem {doc_pdf.page_count} páginas, esperado {len(paginas)} (alguma página "
                                 f"transbordou)")
    doc_pdf.close()
    (pasta / "manual_conferencia.json").write_text(json.dumps(conf, ensure_ascii=False, indent=1), encoding="utf-8")
    return conf


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    pasta = Path(sys.argv[1])
    if pasta.suffix == ".mpd":
        pasta = pasta.parent
    conf = gerar(pasta)
    print(f"manual.pdf: {conf['paginas']} páginas; imagens em {pasta / 'manual_paginas'}")
    for p in conf["problemas"]:
        print("  PROBLEMA:", p)
    sys.exit(1 if any("não aparece" in p or "transbordou" in p for p in conf["problemas"]) else 0)


if __name__ == "__main__":
    main()
