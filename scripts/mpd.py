"""Leitura de .mpd (LDraw multi-part) com etapas e submontagens."""
from __future__ import annotations

from pathlib import Path

import numpy as np


def ler(caminho) -> dict:
    texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    arquivos: dict[str, list[str]] = {}
    ordem: list[str] = []
    atual = None
    for l in texto.splitlines():
        t = l.strip()
        if t.startswith("0 FILE "):
            atual = t[7:].strip().lower()
            arquivos[atual] = []
            ordem.append(atual)
        elif t == "0 NOFILE":
            atual = None
        elif atual is not None:
            arquivos[atual].append(t)
    if not ordem:  # .ldr simples
        arquivos["principal.ldr"] = [l.strip() for l in texto.splitlines()]
        ordem = ["principal.ldr"]

    contextos = {}
    for nome in ordem:
        etapas = [[]]
        for t in arquivos[nome]:
            tok = t.split()
            if not tok:
                continue
            if tok[0] == "0" and len(tok) > 1 and tok[1] in ("STEP", "ROTSTEP"):
                etapas.append([])
            elif tok[0] == "1" and len(tok) >= 15:
                cor = int(tok[1])
                v = list(map(float, tok[2:14]))
                T = np.array(v[0:3])
                M = np.array(v[3:12]).reshape(3, 3)
                ref = " ".join(tok[14:]).lower().replace("\\", "/")
                if ref in arquivos:
                    etapas[-1].append({"tipo": "sub", "nome": ref, "M": M, "T": T, "linha": t})
                else:
                    pid = ref[:-4] if ref.endswith(".dat") else ref
                    etapas[-1].append({"tipo": "peca", "id": pid, "cor": cor, "M": M, "T": T, "linha": t})
        etapas = [e for e in etapas if e]
        contextos[nome] = etapas
    return {"principal": ordem[0], "contextos": contextos, "ordem": ordem}


def achatar(mp: dict) -> list[dict]:
    """Lista de peças em coordenadas do mundo, com contexto e etapa de origem."""
    saida = []

    def rec(nome, M0, T0, caminho):
        for ei, etapa in enumerate(mp["contextos"][nome]):
            for item in etapa:
                M = M0 @ item["M"]
                T = M0 @ item["T"] + T0
                if item["tipo"] == "sub":
                    if item["nome"] in caminho:
                        raise ValueError("submontagem recursiva")
                    rec(item["nome"], M, T, caminho + [item["nome"]])
                else:
                    saida.append({"id": item["id"], "cor": item["cor"], "M": M, "T": T,
                                  "contexto": nome, "etapa": ei, "caminho": caminho})
    rec(mp["principal"], np.eye(3), np.zeros(3), [mp["principal"]])
    return saida
