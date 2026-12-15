"""Prova que o verificador acusa erros plantados.

  python scripts/testar_verificador.py [pasta_de_trabalho]

1. Monta um modelo válido (base, corpo, base giratória, cabeça em submontagem) e exige APROVADO.
2. Planta um erro por vez e exige que a verificação certa dê FALHA.
Sai com código 1 se o verificador deixar passar qualquer erro plantado.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo import Modelo, Voxels  # noqa: E402
import verificar  # noqa: E402


def modelo_valido():
    m = Modelo("Teste do verificador")
    m.peca("3958", "Dark Bluish Gray", x=0, z=0, camada=0)  # placa 6x6
    v = Voxels()
    v.caixa(1, 5, 1, 5, 1, 10, "Red")
    m.legolizar(v)
    m.peca("3680c02", "Black", x=2, z=2, camada=10)
    m.submontagem("cabeca", "Cabeça")
    v2 = Voxels()
    v2.caixa(1, 5, 1, 5, 11, 17, "Yellow")
    m.legolizar(v2, sub="cabeca")
    m.planejar_etapas()
    return m


PEDIDO = {"pecas_min": 5, "pecas_max": 200, "uso": "exibicao", "partes_moveis": "cabeça gira"}


def rodar(pasta: Path, texto: str, pedido=PEDIDO):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "modelo.mpd").write_text(texto, encoding="utf-8")
    (pasta / "pedido.json").write_text(json.dumps(pedido, ensure_ascii=False), encoding="utf-8")
    rel, _ = verificar.verificar(pasta / "modelo.mpd")
    return {i["verificacao"]: i for i in rel.itens}


def inserir_na_primeira_etapa(texto, linha):
    ls = texto.splitlines()
    k = next(i for i, l in enumerate(ls) if l.startswith("1 "))
    ls.insert(k, linha)
    return "\n".join(ls) + "\n"


def inserir_antes_do_fim_principal(texto, linha):
    ls = texto.splitlines()
    k = ls.index("0 NOFILE")
    ls.insert(k, linha)
    ls.insert(k + 1, "0 STEP")
    return "\n".join(ls) + "\n"


def main():
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="teste_verif_"))
    m = modelo_valido()
    ok_txt = m.para_mpd()
    resultados = []

    r = rodar(base / "00_valido", ok_txt)
    falhas = [k for k, v in r.items() if v["status"] == "falha"]
    resultados.append(("modelo válido passa em tudo", not falhas, falhas))

    linhas_pecas = [l for l in ok_txt.splitlines() if l.startswith("1 ") and not l.endswith(".ldr")]
    l0 = linhas_pecas[3]
    tok = l0.split()

    def mover(tok, dx=0, dy=0, dz=0):
        t = list(tok)
        t[2] = str(float(t[2]) + dx)
        t[3] = str(float(t[3]) + dy)
        t[4] = str(float(t[4]) + dz)
        return " ".join(t)

    casos = []
    # 1 peça flutuando bem acima do modelo
    casos.append(("peça flutuando", inserir_antes_do_fim_principal(ok_txt, "1 4 200 -400 200 1 0 0 0 1 0 0 0 1 3001.dat"),
                  ["encaixe", "conjunto"]))
    # 2 peça duplicada no mesmo lugar (sobreposta)
    casos.append(("peça sobreposta (mesmo lugar)", inserir_antes_do_fim_principal(ok_txt, l0), ["colisao"]))
    # 3 peça meio sobreposta (deslocada 1 pino)
    casos.append(("peça meio sobreposta (1 pino ao lado)",
                  inserir_antes_do_fim_principal(ok_txt, mover(tok, dx=20)), ["colisao"]))
    # 4 peça fora da grade
    casos.append(("peça fora da grade (5 LDU)", ok_txt.replace(l0, mover(tok, dx=5)), ["grade"]))
    # 5 peça inventada
    casos.append(("peça inventada", inserir_antes_do_fim_principal(ok_txt, "1 4 0 -100 0 1 0 0 0 1 0 0 0 1 99999.dat"),
                  ["catalogo"]))
    # 6 cor nunca produzida nessa peça (base giratória em verde-limão)
    lt = next(l for l in ok_txt.splitlines() if "3680c02" in l)
    t = lt.split()
    t[1] = "27"  # Lime
    casos.append(("cor inexistente para a peça", ok_txt.replace(lt, " ".join(t)), ["catalogo"]))
    # 7 ordem impossível: peça do topo do corpo na primeira etapa
    topo = max((l for l in linhas_pecas if "3680c02" not in l), key=lambda l: -float(l.split()[3]))
    t7 = ok_txt.replace(topo + "\n", "", 1)
    t7 = inserir_na_primeira_etapa(t7, topo)
    casos.append(("etapa fora de ordem (peça antes do apoio)", t7, ["montagem"]))
    # 8 peça prensada: uma peça do meio do corpo vai para a última etapa
    meio = [l for l in linhas_pecas if abs(float(l.split()[3]) - (-8 * 4 - 24 + 24)) < 30 and "3958" not in l]
    meio = sorted(linhas_pecas[1:], key=lambda l: abs(float(l.split()[3]) + 40))[0]
    t8 = ok_txt.replace(meio + "\n", "", 1)
    t8 = inserir_antes_do_fim_principal(t8, meio)
    casos.append(("peça prensada (entra depois do que fica em cima)", t8, ["montagem"]))
    # 9 tomba: braço comprido e pesado para um lado
    m9 = Modelo("tomba")
    m9.peca("3022", "Red", x=0, z=0, camada=0)
    for k in range(6):
        m9.peca("3003", "Red", x=0, z=0, camada=1 + 3 * k)
    for k in range(3):
        m9.peca("3006", "Red", x=0, z=0, camada=19 + 3 * k)
    m9.planejar_etapas()
    casos.append(("centro de massa fora da base", m9.para_mpd(), ["equilibrio"],
                  {"uso": "exibicao"}))
    # 10 frágil: bloco pesado pendurado por 1 pino
    m10 = Modelo("fragil")
    m10.peca("3958", "Black", x=0, z=0, camada=0)
    m10.peca("3005", "Black", x=0, z=0, camada=1)
    v = Voxels()
    v.caixa(0, 6, 0, 6, 4, 13, "White")
    m10.legolizar(v)
    m10.planejar_etapas()
    casos.append(("bloco pesado preso por 1 pino", m10.para_mpd(), ["fragilidade"], {"uso": "exibicao"}))
    # 11 giro bloqueado: peça fixa ao lado da cabeça, na altura dela
    m11 = modelo_valido()
    m11.peca("3005", "Red", x=4, z=4, camada=10)
    m11.peca("3005", "Red", x=4, z=4, camada=13)
    m11.planejar_etapas()
    casos.append(("parte giratória bate ao girar", m11.para_mpd(), ["movimento"]))
    # 12 parte móvel travada: cabeça presa também a uma coluna fixa
    m12 = Modelo("travada")
    m12.peca("3958", "Dark Bluish Gray", x=0, z=0, camada=0)
    m12.peca("3680c02", "Black", x=2, z=2, camada=1)
    m12.peca("3024", "Red", x=0, z=0, camada=1)   # coluna fixa de 2 placas 1x1
    m12.peca("3024", "Red", x=0, z=0, camada=2)
    m12.submontagem("cabeca")
    m12.peca("3022", "Yellow", x=2, z=2, camada=2, sub="cabeca")  # sobre a base giratória
    m12.peca("3031", "Yellow", x=0, z=0, camada=3, sub="cabeca")  # tampa presa à coluna E à 3022
    m12.planejar_etapas()
    t12 = m12.para_mpd()
    casos.append(("parte móvel presa a peça fixa", t12, ["movimento"]))

    # 13 submontagem que termina em dois pedaços (desmancharia ao ser levantada)
    m13 = Modelo("sub em pedaços")
    m13.peca("3958", "Dark Bluish Gray", x=0, z=0, camada=0)
    m13.submontagem("bracos", "Braços")
    m13.peca("3005", "Red", x=0, z=0, camada=1, sub="bracos")
    m13.peca("3005", "Red", x=4, z=4, camada=1, sub="bracos")
    m13.planejar_etapas()
    casos.append(("submontagem em dois pedaços", m13.para_mpd(), ["montagem"], {"uso": "exibicao"}))

    for i, caso in enumerate(casos, 1):
        nome, texto, esperadas = caso[0], caso[1], caso[2]
        ped = caso[3] if len(caso) > 3 else PEDIDO
        r = rodar(base / f"{i:02d}", texto, ped)
        pegou = [e for e in esperadas if r.get(e, {}).get("status") == "falha"]
        ok = len(pegou) == len(esperadas)
        resultados.append((f"erro plantado: {nome} -> acusado por {', '.join(esperadas)}", ok,
                           {k: v["status"] for k, v in r.items()}))

    tudo = True
    for nome, ok, info in resultados:
        print(("PASSOU " if ok else "FALHOU ") + nome)
        if not ok:
            print("        ", info)
            tudo = False
    print("pasta dos casos:", base.name)  # só o nome: o relatório não leva caminhos da máquina
    print("RESULTADO DO TESTE DO VERIFICADOR:", "OK" if tudo else "FALHOU")
    sys.exit(0 if tudo else 1)


if __name__ == "__main__":
    main()
