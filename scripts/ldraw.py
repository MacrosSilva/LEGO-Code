"""Leitor mínimo da biblioteca oficial LDraw.

Resolve nomes de arquivos, percorre referências (linhas tipo 1) acumulando
transformações e devolve pontos de geometria e referências a primitivas.
Unidades: LDU (1 pino = 20 LDU, tijolo = 24 LDU, placa = 8 LDU). Eixo -Y para cima.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import numpy as np

RAIZ_SKILL = Path(__file__).resolve().parent.parent
LDRAW = Path(os.environ.get("LDRAW_DIR", RAIZ_SKILL / "dados" / "ldraw"))
PASTAS = ["parts", "p", "parts/s", "p/48", "models"]


@lru_cache(maxsize=1)
def indice() -> dict[str, Path]:
    """nome em minúsculas (com subpasta s\\ ou 48\\ quando houver) -> caminho."""
    idx: dict[str, Path] = {}
    if not LDRAW.exists():
        raise SystemExit(f"Biblioteca LDraw não encontrada em {LDRAW}. Rode scripts/preparar.py")
    for base in ["parts", "p"]:
        raiz = LDRAW / base
        for p in raiz.rglob("*"):
            if p.is_file():
                rel = p.relative_to(raiz).as_posix().lower()
                idx.setdefault(rel, p)
    return idx


def achar(nome: str) -> Path | None:
    n = nome.strip().replace("\\", "/").lower()
    idx = indice()
    if n in idx:
        return idx[n]
    return None


@lru_cache(maxsize=None)
def linhas(nome: str) -> tuple[str, ...]:
    p = achar(nome)
    if p is None:
        raise FileNotFoundError(nome)
    return tuple(p.read_text(encoding="utf-8", errors="replace").splitlines())


def cabecalho(nome: str) -> dict:
    """Título, categoria e palavras-chave (inclui 'BrickLink xxx' quando o número difere)."""
    ls = linhas(nome)
    titulo = ls[0][2:].strip() if ls and ls[0].startswith("0") else nome
    palavras: list[str] = []
    categoria = None
    for l in ls[:60]:
        t = l.strip()
        if t.startswith("0 !KEYWORDS"):
            palavras += [k.strip() for k in t[len("0 !KEYWORDS"):].split(",") if k.strip()]
        elif t.startswith("0 !CATEGORY"):
            categoria = t[len("0 !CATEGORY"):].strip()
    return {"titulo": titulo, "categoria": categoria, "palavras": palavras}


def _matriz(tok: list[str]) -> np.ndarray:
    x, y, z, a, b, c, d, e, f, g, h, i = map(float, tok[2:14])
    m = np.eye(4)
    m[:3, :3] = [[a, b, c], [d, e, f], [g, h, i]]
    m[:3, 3] = [x, y, z]
    return m


def percorrer(nome: str, m: np.ndarray | None = None, profundidade: int = 0):
    """Gera ('geo', pontos Nx3) e ('ref', nome_primitiva, matriz) recursivamente."""
    if m is None:
        m = np.eye(4)
    if profundidade > 40:
        return
    for l in linhas(nome):
        tok = l.split()
        if not tok:
            continue
        t = tok[0]
        if t == "1" and len(tok) >= 15:
            sub = " ".join(tok[14:])
            mm = m @ _matriz(tok)
            yield ("ref", sub.replace("\\", "/").lower(), mm)
            if achar(sub) is not None:
                yield from percorrer(sub, mm, profundidade + 1)
        elif t in ("3", "4"):
            n = 3 if t == "3" else 4
            pts = np.array(tok[2:2 + 3 * n], dtype=float).reshape(n, 3)
            pts = (m[:3, :3] @ pts.T).T + m[:3, 3]
            yield ("geo", pts)


def todos_os_arquivos(nome: str, vistos: set[str] | None = None) -> list[str]:
    """Lista o arquivo e todas as dependências (para empacotar num .mpd)."""
    if vistos is None:
        vistos = set()
    chave = nome.replace("\\", "/").lower()
    if chave in vistos:
        return []
    vistos.add(chave)
    saida = [chave]
    for l in linhas(nome):
        tok = l.split()
        if tok and tok[0] == "1" and len(tok) >= 15:
            sub = " ".join(tok[14:])
            if achar(sub) is not None:
                saida += todos_os_arquivos(sub, vistos)
    return saida


def ldconfig() -> dict[int, dict]:
    """Cores oficiais LDraw: código -> {nome, valor, borda, linha}."""
    cores = {}
    for l in (LDRAW / "LDConfig.ldr").read_text(encoding="utf-8", errors="replace").splitlines():
        tok = l.split()
        if len(tok) > 6 and tok[0] == "0" and tok[1] == "!COLOUR":
            nome = tok[2]
            kv = {}
            for k in ("CODE", "VALUE", "EDGE"):
                if k in tok:
                    kv[k] = tok[tok.index(k) + 1]
            cores[int(kv["CODE"])] = {"nome": nome, "valor": kv.get("VALUE"),
                                      "borda": kv.get("EDGE"), "linha": l.strip()}
    return cores
