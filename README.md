# LEGO-Code

Skill para o **Claude Code** e o **Codex** que transforma qualquer objeto num modelo LEGO montável com
peças reais: uma foto, uma descrição ou só o nome. Ela entrega:

- `modelo_3d.html`: visualização 3D interativa, abre no navegador. Dá para girar o modelo, ver etapa por
  etapa e girar a parte móvel.
- `manual.pdf`: manual de montagem em português no estilo LEGO.
- `pecas.csv`: lista de peças com códigos e cores do BrickLink.
- `wanted_list_bricklink.xml`: lista para importar no BrickLink.
- `modelo.mpd`: arquivo LDraw que abre no BrickLink Studio, LeoCAD e LDView.
- `relatorio.md`: resultado de cada verificação e o que **não** pôde ser verificado.

![Prévia do farol de exemplo](exemplos/farol/previa.png)

## Por que dá para confiar no resultado

O modelo é construído numa grade de pinos e placas. Depois, um verificador independente lê o arquivo entregue
e confere, por código:
- se cada peça e cor existem de verdade e foram produzidas juntas
- se não há colisão
- se cada peça encaixa por pino e o modelo forma um único bloco
- se a ordem do manual é possível de montar
- se o modelo fica em pé, se tem pontos frágeis e se a parte que gira gira livre

O próprio verificador é testado com 13 modelos com erros plantados antes de cada entrega. Os detalhes estão em
[`referencias/verificacoes.md`](referencias/verificacoes.md).

O que a skill **não** garante, e diz isso no relatório:
- preço e estoque (o BrickLink não permite consulta automática e a skill não faz login)
- força real do encaixe
- tom exato das cores

## Instalação

```bash
# Claude Code
git clone https://github.com/MacrosSilva/LEGO-Code ~/.claude/skills/lego-de-qualquer-coisa
# Codex
git clone https://github.com/MacrosSilva/LEGO-Code ~/.codex/skills/lego-de-qualquer-coisa

pip install numpy shapely pillow pymupdf playwright
python -m playwright install chromium
python ~/.claude/skills/lego-de-qualquer-coisa/scripts/preparar.py   # baixa ~600 MB de dados, uma vez
```

Depois é só pedir: *"faz um LEGO de um farol de 20 cm, com a lanterna girando"*. A skill pergunta o que falta,
mostra a prévia e só gera o manual e as listas depois do seu OK.

## Exemplo

[`exemplos/farol`](exemplos/farol) é um farol listrado de 22,7 cm com 197 peças, 57 etapas e lanterna
giratória. A pasta tem:
- `construir.py`, o script que gera o modelo
- o manual em PDF
- a visualização 3D
- a lista de peças
- o relatório

## Limites atuais

- **Partes móveis:** só giro em eixo vertical, com a base giratória 3680c02. Dobradiças e articulações
  ainda não são suportadas.
- **Catálogo:** 62 peças (tijolos, placas, telhas, rampas) em 44 cores.

## Créditos e avisos

- **Geometria das peças:** [LDraw Parts Library](https://library.ldraw.org), licença CC BY 2.0. É baixada pelo
  `preparar.py`, não vem no repositório. O `catalogo/` tem medidas tiradas dela.
- **Peças, cores e elementos produzidos:** [Rebrickable](https://rebrickable.com/downloads/).
- **Códigos de cor do BrickLink:** página pública do catálogo de cores.
- **Visualização 3D:** [three.js](https://threejs.org), licença MIT (`visor/THREE-LICENSE.txt`).
- LEGO® é marca registrada do Grupo LEGO, que não patrocina, autoriza nem endossa este projeto.

Licença do código: MIT (ver `LICENSE`).
