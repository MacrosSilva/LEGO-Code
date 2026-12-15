"""Grade e catálogo, compartilhados por todos os scripts.

Grade: a célula (gx, gz) ocupa x em [20gx, 20gx+20] e z em [20gz, 20gz+20] (LDU).
A camada L (em placas) ocupa y em [-8(L+1), -8L] (LDraw: -Y para cima).
Uma peça com rotação k gira k*90 graus em torno do eixo vertical.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
TOL = 0.6


@lru_cache(maxsize=1)
def catalogo() -> dict:
    return json.loads((RAIZ / "catalogo" / "pecas.json").read_text(encoding="utf-8"))["pecas"]


@lru_cache(maxsize=1)
def cores() -> dict:
    return json.loads((RAIZ / "catalogo" / "cores.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def cor_por_ldraw() -> dict[int, dict]:
    return {c["ldraw"]: c for c in cores().values()}


def achar_cor(nome: str) -> dict:
    """Aceita nome em inglês (Rebrickable) ou em português."""
    n = nome.strip().lower()
    for c in cores().values():
        if c["nome"].lower() == n or c["nome_pt"].lower() == n:
            return c
    raise KeyError(f"cor '{nome}' fora da paleta. Opções: " + ", ".join(
        f"{c['nome_pt']} ({c['nome']})" for c in cores().values()))


def rot_y(k: int) -> np.ndarray:
    k %= 4
    c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=float)


def rot_de_matriz(M: np.ndarray) -> int | None:
    for k in range(4):
        if np.allclose(M, rot_y(k), atol=1e-4):
            return k
    return None


def _caixa_girada(p: dict, R: np.ndarray):
    mn, mx = np.array(p["origem_min"]), np.array(p["origem_max"])
    cantos = np.array([[x, 0, z] for x in (mn[0], mx[0]) for z in (mn[2], mx[2])])
    g = (R @ cantos.T).T
    return g.min(0), g.max(0)


def matriz_da_grade(peca_id: str, x: int, z: int, camada: int, rot: int):
    """Posição LDraw (R, T) para pôr a peça com o canto mínimo na célula (x, z) e a base na camada."""
    p = catalogo()[peca_id]
    R = rot_y(rot)
    gmin, _ = _caixa_girada(p, R)
    T = np.array([20 * x - gmin[0], -8 * camada - p["origem_max"][1], 20 * z - gmin[2]])
    return R, T


def ocupacao(peca_id: str, R: np.ndarray, T: np.ndarray) -> dict:
    """Calcula, a partir da matriz, células ocupadas, pinos de cima e base.

    Devolve erro se a matriz não estiver alinhada à grade.
    """
    p = catalogo()[peca_id]
    k = rot_de_matriz(R)
    if k is None:
        return {"erro": "rotação não é múltiplo de 90 graus em torno do eixo vertical"}
    gmin, _ = _caixa_girada(p, R)
    fx = (gmin[0] + T[0]) / 20
    fz = (gmin[2] + T[2]) / 20
    fy = -(T[1] + p["origem_max"][1]) / 8
    if max(abs(fx - round(fx)), abs(fz - round(fz))) * 20 > TOL or abs(fy - round(fy)) * 8 > TOL:
        return {"erro": f"fora da grade (x={fx:.3f}, z={fz:.3f}, camada={fy:.3f})"}
    L = int(round(fy))
    h = p["altura_placas"]
    mn = np.array(p["origem_min"])

    def celula(ij):
        c = np.array([mn[0] + 10 + 20 * ij[0], 0.0, mn[2] + 10 + 20 * ij[1]])
        w = R @ c + T
        return int(np.floor(w[0] / 20 + 1e-6)), int(np.floor(w[2] / 20 + 1e-6))

    base = [celula(ij) for ij in p["celulas"]]
    return {
        "rot": k,
        "camada": L,
        "topo": L + h,
        "celulas": [(gx, gz, L + d) for (gx, gz) in base for d in range(h)],
        "planta": base,
        "pinos": [celula(ij) for ij in p["pinos_topo"]],
        "aceita": [celula(ij) for ij in p["base_aceita_pinos"]],
    }


def disponivel(peca_id: str, cor_nome: str) -> int | None:
    """Quantas vezes a combinação apareceu em sets (None = nunca produzida)."""
    p = catalogo()[peca_id]
    return p["cores"].get(cor_nome)
