"""Exemplo completo: farol listrado de 22 cm com lanterna que gira (197 peças, APROVADO).

Copie para a pasta do projeto como construir.py e troque SKILL pela pasta da skill.
Rodar: python construir.py   (depois verificar.py, visualizar.py, entregar.py)
"""
import sys
from pathlib import Path
SKILL = Path.home() / ".claude/skills/lego-de-qualquer-coisa"   # no Codex: ~/.codex/skills/...
sys.path.insert(0, str(SKILL / "scripts"))
from modelo import Modelo, Voxels, cm_para_placas  # noqa: E402

PASTA = Path(__file__).parent
C = 8  # centro do farol entre pinos (x=8, z=8)

m = Modelo("Farol listrado")

# rochas da base: 1 placa + 1 tijolo
v = Voxels()
v.cilindro(C, C, 6.6, 0, 4, "Dark Bluish Gray")
v.cilindro(C, C, 5.2, 4, 7, "Light Bluish Gray")
# torre com listras de 2 tijolos, afinando
L = 7
raios = [4.6, 4.6, 4.3, 4.3, 4.0, 4.0, 3.7, 3.7]
cores = ["White", "Red"]
for k, r in enumerate(raios):
    v.cilindro(C, C, r, L, L + 6, cores[k % 2])
    L += 6
topo_torre = L                              # 55
v.oco(espessura=1, manter_camadas_de_baixo=7, manter_camadas_de_cima=3)
# galeria (piso preto mais largo) e mureta
v.cilindro(C, C, 4.7, topo_torre, topo_torre + 1, "Black")
v.cilindro(C, C, 4.7, topo_torre + 1, topo_torre + 4, "Black", raio_interno=3.6)
m.legolizar(v, tentativas=60)

# base giratória no centro do piso da galeria
m.peca("3680c02", "Black", x=C - 1, z=C - 1, camada=topo_torre + 1)

# lanterna que gira: submontagem
m.submontagem("lanterna", "Lanterna")
v2 = Voxels()
b = topo_torre + 2
v2.cilindro(C, C, 2.3, b, b + 1, "Black")
v2.cilindro(C, C, 2.3, b + 1, b + 7, "Yellow")
v2.cilindro(C, C, 2.3, b + 7, b + 8, "Black")
v2.cilindro(C, C, 1.5, b + 8, b + 11, "Red")
m.legolizar(v2, sub="lanterna", tentativas=60)
# telhado: rampas 45 graus nos quatro lados + telha no topo
m.peca("3039", "Red", x=C - 1, z=C - 1, camada=b + 11)

m.planejar_etapas(max_por_etapa=6)
print(m.resumo())
m.salvar(PASTA, pedido={
    "nome": "Farol listrado",
    "objeto": "farol de praia listrado (descrição)",
    "altura_cm": 22,
    "pecas_min": 150, "pecas_max": 450,
    "partes_moveis": "lanterna gira",
    "uso": "exibicao",
    "estilo": "intermediário",
    "detalhes_obrigatorios": ["listras vermelhas e brancas", "galeria preta no alto", "lanterna amarela"],
})
