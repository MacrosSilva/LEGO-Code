"""Lista de peças (CSV), Wanted List do BrickLink (XML) e relatório final.

  python scripts/exportar.py <pasta>

Lê modelo.mpd, pedido.json, verificacao.json, teste_verificador.txt e manual_conferencia.json
(o que existir) e grava pecas.csv, wanted_list_bricklink.xml e relatorio.md.
"""
from __future__ import annotations

import csv
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mpd  # noqa: E402
import nucleo  # noqa: E402

NAO_VERIFICADO = [
    "Preço médio: a página de preços do BrickLink bloqueia acesso automático e a skill não faz login. "
    "A coluna de preço fica vazia, com o link da tabela de preço de cada item; importe a Wanted List no "
    "BrickLink para ver os preços reais. Por isso o orçamento não foi conferido.",
    "Disponibilidade à venda agora: a skill confere que a combinação peça+cor foi produzida (Rebrickable) "
    "e quantas vezes apareceu em sets. Isso indica facilidade de achar, mas não garante estoque hoje.",
    "Força real de encaixe: a análise de fragilidade é uma estimativa (massa por volume e carga por pino). "
    "Encaixe, colisão, ordem de montagem e equilíbrio são exatos dentro da grade; a resistência a quedas "
    "e ao manuseio só a montagem real confirma.",
    "Espaço para os dedos: o verificador confere que a peça tem caminho livre na vertical, não o espaço "
    "para a mão durante a montagem.",
    "Rampas e peças redondas são tratadas pela caixa que as envolve (mais conservador): podem ser recusadas "
    "posições que na prática caberiam, nunca o contrário.",
    "Tom das cores: as cores do desenho seguem a tabela LDraw e podem diferir um pouco das peças reais.",
    "Códigos BrickLink das peças: vêm da marcação oficial do LDraw quando o número difere; nos demais casos "
    "o número é o mesmo do LDraw/Rebrickable. A importação da Wanted List no BrickLink acusa qualquer item "
    "não reconhecido.",
]


