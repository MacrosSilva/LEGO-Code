"""Biblioteca para construir o modelo por script e exportar .mpd (LDraw).

Uso típico (no construir.py do projeto):

    import sys; sys.path.insert(0, r"<skill>/scripts")
    from modelo import Modelo, Voxels, cm_para_placas, cm_para_pinos

    v = Voxels()
    v.camada_ascii(0, ["RRRR", "RRRR"], {"R": "Red"}, altura=3)   # 1 tijolo de altura
    m = Modelo("Meu objeto")
    m.legolizar(v)                       # forma -> peças reais, juntas desencontradas
    m.peca("3068b", "Black", x=0, z=0, camada=3)                   # detalhe manual
    m.planejar_etapas()
    m.salvar("saida", pedido={...})

Unidades: x e z em PINOS (células de 8 mm), camada em PLACAS (3,2 mm). Tijolo = 3 placas.
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import nucleo

PINO_CM = 0.8
PLACA_CM = 0.32


def cm_para_placas(cm: float) -> int:
    return max(1, round(cm / PLACA_CM))


def cm_para_pinos(cm: float) -> int:
    return max(1, round(cm / PINO_CM))


# ---------------------------------------------------------------------------
class Voxels:
    """Forma do objeto: célula (x, z) em pinos, camada em placas -> nome da cor."""

    def __init__(self):
        self.v: dict[tuple[int, int, int], str] = {}

    def __len__(self):
        return len(self.v)

    def por(self, x, z, L, cor):
        self.v[(x, z, L)] = nucleo.achar_cor(cor)["nome"]

    def tirar(self, x, z, L):
        self.v.pop((x, z, L), None)

    def caixa(self, x0, x1, z0, z1, L0, L1, cor):
        """Intervalos meio-abertos: x0 <= x < x1, etc."""
        c = nucleo.achar_cor(cor)["nome"]
        for x in range(x0, x1):
            for z in range(z0, z1):
                for L in range(L0, L1):
                    self.v[(x, z, L)] = c

    def cilindro(self, cx, cz, raio, L0, L1, cor, raio_interno=None):
        """Centro em coordenadas de pino (pode ser x.5 para centro entre pinos)."""
        c = nucleo.achar_cor(cor)["nome"]
        for x in range(int(cx - raio) - 1, int(cx + raio) + 2):
            for z in range(int(cz - raio) - 1, int(cz + raio) + 2):
                d = ((x + 0.5 - cx) ** 2 + (z + 0.5 - cz) ** 2) ** 0.5
                if d <= raio and (raio_interno is None or d > raio_interno):
                    for L in range(L0, L1):
                        self.v[(x, z, L)] = c

    def camada_ascii(self, L, linhas, legenda, altura=1, x0=0, z0=0):
        """Planta vista de cima com a FRENTE EMBAIXO: a última linha é a frente (z = z0),
        a primeira linha é o fundo; coluna j = x (esquerda -> direita, como na vista de frente).
        '.' ou ' ' = vazio. altura em placas."""
        n = len(linhas)
        for i, linha in enumerate(linhas):
            for j, ch in enumerate(linha):
                if ch in ". ":
                    continue
                for d in range(altura):
                    self.por(x0 + j, z0 + (n - 1 - i), L + d, legenda[ch])

    def de_silhuetas(self, frente, lado, legenda, topo=None, placas_por_linha=3, cor_de="frente"):
        """Casco visual: célula cheia se aparece nas três vistas.
        frente: linhas de cima para baixo, coluna = x (esquerda -> direita vista de frente).
        lado:   vista do lado DIREITO (+x): linhas de cima para baixo, coluna = z (coluna 0 = frente).
        topo:   planta com a frente embaixo (mesma convenção de camada_ascii).
        A cor vem da vista indicada em cor_de ('frente' ou 'lado')."""
        H = len(frente)
        assert len(lado) == H, "frente e lado precisam ter o mesmo número de linhas"
        for r in range(H):
            L0 = (H - 1 - r) * placas_por_linha
            for x, cf in enumerate(frente[r]):
                if cf in ". ":
                    continue
                for z, cl in enumerate(lado[r]):
                    if cl in ". ":
                        continue
                    if topo is not None and (z >= len(topo) or x >= len(topo[len(topo) - 1 - z])
                            or topo[len(topo) - 1 - z][x] in ". "):
                        continue
                    ch = cf if cor_de == "frente" else cl
                    for d in range(placas_por_linha):
                        self.por(x, z, L0 + d, legenda[ch])

    def oco(self, espessura=2, manter_camadas_de_baixo=3, manter_camadas_de_cima=3):
        """Esvazia o miolo (economiza peças). Mantém paredes, fundo e tampa."""
        if not self.v:
            return
        Ls = [k[2] for k in self.v]
        Lmin, Lmax = min(Ls), max(Ls)
        cheio = set(self.v)
        tirar = []
        for (x, z, L) in self.v:
            if L < Lmin + manter_camadas_de_baixo or L > Lmax - manter_camadas_de_cima:
                continue
            dentro = all((x + dx, z + dz, L) in cheio
                         for dx in range(-espessura, espessura + 1)
                         for dz in range(-espessura, espessura + 1))
            if dentro:
                tirar.append((x, z, L))
        removidas = {k: self.v.pop(k) for k in tirar}
        # nada pode ficar pendurado sobre o vão de dentro (seria impossível encaixar depois):
        # toda célula que ficou sem apoio ganha de volta a coluna embaixo dela
        for L in range(Lmin + 1, Lmax + 1):
            for (x, z, LL) in [k for k in self.v if k[2] == L]:
                y = L - 1
                while (x, z, y) not in self.v and (x, z, y) in removidas:
                    self.v[(x, z, y)] = removidas.pop((x, z, y))
                    y -= 1

    def deslocar(self, dx=0, dz=0, dL=0):
        self.v = {(x + dx, z + dz, L + dL): c for (x, z, L), c in self.v.items()}

    def limites(self):
        a = np.array(list(self.v))
        return a.min(0), a.max(0)


# ---------------------------------------------------------------------------
@dataclass
class Peca:
    id: str
    cor: str
    x: int
    z: int
    camada: int
    rot: int = 0
    sub: str = "principal"
    etapa: int | None = None
    oc: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.id not in nucleo.catalogo():
            raise KeyError(f"peça {self.id} não está no catálogo verificado")
        self.cor = nucleo.achar_cor(self.cor)["nome"]
        if nucleo.disponivel(self.id, self.cor) is None:
            ops = ", ".join(list(nucleo.catalogo()[self.id]["cores"])[:12])
            raise ValueError(f"{self.id} nunca foi produzida em {self.cor}. Cores comuns: {ops}")
        R, T = nucleo.matriz_da_grade(self.id, self.x, self.z, self.camada, self.rot)
        self.R, self.T = R, T
        self.oc = nucleo.ocupacao(self.id, R, T)


BASICAS_TIJOLO = ["3001", "3002", "3003", "3004", "3005", "3010", "3009", "3008", "2456", "3007",
                  "3622", "6111", "6112", "3006"]
BASICAS_PLACA = ["3020", "3021", "3022", "3023", "3024", "3710", "3666", "3460", "3795", "3034",
                 "3623", "4477", "3832", "3031", "3032", "3035", "3958", "3036"]


class Modelo:
    def __init__(self, nome: str, autor: str = "Claude (skill lego-de-qualquer-coisa)"):
        self.nome = nome
        self.autor = autor
        self.pecas: list[Peca] = []
        self.subs: dict[str, dict] = {"principal": {"titulo": nome}}
        self.etapas: dict[str, list[list]] = {}
        self.min_uso = 3  # combinação peça+cor precisa ter aparecido em pelo menos 3 sets

    # -- montagem manual ----------------------------------------------------
    def submontagem(self, nome: str, titulo: str | None = None, pai: str = "principal"):
        self.subs.setdefault(nome, {"titulo": titulo or nome, "pai": pai})
        return nome

    def descendentes(self, sub: str) -> set[str]:
        out = {sub}
        mudou = True
        while mudou:
            mudou = False
            for s, info in self.subs.items():
                if info.get("pai", "principal") in out and s not in out and s != "principal":
                    out.add(s)
                    mudou = True
        return out

    def peca(self, id, cor, x, z, camada, rot=0, sub="principal"):
        if sub not in self.subs:
            self.submontagem(sub)
        p = Peca(str(id), cor, x, z, camada, rot, sub)
        self.pecas.append(p)
        return p

    def remover(self, p: Peca):
        self.pecas.remove(p)

    # -- legolização --------------------------------------------------------
    def _candidatas(self, cor, altura):
        cat = nucleo.catalogo()
        ids = BASICAS_TIJOLO if altura == 3 else BASICAS_PLACA
        out = []
        for pid in ids:
            p = cat[pid]
            uso = p["cores"].get(cor)
            if uso is None or uso < self.min_uso:
                continue
            for rot in ((0, 1) if p["largura_x"] != p["largura_z"] else (0,)):
                w, d = (p["largura_x"], p["largura_z"]) if rot == 0 else (p["largura_z"], p["largura_x"])
                out.append((pid, rot, w, d, uso))
        return out

    def legolizar(self, vox: Voxels, sub="principal", tentativas=40, semente=1, so_placas=False):
        """Converte a forma em tijolos/placas reais com juntas desencontradas.

        Faz várias tentativas e fica com a que tem menos grupos soltos e menos ligações fracas.
        Devolve um dicionário com o resultado da melhor tentativa.
        """
        if sub not in self.subs:
            self.submontagem(sub)
        melhor = None
        for t in range(tentativas):
            pecas = self._legolizar_uma(vox, sub, random.Random(semente + t), so_placas)
            existentes = [p for p in self.pecas if p.sub == sub]
            pecas = self._reparar(pecas, existentes)
            comp, fracas = _avaliar_conexao(pecas + existentes)
            nota = (comp, fracas, len(pecas))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, pecas)
            if comp == 1 and fracas == 0:
                break
        self.pecas += melhor[1]
        return {"grupos_soltos": melhor[0][0], "ligacoes_de_1_pino": melhor[0][1], "pecas": melhor[0][2]}

    def _reparar(self, pecas: list, existentes: list, rodadas=300):
        """Liga grupos soltos fundindo uma peça do grupo com uma vizinha (mesma camada, cor e altura)
        numa peça maior do catálogo. A ligação pode vir por cima ou por baixo."""
        cat = nucleo.catalogo()
        for _ in range(rodadas):
            todas = pecas + existentes
            pares = _conexoes(todas)
            pai = list(range(len(todas)))

            def f(a):
                while pai[a] != a:
                    pai[a] = pai[pai[a]]
                    a = pai[a]
                return a
            for (i, j) in pares:
                pai[f(i)] = f(j)
            grupos = defaultdict(list)
            for i in range(len(todas)):
                grupos[f(i)].append(i)
            if len(grupos) <= 1:
                return pecas
            principal = max(grupos.values(), key=len)
            ip = set(principal)
            fundiu = False
            for g in sorted(grupos.values(), key=len):
                if set(g) == ip:
                    continue
                for i in g:
                    if i >= len(pecas):
                        continue
                    a = pecas[i]
                    ca = set(a.oc["planta"])
                    for j in range(len(pecas)):
                        if j == i or j in g:
                            continue
                        b = pecas[j]
                        if (b.camada, b.cor, b.oc["topo"]) != (a.camada, a.cor, a.oc["topo"]):
                            continue
                        cb = set(b.oc["planta"])
                        if not any((x + dx, z + dz) in cb for (x, z) in ca
                                   for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                            continue
                        uni = ca | cb
                        xs = [x for x, _ in uni]
                        zs = [z for _, z in uni]
                        w, d = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1
                        if w * d != len(uni):
                            continue
                        altura = a.oc["topo"] - a.camada
                        ids = BASICAS_TIJOLO if altura == 3 else BASICAS_PLACA
                        for pid in ids:
                            pc = cat[pid]
                            uso = pc["cores"].get(a.cor)
                            if uso is None or uso < self.min_uso:
                                continue
                            rot = 0 if (pc["largura_x"], pc["largura_z"]) == (w, d) else \
                                1 if (pc["largura_z"], pc["largura_x"]) == (w, d) else None
                            if rot is None:
                                continue
                            nova = Peca(pid, a.cor, min(xs), min(zs), a.camada, rot, a.sub)
                            for k in sorted((i, j), reverse=True):
                                pecas.pop(k)
                            pecas.append(nova)
                            fundiu = True
                            break
                        if fundiu:
                            break
                    if fundiu:
                        break
                if fundiu:
                    break
            if not fundiu:
                return pecas
        return pecas

    def _legolizar_uma(self, vox: Voxels, sub, rnd: random.Random, so_placas):
        livre = dict(vox.v)
        ocupado_por: dict[tuple, int] = {}
        for i, p in enumerate(self.pecas):  # peças já existentes contam como apoio e ocupam lugar
            for c in p.oc["celulas"]:
                livre.pop(c, None)
                ocupado_por[c] = -1 - i
        pecas: list[Peca] = []
        Ls = sorted({k[2] for k in livre})
        cand_cache = {}

        def opcoes_para(x, z, L, cor, area_max=None):
            out = []
            for altura in ((1,) if so_placas else (3, 1)):
                key = (cor, altura)
                if key not in cand_cache:
                    cand_cache[key] = self._candidatas(cor, altura)
                for (pid, rot, w, d, uso) in cand_cache[key]:
                    if area_max and w * d > area_max:
                        continue
                    for ox in range(-(w - 1), 1):
                        for oz in range(-(d - 1), 1):
                            x0, z0 = x + ox, z + oz
                            if any(livre.get((x0 + a, z0 + b, L + h)) != cor
                                   for a in range(w) for b in range(d) for h in range(altura)):
                                continue
                            abaixo = {ocupado_por.get((x0 + a, z0 + b, L - 1))
                                      for a in range(w) for b in range(d)} - {None}
                            vol = w * d * altura
                            nota = vol + 6.0 * len(abaixo) + 0.002 * min(uso, 500) + rnd.random() * 0.8
                            if len(abaixo) == 1 and w * d > 1 and L > Ls[0]:
                                nota -= 3.0  # coluna empilhada igual: junta alinhada
                            if not abaixo and L > Ls[0]:
                                nota -= 25.0 * altura  # sem apoio: placa, para a camada de cima amarrar
                            out.append((nota, pid, rot, x0, z0, w, d, altura, len(abaixo)))
            return out

        def por_peca(op, cor):
            _, pid, rot, x0, z0, w, d, altura, _ = op
            p = Peca(pid, cor, x0, z0, L, rot, sub)
            idx = len(pecas)
            pecas.append(p)
            for c in p.oc["celulas"]:
                livre.pop(c, None)
                ocupado_por[c] = idx

        def apoiada(x, z, L):
            return (x, z, L - 1) in ocupado_por

        for L in Ls:
            celulas = [k for k in livre if k[2] == L]
            if not celulas:
                continue
            # 1a passada: cada célula sem apoio embaixo recebe uma peça que a liga a uma célula apoiada
            # (busca com retrocesso: acha a combinação sempre que ela existe)
            if L > Ls[0]:
                self._ligar_soltas(L, celulas, livre, ocupado_por, pecas, opcoes_para, por_peca, apoiada, rnd)
            # 2a passada: o resto, peça maior e mais amarrada primeiro
            ordem_x = rnd.random() < 0.5
            inv = rnd.random() < 0.5
            resto = sorted([k for k in livre if k[2] == L],
                           key=lambda k: ((k[0], k[1]) if ordem_x else (k[1], k[0])), reverse=inv)
            for (x, z, _) in resto:
                if (x, z, L) not in livre:
                    continue
                cor = livre[(x, z, L)]
                ops = opcoes_para(x, z, L, cor)
                if not ops:
                    raise ValueError(
                        f"Sem peça básica em {cor} para a célula {(x, z, L)}. "
                        f"Troque a cor ou use placas (so_placas=True).")
                por_peca(max(ops), cor)
        return pecas

    def _ligar_soltas(self, L, celulas, livre, ocupado_por, pecas, opcoes_para, por_peca, apoiada, rnd,
                      limite=20000):
        soltas = [k for k in celulas if not apoiada(*k)]
        if not soltas:
            return

        def ops_de(k):
            x, z, _ = k
            if k not in livre:
                return None  # já coberta
            return [o for o in opcoes_para(x, z, L, livre[k], area_max=6) if o[8] > 0]

        # células que não têm como se ligar nem no começo (balanço real): ficam para a 2a passada
        alvo = [k for k in soltas if ops_de(k)]
        alvo_set = set(alvo)
        nos = [0]
        # disputa: quantas células soltas encostam em cada célula apoiada
        disputa = defaultdict(int)
        for (x, z, _) in alvo:
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                k2 = (x + dx, z + dz, L)
                if k2 in livre and apoiada(*k2):
                    disputa[k2] += 1

        def custo(o):
            _, _, _, x0, z0, w, d, h, nab = o
            cel = [(x0 + a, z0 + b, L) for a in range(w) for b in range(d)]
            cobre = sum(1 for c in cel if c in alvo_set)
            gasta = sum(disputa.get(c, 0) for c in cel if c not in alvo_set)
            return (gasta - 2 * (cobre - 1), w * d * h, -nab, rnd.random())

        def tirar_ultima():
            p = pecas.pop()
            for c in p.oc["celulas"]:
                livre[c] = p.cor
                ocupado_por.pop(c, None)

        def buscar():
            nos[0] += 1
            if nos[0] > limite:
                return False
            pend = []
            for k in alvo:
                o = ops_de(k)
                if o is None:
                    continue
                if not o:
                    return False  # alguma célula ficou sem saída: volta atrás
                pend.append((len(o), k, o))
            if not pend:
                return True
            _, k, ops = min(pend, key=lambda t: t[0])
            ops.sort(key=custo)
            for o in ops[:10]:
                por_peca(o, livre[k])
                if buscar():
                    return True
                tirar_ultima()
            return False

        n0 = len(pecas)
        if not buscar():
            # sem solução completa: desfaz e liga o que der, gulosamente (o verificador vai acusar o resto)
            while len(pecas) > n0:
                tirar_ultima()
            for k in sorted(alvo, key=lambda k: len(ops_de(k) or [])):
                o = ops_de(k)
                if o:
                    o.sort(key=lambda o: (o[5] * o[6] * o[7], -o[8]))
                    por_peca(o[0], livre[k])

    # -- etapas -------------------------------------------------------------
    def planejar_etapas(self, max_por_etapa=6, max_premontagens=60):
        """Gera a ordem de montagem de cada submontagem e da principal.

        Regras (as mesmas que o verificador cobra): cada peça entra encaixando no que já está
        montado, por cima ou por baixo, com o caminho livre; uma submontagem entra inteira.
        Quando uma peça trava (ficaria prensada ou solta), ela é pré-montada junto com a peça
        vizinha que a segura, e o par entra como um bloco (como nos manuais oficiais).
        """
        n_pre = sum(1 for s in self.subs if s.startswith("pre"))
        for _ in range(max_premontagens + 1):
            self.etapas = {}
            travados = []
            for sub in self.subs:
                itens = [("p", i) for i, p in enumerate(self.pecas) if p.sub == sub]
                itens += [("s", s) for s, info in self.subs.items()
                          if s != "principal" and s != sub and info.get("pai", "principal") == sub
                          and any(p.sub in self.descendentes(s) for p in self.pecas)]
                etapas, trav = _planejar(self, itens, max_por_etapa)
                self.etapas[sub] = etapas
                travados += [(sub, it) for it in trav if it[0] == "p"]
            if not travados:
                return self.etapas
            # cria uma pré-montagem com a primeira peça travada e a vizinha que a segura
            feito = False
            for sub, (_, i) in travados:
                pi = self.pecas[i]
                for j, pj in enumerate(self.pecas):
                    if j == i or pj.sub != sub:
                        continue
                    if _conexoes([pi, pj]):
                        n_pre += 1
                        nome = f"pre{n_pre}"
                        self.submontagem(nome, f"Pré-montagem {n_pre}", pai=sub)
                        pi.sub = nome
                        pj.sub = nome
                        feito = True
                        break
                if feito:
                    break
            if not feito:
                return self.etapas  # sem saída: o verificador vai acusar
        return self.etapas

    # -- saída --------------------------------------------------------------
    def para_mpd(self) -> str:
        if not self.etapas:
            self.planejar_etapas()

        def linha(p: Peca):
            c = nucleo.achar_cor(p.cor)["ldraw"]
            R, T = p.R, p.T
            nums = [*T, *R.flatten()]
            txt = " ".join(_fmt(v) for v in nums)
            return f"1 {c} {txt} {nucleo.catalogo()[p.id]['arquivo']}"

        def arquivo(nome):
            return "principal.ldr" if nome == "principal" else f"{nome}.ldr"

        out = []
        ordem = ["principal"] + [s for s in self.subs if s != "principal"]
        for sub in ordem:
            if sub not in self.etapas or not self.etapas[sub]:
                continue
            out.append(f"0 FILE {arquivo(sub)}")
            out.append(f"0 {self.subs[sub]['titulo']}")
            out.append(f"0 Name: {arquivo(sub)}")
            out.append(f"0 Author: {self.autor}")
            out.append("0 !LICENSE Licensed under CC BY 4.0 : see CAreadme.txt")
            out.append("")
            for etapa in self.etapas[sub]:
                for kind, ref in etapa:
                    if kind == "p":
                        out.append(linha(self.pecas[ref]))
                    else:
                        out.append(f"1 16 0 0 0 1 0 0 0 1 0 0 0 1 {arquivo(ref)}")
                out.append("0 STEP")
            out.append("0 NOFILE")
            out.append("")
        return "\n".join(out) + "\n"

    def salvar(self, pasta, pedido: dict | None = None, nome_arquivo="modelo.mpd"):
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / nome_arquivo).write_text(self.para_mpd(), encoding="utf-8")
        if pedido is not None:
            pedido = dict(pedido)
            pedido.setdefault("nome", self.nome)
            pedido["titulos_submontagens"] = {k: v["titulo"] for k, v in self.subs.items()}
            (pasta / "pedido.json").write_text(json.dumps(pedido, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
        return pasta / nome_arquivo

    def resumo(self) -> dict:
        cel = [c for p in self.pecas for c in p.oc["celulas"]]
        a = np.array(cel)
        larg = (a[:, 0].max() - a[:, 0].min() + 1) * PINO_CM
        prof = (a[:, 1].max() - a[:, 1].min() + 1) * PINO_CM
        alt = (a[:, 2].max() - a[:, 2].min() + 1) * PLACA_CM
        cores = defaultdict(int)
        for p in self.pecas:
            cores[p.cor] += 1
        return {"pecas": len(self.pecas), "largura_cm": round(larg, 1), "profundidade_cm": round(prof, 1),
                "altura_cm": round(alt, 1), "cores": dict(cores)}


def _fmt(v):
    v = float(v)
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return f"{v:.3f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------
def _conexoes(pecas):
    """Pares (i, j, n_pinos): pino de cima de i entra na base de j."""
    topo = defaultdict(list)  # (gx,gz,L) -> i
    for i, p in enumerate(pecas):
        for (gx, gz) in p.oc["pinos"]:
            topo[(gx, gz, p.oc["topo"])].append(i)
    pares = defaultdict(int)
    for j, p in enumerate(pecas):
        for (gx, gz) in p.oc["aceita"]:
            for i in topo.get((gx, gz, p.oc["camada"]), []):
                if i != j:
                    pares[(i, j)] += 1
    return pares


def _avaliar_conexao(pecas):
    if not pecas:
        return 0, 0
    pares = _conexoes(pecas)
    pai = list(range(len(pecas)))

    def f(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a
    for (i, j) in pares:
        pai[f(i)] = f(j)
    comp = len({f(i) for i in range(len(pecas))})
    # ligações fracas: peça (com mais de 1 célula) presa por um único pino no total
    grau = defaultdict(int)
    for (i, j), n in pares.items():
        grau[i] += n
        grau[j] += n
    fracas = sum(1 for i, p in enumerate(pecas) if grau[i] == 1 and len(p.oc["planta"]) > 1)
    return comp, fracas


def _planejar(m: Modelo, itens, max_por_etapa):
    """Ordem gulosa: menor camada primeiro, cada item precisa encaixar e ter caminho livre."""
    if not itens:
        return [], []

    desc = {}

    def da_unidade(item):
        if item[0] == "p":
            return [m.pecas[item[1]]]
        if item[1] not in desc:
            desc[item[1]] = m.descendentes(item[1])
        return [p for p in m.pecas if p.sub in desc[item[1]]]

    def cels(item):
        return [c for p in da_unidade(item) for c in p.oc["celulas"]]

    def pinos_e_bases(item):
        return da_unidade(item)

    colocadas_cel: set = set()
    colocadas_pecas: list[Peca] = []
    restantes = list(itens)
    etapas = []
    chao = min(c[2] for it in itens for c in cels(it))

    def encaixa(item):
        if min(c[2] for c in cels(item)) == chao:
            return True  # apoiada na mesa
        if not colocadas_pecas:
            return False
        novas = pinos_e_bases(item)
        pares = _conexoes(colocadas_pecas + novas)
        n0 = len(colocadas_pecas)
        return any((i < n0) != (j < n0) for (i, j) in pares)

    def caminho(item):
        cs = cels(item)
        if not colocadas_cel:
            return True
        colunas = defaultdict(list)
        for (x, z, L) in cs:
            colunas[(x, z)].append(L)
        ocup_col = defaultdict(list)
        for (x, z, L) in colocadas_cel:
            ocup_col[(x, z)].append(L)
        cima = all(all(L2 < min(Ls) for L2 in ocup_col.get(k, [])) for k, Ls in colunas.items())
        baixo = all(all(L2 > max(Ls) for L2 in ocup_col.get(k, [])) for k, Ls in colunas.items())
        return cima or baixo

    def camada_min(item):
        return min(c[2] for c in cels(item))

    while restantes:
        etapa = []
        camada_ref = None
        while len(etapa) < max_por_etapa:
            ok = [it for it in restantes if encaixa(it) and caminho(it)]
            if camada_ref is not None:
                ok = [it for it in ok if camada_min(it) == camada_ref and it[0] == "p"]
            if not ok:
                break
            ok.sort(key=lambda it: (camada_min(it), 0 if it[0] == "p" else 1, -len(cels(it)),
                                    min(c[1] for c in cels(it)), min(c[0] for c in cels(it))))
            it = ok[0]
            if it[0] == "s" and etapa:
                break
            etapa.append(it)
            restantes.remove(it)
            colocadas_cel.update(cels(it))
            colocadas_pecas.extend(pinos_e_bases(it))
            if it[0] == "s":
                break  # submontagem entra sozinha na etapa
            camada_ref = camada_min(it)
        if not etapa:
            # nada encaixa: devolve o resto numa etapa (o verificador vai acusar) e avisa quem travou
            etapas.append(list(restantes))
            return etapas, list(restantes)
        etapas.append(etapa)
    return etapas, []
