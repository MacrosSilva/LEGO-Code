"""Roda a entrega completa, na ordem, parando no primeiro problema.

  python scripts/entregar.py <pasta_do_projeto>

1. teste do verificador com erros plantados (precisa dar OK)
2. verificação do modelo.mpd (precisa dar APROVADO)
3. visualização 3D + prévias
4. manual.pdf + páginas como imagem
5. pecas.csv, wanted_list_bricklink.xml, relatorio.md

Depois disso, Claude ainda precisa abrir cada página do manual como imagem e preencher a
seção "Conferência visual" do relatorio.md (ver SKILL.md).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def rodar(args, saida=None):
    print(">>", " ".join(str(a) for a in args[1:]))
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    print(p.stdout[-6000:])
    if p.stderr.strip():
        print(p.stderr[-3000:])
    if saida:
        Path(saida).write_text(p.stdout, encoding="utf-8")
    return p.returncode


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    pasta = Path(sys.argv[1]).resolve()
    py = sys.executable
    trabalho = pasta / "_teste_verificador"
    if rodar([py, AQUI / "testar_verificador.py", trabalho], pasta / "teste_verificador.txt") != 0:
        sys.exit("PARADO: o teste do verificador falhou. Corrija o verificador antes de seguir.")
    if rodar([py, AQUI / "verificar.py", pasta / "modelo.mpd", "--json", pasta / "verificacao.json"]) != 0:
        sys.exit("PARADO: o modelo foi REPROVADO. Corrija o construir.py e rode de novo.")
    if rodar([py, AQUI / "visualizar.py", pasta]) != 0:
        sys.exit("PARADO: falha ao gerar a visualização.")
    if rodar([py, AQUI / "manual.py", pasta]) != 0:
        sys.exit("PARADO: o manual tem peça que não aparece na imagem da etapa ou página transbordada.")
    if rodar([py, AQUI / "exportar.py", pasta]) != 0:
        sys.exit("PARADO: falha ao exportar listas.")
    print("ENTREGA GERADA. Falta: conferir cada página em manual_paginas/ e preencher o relatorio.md.")


if __name__ == "__main__":
    main()