def gerar(pasta: Path):
    mp = mpd.ler(pasta / "modelo.mpd")
    pecas = mpd.achatar(mp)
    cat = nucleo.catalogo()
    cores = nucleo.cor_por_ldraw()
    cont = Counter((p["id"], p["cor"]) for p in pecas)
    linhas = []
    for (pid, cor), q in sorted(cont.items(), key=lambda kv: (cores[kv[0][1]]["nome_pt"], kv[0][0])):
        c = cores[cor]
        info = cat[pid]
        bl = info["bricklink"]
        linhas.append({
            "codigo_bricklink": bl,
            "codigo_ldraw": pid,
            "descricao": info["nome_rebrickable"],
            "cor": c["nome_pt"],
            "cor_bricklink": c["nome"],
            "cor_bricklink_id": c["bricklink"],
            "quantidade": q,
            "preco_medio_brl": "",
            "preco_status": "não verificado (sem acesso automático ao BrickLink)",
            "link_preco": f"https://www.bricklink.com/v2/catalog/catalogitem.page?P={bl}&C={c['bricklink']}#T=P",
            "aparicoes_em_sets": info["cores"].get(c["nome"], 0),
        })
    with open(pasta / "pecas.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(linhas)

    inv = ET.Element("INVENTORY")
    for l in linhas:
        it = ET.SubElement(inv, "ITEM")
        ET.SubElement(it, "ITEMTYPE").text = "P"
        ET.SubElement(it, "ITEMID").text = l["codigo_bricklink"]
        ET.SubElement(it, "COLOR").text = str(l["cor_bricklink_id"])
        ET.SubElement(it, "MINQTY").text = str(l["quantidade"])
    ET.indent(inv)
    xml = ET.tostring(inv, encoding="unicode")
    (pasta / "wanted_list_bricklink.xml").write_text(xml + "\n", encoding="utf-8")
    # confere que o XML lido de volta bate com a lista
    lido = ET.parse(pasta / "wanted_list_bricklink.xml").getroot()
    soma = sum(int(i.findtext("MINQTY")) for i in lido.findall("ITEM"))
    assert soma == len(pecas), "XML não bate com o número de peças"
    return linhas, len(pecas)


def relatorio(pasta: Path, linhas, n):
    ped = json.loads((pasta / "pedido.json").read_text(encoding="utf-8")) if (pasta / "pedido.json").exists() else {}
    ver = json.loads((pasta / "verificacao.json").read_text(encoding="utf-8")) if (pasta / "verificacao.json").exists() else None
    teste = (pasta / "teste_verificador.txt").read_text(encoding="utf-8") if (pasta / "teste_verificador.txt").exists() else None
    conf = json.loads((pasta / "manual_conferencia.json").read_text(encoding="utf-8")) if (pasta / "manual_conferencia.json").exists() else None
    r = []
    r.append(f"# Relatório — {ped.get('nome', 'Modelo')}\n")
    r.append(f"Gerado em {date.today().strftime('%d/%m/%Y')} pela skill lego-de-qualquer-coisa.\n")
    r.append("## Pedido\n")
    for k, rot in [("objeto", "Objeto"), ("altura_cm", "Altura pedida (cm)"), ("pecas_min", "Mínimo de peças"),
                   ("pecas_max", "Máximo de peças"), ("partes_moveis", "Partes móveis"), ("uso", "Uso"),
                   ("estilo", "Estilo"), ("detalhes_obrigatorios", "Detalhes que não podem faltar"),
                   ("orcamento_brl", "Orçamento (R$)")]:
        if k in ped:
            v = ped[k]
            v = ", ".join(v) if isinstance(v, list) else v
            r.append(f"- {rot}: {v}")
    r.append("")
    r.append("## Resultado\n")
    if ver:
        r.append(f"- Peças: {ver.get('n_pecas')} ({len(linhas)} tipos diferentes de peça+cor)")
        r.append(f"- Tamanho: {ver.get('largura_cm')} x {ver.get('profundidade_cm')} cm de base, "
                 f"{ver.get('altura_cm')} cm de altura")
        r.append(f"- Verificação: **{'APROVADO' if ver['aprovado'] else 'REPROVADO'}**\n")
        r.append("| Verificação | Resultado | Detalhe |")
        r.append("|---|---|---|")
        for it in ver["verificacoes"]:
            st = {"ok": "OK", "alerta": "Atenção", "falha": "FALHA"}[it["status"]]
            r.append(f"| {it['verificacao']} | {st} | {it['resumo']} |")
        r.append("")
        for it in ver["verificacoes"]:
            if it["detalhes"]:
                r.append(f"**{it['verificacao']}**\n")
                for d in it["detalhes"][:40]:
                    r.append(f"- {d}")
                r.append("")
    r.append("## Teste do próprio verificador (erros plantados)\n")
    if teste:
        r.append("```\n" + teste.strip() + "\n```\n")
    else:
        r.append("Não executado.\n")
    r.append("## Manual\n")
    if conf:
        r.append(f"- {conf['paginas']} páginas, {len(conf['etapas'])} etapas.")
        r.append("- Visibilidade medida por código: cada peça nova de cada etapa foi pintada com uma cor única "
                 "e contada em pixels na imagem da etapa.")
        if conf["problemas"]:
            for p in conf["problemas"]:
                r.append(f"  - {p}")
        else:
            r.append("  - Todas as peças novas aparecem na imagem da sua etapa.")
    r.append("\n### Conferência visual das páginas (Claude, olhando cada página como imagem)\n")
    r.append("PENDENTE — substituir por: páginas conferidas, o que foi visto e o que foi corrigido.\n")
    r.append("## O que NÃO foi possível verificar\n")
    for t in NAO_VERIFICADO:
        r.append(f"- {t}")
    r.append("\n## Arquivos\n")
    for nome, desc in [("modelo.mpd", "modelo LDraw (abre no BrickLink Studio, LeoCAD, LDView)"),
                       ("modelo_3d.html", "visualização 3D, abre com dois cliques no navegador"),
                       ("manual.pdf", "manual de montagem"),
                       ("pecas.csv", "lista de peças com código, cor, quantidade e link de preço"),
                       ("wanted_list_bricklink.xml", "importar em BrickLink > Want > Upload"),
                       ("previa.png", "vistas de frente, lado, costas e 3/4")]:
        if (pasta / nome).exists():
            r.append(f"- `{nome}` — {desc}")
    (pasta / "relatorio.md").write_text("\n".join(r) + "\n", encoding="utf-8")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    pasta = Path(sys.argv[1])
    linhas, n = gerar(pasta)
    relatorio(pasta, linhas, n)
    print(f"pecas.csv ({len(linhas)} linhas, {n} peças), wanted_list_bricklink.xml, relatorio.md")


if __name__ == "__main__":
    main()
