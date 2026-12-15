---
name: lego-de-qualquer-coisa
description: Transforma qualquer objeto (foto, ilustração descrita ou só o nome) num modelo LEGO montável com peças reais, verificado por código, com visualização 3D, manual em PDF no estilo LEGO, lista de peças em CSV e Wanted List do BrickLink. Use quando o usuário pedir "LEGO de ...", "transformar X em LEGO", "MOC", "modelo em peças LEGO", "manual de montagem LEGO" ou lista de peças para comprar no BrickLink.
---

# LEGO de qualquer coisa

O resultado tem que ser **montável com peças reais**: nada de "parece certo". A base é fixa: catálogo medido da
geometria oficial do LDraw, construção em grade, verificador independente e pipeline de entrega. Só o pedido muda.
O que a skill não consegue provar, ela diz no relatório.

Regras que nunca mudam:
- **Não compre nada e não faça login em site nenhum.** Não contorne bloqueio de site (o BrickLink bloqueia a tabela
  de preço para robôs: o preço fica "não verificado", com o link de cada item).
- **Não invente peça nem cor.** Use só `nucleo.catalogo()` e `nucleo.cores()`. A biblioteca já recusa o resto.
- Fale com o usuário em português, em linguagem simples.
- Diga com clareza o que não foi verificado (lista pronta em `relatorio.md`).

`SKILL` abaixo é a pasta deste arquivo (no Claude Code, `~/.claude/skills/lego-de-qualquer-coisa`; no Codex,
`~/.codex/skills/lego-de-qualquer-coisa`, que aponta para a mesma pasta).

## 0. Preparar (uma vez por máquina)

```
python SKILL/scripts/preparar.py
```
Baixa a biblioteca LDraw (~600 MB em `dados/`) e as tabelas públicas do Rebrickable, depois mede cada peça
candidata e grava `catalogo/pecas.json` e `catalogo/cores.json`. Se o `catalogo/` já existir, pule.
Também precisa de: Python 3.11+, `numpy shapely pillow pymupdf playwright` e `python -m playwright install chromium`.

## 1. Perguntas do pedido

Pergunte numa única mensagem só o que faltar. Se o usuário não souber, use o padrão e avise que usou.

| Pergunta | Respostas | Padrão |
|---|---|---|
| **Objeto** | imagem, ilustração descrita ou só o nome | (obrigatório) |
| **Altura** | em cm, em metros ou "tamanho real" | 20 cm |
| **Peças** | mínimo e máximo | 100 a 500 |
| **Partes móveis** | nenhuma, ou qual | nenhuma |
| **Uso** | exibição (estante) ou manuseio (brincar) | exibição |
| **Estilo** | simples (blocado), intermediário, detalhado | intermediário |
| **Detalhes que não podem faltar** | lista curta | os 2–3 traços que fazem o objeto ser reconhecido; confirme com o usuário |

Opcionais, só se o usuário tocar no assunto: cores preferidas ou proibidas; peças que ele já tem.

Limites da versão atual (avise logo, antes de prometer):
- **Partes móveis**: só giro em eixo vertical, com a base giratória 3680c02 (lanterna, torre, cabeça que gira).
  Dobradiça, braço articulado, roda e porta que abre ainda **não** são verificáveis. Ofereça fazer essa parte
  fixa ou girando no eixo vertical.
- **Tamanho real ou grande demais**: 1 pino = 0,8 cm e 1 placa = 0,32 cm. Calcule a contagem de peças antes.
  Se não couber no máximo pedido, proponha uma escala e espere o usuário escolher.
- O catálogo tem 62 peças (tijolos, placas, telhas lisas, rampas, base giratória) em 44 cores
  (ver `catalogo/`). Curvas viram degraus de peça. Diga isso no estilo "detalhado".

## 2. Construir

Crie uma pasta de projeto (por exemplo `~/lego/<nome>`) e um `construir.py` nela. Modelo completo comentado:
`referencias/exemplo_farol.py`. A API está em `scripts/modelo.py` (`Voxels`, `Modelo`) e as convenções em
`referencias/tecnicas.md`. Leia os dois antes do primeiro modelo.

Resumo das convenções: `x` para a direita e `z` para trás, em **pinos**; a **frente é z pequeno** (vista de −z);
`camada` em **placas** (tijolo = 3 placas), 0 = mesa. Cores pelo nome do catálogo, em inglês ou em português.

