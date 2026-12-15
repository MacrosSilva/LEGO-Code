"""Verificador do modelo. Lê o .mpd ENTREGUE e confere tudo por código.

  python scripts/verificar.py <pasta_ou_modelo.mpd> [--json saida.json]

Saída: código 0 se nenhuma verificação falhou, 1 se alguma falhou.
Lê também pedido.json (se existir na mesma pasta) para limites de peças, altura, uso e partes móveis.

Verificações
  catalogo     peça no catálogo verificado, cor na paleta, combinação peça+cor produzida (Rebrickable)
  grade        cada peça alinhada à grade (rotação de 90 graus, posição inteira)
  colisao      nenhuma célula ocupada por duas peças (grade) E nenhuma sobreposição das caixas da
               geometria real LDraw (segundo método, independente da grade)
  encaixe      toda peça tem pelo menos 1 pino encaixado (ou é a única peça)
  conjunto     o modelo inteiro é um único conjunto conectado por pinos
  montagem     cada etapa, na ordem do arquivo, tem caminho livre (por cima ou por baixo) e encaixa
               no que já foi montado; nenhuma etapa deixa peça solta; submontagens idem
  equilibrio   centro de massa dentro da base de apoio, com folga (também com a parte móvel girada)
  fragilidade  ligações-ponte com carga alta por pino (estimativa), torres de 1x1
  movimento    parte giratória livre para girar 360 graus e ligada ao resto só pela base giratória
  pedido       número de peças e altura dentro do pedido
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ldraw  # noqa: E402
import mpd  # noqa: E402
import nucleo  # noqa: E402

LIMITES_CARGA = {  # gramas-equivalentes por pino (ver referencias/verificacoes.md)
    "exibicao": {"alerta": 15.0, "falha": 40.0},
    "manuseio": {"alerta": 6.0, "falha": 15.0},
}


class Rel:
    def __init__(self):
        self.itens = []

    def add(self, nome, status, resumo, detalhes=None):
        self.itens.append({"verificacao": nome, "status": status, "resumo": resumo,
                           "detalhes": detalhes or []})

    @property
    def falhou(self):
        return any(i["status"] == "falha" for i in self.itens)


def descrever(p, i):
    c = nucleo.cor_por_ldraw().get(p["cor"], {"nome_pt": str(p["cor"])})
    o = p.get("oc") or {}
    pos = f" em x={min(a for a,_ in o['planta'])}, z={min(b for _,b in o['planta'])}, camada={o['camada']}" \
        if o.get("planta") else ""
    return f"#{i} {p['id']} {c['nome_pt']}{pos}"


# ---------------------------------------------------------------------------
def caixa_real_local(pid: str):
    """Caixa do corpo pela geometria LDraw, recalculada aqui (sem pinos de cima)."""
    if pid in _cache_caixa:
        return _cache_caixa[pid]
    pts = []
    for it in ldraw.percorrer(pid + ".dat"):
        if it[0] == "geo":
            pts.append(it[1])
    P = np.vstack(pts)
    mn, mx = P.min(0), P.max(0)
    # tira a altura dos pinos de cima (4 LDU) se a peça tem pinos
    if nucleo.catalogo()[pid]["pinos_topo"]:
        mn = mn.copy()
        mn[1] += 4.0
    _cache_caixa[pid] = (mn, mx)
    return mn, mx


_cache_caixa: dict = {}


def caixa_mundo(p):
    mn, mx = caixa_real_local(p["id"])
    cantos = np.array([[x, y, z] for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])])
    w = (p["M"] @ cantos.T).T + p["T"]
    return w.min(0), w.max(0)


def conexoes(pecas):
    topo = defaultdict(list)
    for i, p in enumerate(pecas):
        for (gx, gz) in p["oc"]["pinos"]:
            topo[(gx, gz, p["oc"]["topo"])].append(i)
    pares = defaultdict(list)
    for j, p in enumerate(pecas):
        for (gx, gz) in p["oc"]["aceita"]:
            for i in topo.get((gx, gz, p["oc"]["camada"]), []):
                if i != j:
                    pares[(i, j)].append((gx, gz))
    return pares  # (de_baixo, de_cima) -> células dos pinos


def componentes(n, arestas):
    pai = list(range(n))

    def f(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a
    for (i, j) in arestas:
        pai[f(i)] = f(j)
    grupos = defaultdict(list)
    for i in range(n):
        grupos[f(i)].append(i)
    return sorted(grupos.values(), key=len, reverse=True)


def pontes(n, arestas):
    adj = defaultdict(set)
    for (i, j) in arestas:
        if i != j:
            adj[i].add(j)
            adj[j].add(i)
    disc, low, t = {}, {}, [0]
    res = []
    sys.setrecursionlimit(100000)

    def dfs(u, pai):
        disc[u] = low[u] = t[0]
        t[0] += 1
        for v in adj[u]:
            if v not in disc:
                dfs(v, u)
                low[u] = min(low[u], low[v])
                if low[v] > disc[u]:
                    res.append((u, v))
            elif v != pai:
                low[u] = min(low[u], disc[v])
    for u in range(n):
        if u not in disc:
            dfs(u, -1)
    return res


def massa(p):
    return nucleo.catalogo()[p["id"]]["massa_g_estimada"]


def centro(pecas, idx):
    tot, sx, sz, sy = 0.0, 0.0, 0.0, 0.0
    for i in idx:
        p = pecas[i]
        m = massa(p)
        cx = np.mean([a + 0.5 for a, _ in p["oc"]["planta"]])
        cz = np.mean([b + 0.5 for _, b in p["oc"]["planta"]])
        cy = (p["oc"]["camada"] + p["oc"]["topo"]) / 2
        tot += m
        sx += m * cx
        sz += m * cz
        sy += m * cy
    return tot, (sx / tot, sz / tot, sy / tot) if tot else (0, 0, 0)


# ---------------------------------------------------------------------------
def verificar(caminho) -> tuple[Rel, dict]:
    caminho = Path(caminho)
    if caminho.is_dir():
        caminho = caminho / "modelo.mpd"
    pasta = caminho.parent
    pedido = {}
    if (pasta / "pedido.json").exists():
        pedido = json.loads((pasta / "pedido.json").read_text(encoding="utf-8"))
    rel = Rel()
    mp = mpd.ler(caminho)
    pecas = mpd.achatar(mp)
    n = len(pecas)
    cat = nucleo.catalogo()
    cores = nucleo.cor_por_ldraw()

    # catálogo --------------------------------------------------------------
    erros, alertas = [], []
    for i, p in enumerate(pecas):
        if p["id"] not in cat:
            erros.append(f"#{i} peça {p['id']} fora do catálogo verificado")
            continue
        c = cores.get(p["cor"])
        if c is None:
            erros.append(f"#{i} {p['id']}: cor LDraw {p['cor']} fora da paleta")
            continue
        uso = cat[p["id"]]["cores"].get(c["nome"])
        if uso is None:
            erros.append(f"#{i} {p['id']} em {c['nome_pt']}: combinação nunca produzida (Rebrickable)")
        elif uso < 3:
            alertas.append(f"#{i} {p['id']} em {c['nome_pt']}: rara (aparece em {uso} inventário(s))")
    rel.add("catalogo", "falha" if erros else ("alerta" if alertas else "ok"),
            f"{n} peças; {len(erros)} fora do catálogo/cor; {len(alertas)} raras", erros + alertas)
    if erros:
        return rel, {}

    # grade -------------------------------------------------------------------
    erros = []
    for i, p in enumerate(pecas):
        p["oc"] = nucleo.ocupacao(p["id"], p["M"], p["T"])
        if "erro" in p["oc"]:
            erros.append(f"#{i} {p['id']}: {p['oc']['erro']}")
    rel.add("grade", "falha" if erros else "ok", f"{n - len(erros)} de {n} peças alinhadas à grade", erros)
    if erros:
        return rel, {}

    # colisão (dois métodos) --------------------------------------------------
    dono = {}
    choques = set()
    for i, p in enumerate(pecas):
        for c in p["oc"]["celulas"]:
            if c in dono:
                choques.add((dono[c], i))
            else:
                dono[c] = i
    caixas = [caixa_mundo(p) for p in pecas]
    mn = np.array([c[0] for c in caixas])
    mx = np.array([c[1] for c in caixas])
    choques2 = set()
    for i in range(n):
        sob = np.minimum(mx[i], mx[i + 1:]) - np.maximum(mn[i], mn[i + 1:])
        hit = np.where((sob > 0.5).all(axis=1))[0]
        for h in hit:
            choques2.add((i, i + 1 + int(h)))
    det = [f"grade: {descrever(pecas[a], a)} x {descrever(pecas[b], b)}" for a, b in sorted(choques)]
    det += [f"geometria real: {descrever(pecas[a], a)} x {descrever(pecas[b], b)}" for a, b in sorted(choques2)]
    # a caixa real precisa caber nas células declaradas (confere a própria grade)
    for i, p in enumerate(pecas):
        cs = np.array(p["oc"]["celulas"])
        gmin = np.array([cs[:, 0].min() * 20, -8 * (cs[:, 2].max() + 1), cs[:, 1].min() * 20])
        gmax = np.array([(cs[:, 0].max() + 1) * 20, -8 * cs[:, 2].min(), (cs[:, 1].max() + 1) * 20])
        if (caixas[i][0] < gmin - 1.0).any() or (caixas[i][1] > gmax + 1.0).any():
            det.append(f"geometria de {descrever(p, i)} sai das células da grade")
    rel.add("colisao", "falha" if det else "ok",
            f"{len(choques)} choque(s) na grade, {len(choques2)} na geometria real", det)

    # encaixe e conjunto ----------------------------------------------------
    pares = conexoes(pecas)
    grau = defaultdict(int)
    for (i, j), cel in pares.items():
        grau[i] += len(cel)
        grau[j] += len(cel)
    soltas = [descrever(pecas[i], i) for i in range(n) if grau[i] == 0 and n > 1]
    rel.add("encaixe", "falha" if soltas else "ok",
            f"{n - len(soltas)} de {n} peças presas por pino ({sum(len(c) for c in pares.values())} pinos "
            f"encaixados no total)", [f"sem nenhum pino encaixado: {s}" for s in soltas])
    grupos = componentes(n, pares.keys())
    det = []
    if len(grupos) > 1:
        for g in grupos[1:]:
            det.append(f"grupo solto com {len(g)} peça(s): " + "; ".join(descrever(pecas[i], i) for i in g[:6]))
    rel.add("conjunto", "falha" if len(grupos) > 1 else "ok",
            f"{len(grupos)} conjunto(s) conectado(s)", det)

    # montagem --------------------------------------------------------------
    rel_montagem(rel, mp, pecas)

    # equilíbrio ------------------------------------------------------------
    moveis = achar_moveis(pecas, pares)
    rel_equilibrio(rel, pecas, moveis, pedido)

    # fragilidade -----------------------------------------------------------
    rel_fragilidade(rel, pecas, pares, pedido)

    # movimento -------------------------------------------------------------
    rel_movimento(rel, pecas, pares, moveis, pedido)

    # pedido ----------------------------------------------------------------
    det = []
    st = "ok"
    pmin, pmax = pedido.get("pecas_min"), pedido.get("pecas_max")
    if pmin is not None and n < pmin:
        det.append(f"{n} peças, abaixo do mínimo {pmin}")
    if pmax is not None and n > pmax:
        det.append(f"{n} peças, acima do máximo {pmax}")
    todas = np.array([c for p in pecas for c in p["oc"]["celulas"]])
    altura_cm = (todas[:, 2].max() - todas[:, 2].min() + 1) * 0.32
    larg = (todas[:, 0].max() - todas[:, 0].min() + 1) * 0.8
    prof = (todas[:, 1].max() - todas[:, 1].min() + 1) * 0.8
    alvo = pedido.get("altura_cm")
    if alvo:
        if abs(altura_cm - alvo) > max(0.1 * alvo, 1.0):
            det.append(f"altura {altura_cm:.1f} cm, pedido {alvo} cm (tolerância 10%)")
    if det:
        st = "falha"
    rel.add("pedido", st, f"{n} peças; {larg:.1f} x {prof:.1f} cm de base; {altura_cm:.1f} cm de altura "
                         f"(sem contar os pinos do topo)", det)
    extra = {"n_pecas": n, "altura_cm": round(altura_cm, 1), "largura_cm": round(larg, 1),
             "profundidade_cm": round(prof, 1)}
    return rel, extra


def celulas_contexto(mp, nome, M0, T0):
    out = []
    for etapa in mp["contextos"][nome]:
        for it in etapa:
            M = M0 @ it["M"]
            T = M0 @ it["T"] + T0
            if it["tipo"] == "sub":
                out += celulas_contexto(mp, it["nome"], M, T)
            else:
                oc = nucleo.ocupacao(it["id"], M, T)
                out.append({"id": it["id"], "cor": it["cor"], "M": M, "T": T, "oc": oc})
    return out


def rel_montagem(rel, mp, pecas_mundo):
    """Mesa: peças na camada mais baixa do arquivo podem ficar apoiadas na mesa, lado a lado, até a
    camada de cima amarrá-las (como nos manuais oficiais). Qualquer outra peça precisa encaixar no
    que já foi montado. Cada submontagem precisa terminar como um bloco único (ela é levantada)."""
    det = []
    total_etapas = 0
    for nome in mp["ordem"]:
        placed: list[dict] = []
        placed_cel: set = set()
        todas_ctx = []
        for etapa in mp["contextos"][nome]:
            for it in etapa:
                if it["tipo"] == "sub":
                    todas_ctx += celulas_contexto(mp, it["nome"], it["M"], it["T"])
                else:
                    todas_ctx.append({"oc": nucleo.ocupacao(it["id"], it["M"], it["T"])})
        chao = min(c[2] for p in todas_ctx for c in p["oc"]["celulas"])
        for ei, etapa in enumerate(mp["contextos"][nome]):
            total_etapas += 1
            unidades = []
            for it in etapa:
                if it["tipo"] == "sub":
                    ps = celulas_contexto(mp, it["nome"], it["M"], it["T"])
                    unidades.append((f"submontagem {it['nome']}", ps))
                else:
                    oc = nucleo.ocupacao(it["id"], it["M"], it["T"])
                    unidades.append((f"{it['id']}", [{"id": it["id"], "cor": it["cor"], "oc": oc}]))
            pend = list(unidades)
            progresso = True
            while pend and progresso:
                progresso = False
                for u in list(pend):
                    ok, motivo = pode_entrar(u[1], placed, placed_cel, chao)
                    if ok:
                        placed += u[1]
                        for p in u[1]:
                            placed_cel.update(p["oc"]["celulas"])
                        pend.remove(u)
                        progresso = True
            for u in pend:
                ok, motivo = pode_entrar(u[1], placed, placed_cel, chao)
                p0 = u[1][0]
                det.append(f"{nome}, etapa {ei + 1}: {u[0]} {descrever(p0, '')} — {motivo}")
                placed += u[1]
                for p in u[1]:
                    placed_cel.update(p["oc"]["celulas"])
        if nome != mp["principal"] and placed:
            grupos = componentes(len(placed), conexoes(placed).keys())
            if len(grupos) > 1:
                det.append(f"{nome}: a submontagem termina em {len(grupos)} pedaços soltos — "
                           f"ela desmontaria ao ser levantada para encaixar")
    rel.add("montagem", "falha" if det else "ok",
            f"{total_etapas} etapas em {len(mp['ordem'])} arquivo(s); {len(det)} problema(s)", det)


def pode_entrar(novas, placed, placed_cel, chao=None):
    cels = [c for p in novas for c in p["oc"]["celulas"]]
    if any(c in placed_cel for c in cels):
        return False, "ocupa lugar de peça já montada"
    na_mesa = chao is not None and min(c[2] for c in cels) == chao
    if not placed and not na_mesa:
        return False, "primeira peça fora da mesa: ficaria flutuando"
    if placed and not na_mesa:
        pares = conexoes(placed + novas)
        n0 = len(placed)
        if not any((i < n0) != (j < n0) for (i, j) in pares):
            return False, "não encaixa em nada do que já foi montado (ficaria solta)"
    colunas = defaultdict(list)
    for (x, z, L) in cels:
        colunas[(x, z)].append(L)
    oc = defaultdict(list)
    for (x, z, L) in placed_cel:
        oc[(x, z)].append(L)
    cima = all(all(L2 < min(Ls) for L2 in oc.get(k, [])) for k, Ls in colunas.items())
    baixo = all(all(L2 > max(Ls) for L2 in oc.get(k, [])) for k, Ls in colunas.items())
    if not (cima or baixo):
        return False, "sem caminho livre: há peça montada por cima E por baixo (ficaria prensada)"
    return True, ""


def achar_moveis(pecas, pares):
    """Para cada base giratória: conjunto de peças que giram com ela."""
    out = []
    for t, p in enumerate(pecas):
        if p["id"] != "3680c02":
            continue
        cortadas = [(i, j) for (i, j) in pares if not (i == t and pecas[j]["oc"]["camada"] >= p["oc"]["topo"])]
        grupos = componentes(len(pecas), cortadas)
        de_cima = {j for (i, j) in pares if i == t}
        rot = set()
        for g in grupos:
            if set(g) & de_cima and t not in g:
                rot |= set(g)
        trav = any(t in g and set(g) & de_cima for g in grupos)
        out.append({"base": t, "giram": sorted(rot), "travada": trav})
    return out


def apoio(pecas, idx=None):
    from shapely.geometry import box
    from shapely.ops import unary_union
    idx = range(len(pecas)) if idx is None else idx
    Lmin = min(pecas[i]["oc"]["camada"] for i in idx)
    quad = [box(x, z, x + 1, z + 1) for i in idx if pecas[i]["oc"]["camada"] == Lmin
            for (x, z) in pecas[i]["oc"]["planta"]]
    return unary_union(quad).convex_hull


def rel_equilibrio(rel, pecas, moveis, pedido):
    from shapely.geometry import Point
    casco = apoio(pecas)
    minx, minz, maxx, maxz = casco.bounds
    folga_min = max(0.5, 0.15 * min(maxx - minx, maxz - minz))
    det = []
    cenarios = [("posição do arquivo", None)]
    for mv in moveis:
        for ang in (90, 180, 270):
            cenarios.append((f"parte móvel girada {ang} graus", (mv, ang)))
    piores = []
    for nome, cen in cenarios:
        tot, (cx, cz, cy) = centro(pecas, range(len(pecas)))
        if cen:
            mv, ang = cen
            b = pecas[mv["base"]]
            ax = np.mean([a + 0.5 for a, _ in b["oc"]["planta"]])
            az = np.mean([c + 0.5 for _, c in b["oc"]["planta"]])
            mg, (gx, gz, _) = centro(pecas, mv["giram"]) if mv["giram"] else (0, (ax, az, 0))
            th = math.radians(ang)
            rx = ax + (gx - ax) * math.cos(th) - (gz - az) * math.sin(th)
            rz = az + (gx - ax) * math.sin(th) + (gz - az) * math.cos(th)
            cx = (cx * tot - gx * mg + rx * mg) / tot
            cz = (cz * tot - gz * mg + rz * mg) / tot
        pt = Point(cx, cz)
        dentro = casco.contains(pt)
        folga = casco.exterior.distance(pt) if dentro else -casco.exterior.distance(pt)
        piores.append((folga, nome, cx, cz))
        if folga < folga_min:
            det.append(f"{nome}: centro de massa em x={cx:.2f}, z={cz:.2f} pinos, folga {folga:.2f} pino(s) "
                       f"(mínimo {folga_min:.2f})" + ("" if dentro else " — FORA DA BASE, tomba"))
    pior = min(piores)
    tot, (cx, cz, cy) = centro(pecas, range(len(pecas)))
    rel.add("equilibrio", "falha" if det else "ok",
            f"massa estimada {tot:.0f} g; centro de massa a {cy * 0.32:.1f} cm de altura; menor folga até a "
            f"borda da base {pior[0]:.2f} pino(s) ({pior[1]}); mínimo exigido {folga_min:.2f}",
            det)


def rel_fragilidade(rel, pecas, pares, pedido):
    uso = pedido.get("uso", "exibicao")
    lim = LIMITES_CARGA.get(uso, LIMITES_CARGA["exibicao"])
    n = len(pecas)
    Lmin = min(p["oc"]["camada"] for p in pecas)
    chao = {i for i, p in enumerate(pecas) if p["oc"]["camada"] == Lmin}
    falhas, alertas = [], []
    adj = defaultdict(set)
    for (i, j) in pares:
        adj[i].add(j)
        adj[j].add(i)
    for (u, v) in pontes(n, pares.keys()):
        # lado pendurado: o que fica sem o chão quando a ponte é cortada
        resto = [(i, j) for (i, j) in pares if {i, j} != {u, v}]
        grupos = componentes(n, resto)
        gu = next(g for g in grupos if u in g)
        gv = next(g for g in grupos if v in g)
        if chao & set(gu) and chao & set(gv):
            continue
        lado = gv if chao & set(gu) else gu
        cel = pares.get((u, v), []) + pares.get((v, u), [])
        s = len(cel)
        m, (cx, cz, _) = centro(pecas, lado)
        px = np.mean([a + 0.5 for a, _ in cel])
        pz = np.mean([b + 0.5 for _, b in cel])
        d = math.hypot(cx - px, cz - pz)
        carga = m * (1 + d) / s
        txt = (f"ligação {descrever(pecas[u], u)} — {descrever(pecas[v], v)}: {s} pino(s) seguram "
               f"{len(lado)} peça(s) ({m:.1f} g) com braço de {d:.1f} pino(s): carga {carga:.1f} por pino")
        if carga > lim["falha"]:
            falhas.append(txt)
        elif carga > lim["alerta"] or (s == 1 and m > 1.0):
            alertas.append(txt)
    # torres de 1x1 sem amarração
    for i, p in enumerate(pecas):
        if len(p["oc"]["planta"]) == 1:
            acima = [j for j in adj[i] if pecas[j]["oc"]["camada"] > p["oc"]["camada"]]
            abaixo = [j for j in adj[i] if pecas[j]["oc"]["camada"] < p["oc"]["camada"]]
            if acima and abaixo and all(len(pecas[j]["oc"]["planta"]) == 1 for j in acima + abaixo):
                if p["oc"]["topo"] - p["oc"]["camada"] >= 3:
                    alertas.append(f"{descrever(p, i)} é parte de uma torre de peças 1x1 sem amarração lateral")
    st = "falha" if falhas else ("alerta" if alertas else "ok")
    rel.add("fragilidade", st,
            f"uso '{uso}': {len(falhas)} ponto(s) acima do limite, {len(alertas)} ponto(s) de atenção "
            f"(estimativa; limites em referencias/verificacoes.md)", falhas + alertas)


def rel_movimento(rel, pecas, pares, moveis, pedido):
    pede = pedido.get("partes_moveis", "nenhuma")
    if not moveis:
        if pede and pede != "nenhuma":
            rel.add("movimento", "falha", f"pedido pede partes móveis ('{pede}') e o modelo não tem base giratória")
        else:
            rel.add("movimento", "ok", "sem partes móveis (como pedido)")
        return
    det = []
    for mv in moveis:
        b = pecas[mv["base"]]
        if mv["travada"] or not mv["giram"]:
            det.append(f"base giratória {descrever(b, mv['base'])}: a parte de cima também está presa a "
                       f"outra peça — não gira")
            continue
        ax = np.mean([a + 0.5 for a, _ in b["oc"]["planta"]])
        az = np.mean([c + 0.5 for _, c in b["oc"]["planta"]])
        gira = set(mv["giram"])
        raio = defaultdict(float)
        for i in gira:
            for (x, z, L) in pecas[i]["oc"]["celulas"]:
                for (cx, cz) in ((x, z), (x + 1, z), (x, z + 1), (x + 1, z + 1)):
                    raio[L] = max(raio[L], math.hypot(cx - ax, cz - az))
        for i, p in enumerate(pecas):
            if i in gira or i == mv["base"]:
                continue
            for (x, z, L) in p["oc"]["celulas"]:
                if L in raio:
                    dx = max(x - ax, 0, ax - (x + 1))
                    dz = max(z - az, 0, az - (z + 1))
                    if math.hypot(dx, dz) < raio[L] - 1e-6:
                        det.append(f"ao girar, a parte móvel bate em {descrever(p, i)} (camada {L})")
                        break
    rel.add("movimento", "falha" if det else "ok",
            f"{len(moveis)} base(s) giratória(s); giro de 360 graus conferido por varredura circular", det)


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    rel, extra = verificar(args[0])
    marca = {"ok": "OK    ", "alerta": "ALERTA", "falha": "FALHA "}
    for it in rel.itens:
        print(f"[{marca[it['status']]}] {it['verificacao']:<12} {it['resumo']}")
        for d in it["detalhes"][:25]:
            print(f"           - {d}")
        if len(it["detalhes"]) > 25:
            print(f"           ... e mais {len(it['detalhes']) - 25}")
    saida = {"arquivo": str(args[0]), "aprovado": not rel.falhou, "verificacoes": rel.itens, **extra}
    if "--json" in args:
        Path(args[args.index("--json") + 1]).write_text(json.dumps(saida, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    print("RESULTADO:", "APROVADO" if not rel.falhou else "REPROVADO")
    sys.exit(1 if rel.falhou else 0)


if __name__ == "__main__":
    main()