Caminho normal:
1. Descreva a forma em voxels (`Voxels`: `caixa`, `cilindro`, `camada_ascii`, `de_silhuetas` a partir de frente
   e lado). Use `oco()` em volumes grandes para economizar peças; ele mantém as colunas de apoio.
2. `m.legolizar(vox)` escolhe as peças, amarra as camadas e repara grupos soltos.
3. Coloque à mão os detalhes (`m.peca(...)`) e a base giratória, com a parte que gira numa `submontagem`.
4. `m.planejar_etapas()` cria as etapas. Quando uma peça ficaria presa por baixo, o planejador cria
   sozinho uma "Pré-montagem".
5. `m.salvar(pasta, pedido={...})` grava `modelo.mpd` e `pedido.json`. As chaves do pedido são `nome`, `objeto`,
   `altura_cm`, `pecas_min`, `pecas_max`, `partes_moveis`, `uso` (`exibicao`/`manuseio`), `estilo`
   e `detalhes_obrigatorios`.

Depois de cada construção, rode `python SKILL/scripts/verificar.py <pasta>` e corrija até dar **APROVADO**.
Corrija mexendo no `construir.py`; nunca edite o `.mpd` à mão.

## 3. Prévia: parada obrigatória

```
python SKILL/scripts/visualizar.py <pasta>
```
Gera `modelo_3d.html` (abre com dois cliques e permite girar, ver etapa por etapa e girar a parte móvel) e
`previa.png` (frente, lado direito, costas e 3/4; com parte móvel também `previa_girada_*.png`).

Abra `previa.png` você mesmo, confira se o objeto é reconhecível e se os detalhes obrigatórios aparecem.
Depois mostre ao usuário: a prévia, o arquivo 3D, peças, tamanho em cm e o resultado do verificador.
**Pare e espere o OK.** Ajustes pedidos voltam ao passo 2.

## 4. Entregar (só depois do OK)

```
python SKILL/scripts/entregar.py <pasta>
```
O script roda nesta ordem e para no primeiro erro:
1. Teste do verificador com 13 erros plantados; precisa dar OK.
2. Verificação do modelo; precisa dar APROVADO.
3. Visualização 3D.
4. `manual.pdf` mais `manual_paginas/pagina_NN.png`.
5. `pecas.csv`, `wanted_list_bricklink.xml` e `relatorio.md`.

Depois, obrigatório:
1. **Abra cada página do manual como imagem.** Junte as páginas em folhas de 6 (3×2) para ler mais rápido.
   Confira em cada uma:
   - número da etapa
   - peças novas na caixa
   - contorno amarelo e seta na peça certa
   - nada cortado
   - pré-montagem com fundo azul e "Encaixe: …" depois dela
   - lista de peças no fim

   O que estiver errado: corrija o gerador ou o modelo e rode de novo.
2. No `relatorio.md`, troque o texto "PENDENTE" da seção **Conferência visual** pelo que foi conferido e
   corrigido.
3. Responda ao usuário com:
   - os caminhos dos arquivos
   - peças, tamanho e etapas
   - a tabela de verificação
   - os pontos de atenção de fragilidade
   - a lista "O que NÃO foi possível verificar" do relatório

   Abra o `modelo_3d.html` e o `manual.pdf` para ele.

## O que o verificador garante (e o que não)

Ele lê o `modelo.mpd` entregue, sem usar o que a construção "acha". As regras ficam em
`referencias/verificacoes.md`.
- **Exato** dentro da grade:
  - peça e cor existentes, e já produzidas juntas
  - posição na grade
  - colisão (também pela geometria real)
  - encaixe por pino
  - um único conjunto
  - ordem de montagem possível (caminho livre na vertical; submontagem inteira antes de ser levantada)
  - giro livre da parte móvel
  - tamanho e número de peças do pedido
- **Estimado:**
  - equilíbrio (massa por volume; folga até a borda da base, também com a parte móvel girada)
  - fragilidade (carga por pino nas ligações únicas; torres de 1×1)
- **Não verificado:**
  - preço e estoque de hoje
  - força real do encaixe
  - espaço para os dedos
  - tom exato das cores

  Isso está escrito no relatório. Nunca diga "garantido" sobre esses pontos.

Se mexer nos scripts, rode `python SKILL/scripts/testar_verificador.py`. Todos os erros plantados precisam
continuar sendo acusados.
