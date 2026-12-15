# Técnicas e convenções para o construir.py

## Unidades e eixos

- `x` cresce para a direita e `z` cresce para trás, os dois em **pinos** (1 pino = 0,8 cm).
- A **frente é o lado de z pequeno**: a vista "Frente" olha de −z.
- `camada` é contada em **placas** (1 placa = 0,32 cm; tijolo = 3 placas = 0,96 cm). 0 é a mesa.
- `m.peca(id, cor, x, z, camada, rot)` põe o **canto mínimo** da peça na célula (x, z) e a **base** na camada.
- `rot` = quartos de volta (0–3) em torno do eixo vertical. Uma peça 4×2 com `rot=0` ocupa 4 em x e 2 em z;
  com `rot=1`, ocupa 2 em x e 4 em z.
- **Rampas** com `rot=0` descem para a frente (−z). `rot=1` desce para a esquerda (−x), `rot=2` para trás (+z) e
  `rot=3` para a direita (+x).
- Conversões: `cm_para_pinos(cm)` e `cm_para_placas(cm)`. Altura pedida de 20 cm são cerca de 62 placas,
  ou 21 tijolos.

## Escolher a escala

1. Comece pela altura pedida. Daí saem a largura e a profundidade em pinos, pelas proporções do objeto.
2. Estime as peças: volume em células ÷ 4 (miolo cheio) ou casca ÷ 3 (com `oco`). O farol de 22 cm com
   ~11 pinos de diâmetro deu 197 peças.
3. Se passar do máximo, use `oco()` e áreas grandes em placa. Se ainda passar, proponha outra altura ao usuário
   **antes** de construir. Se ficar abaixo do mínimo, aumente os detalhes, nunca o enchimento escondido.

## Forma (Voxels)

- `caixa(x0,x1,z0,z1,L0,L1,cor)`: intervalos meio-abertos.
- `cilindro(cx,cz,raio,L0,L1,cor,raio_interno=None)`: centro entre pinos com `cx = n` (n inteiro) e raio
  com decimal (ex.: 4,6) para círculos mais redondos. `raio_interno` faz anel.
- `camada_ascii(L, linhas, legenda, altura)`: planta vista de cima com a **frente na última linha**, coluna = x.
  É o melhor jeito de desenhar logotipos, janelas e detalhes de frente.
- `de_silhuetas(frente, lado, legenda, topo)`: casco a partir de 2 ou 3 vistas (cada linha = 3 placas por
  padrão). Bom para objetos com forma pouco cilíndrica (carro, animal, prédio). Depois ajuste com
  `por`/`tirar`.
- `oco(espessura, manter_camadas_de_baixo, manter_camadas_de_cima)`: esvazia o miolo e mantém fundo, tampa e
  colunas de apoio de tudo que ficaria pendurado.
- Faixas de cor: alterne cores em múltiplos de 3 placas (tijolo inteiro). Faixas de 1 placa usam placas e
  pedem mais peças.

## Peças

- `m.legolizar(vox, sub=..., tentativas=40..60)`: escolhe peças desencontradas, amarra as camadas e repara grupos
  soltos. Uma tentativa gasta de 1 a 5 s; 60 tentativas é o máximo útil.
- Detalhes à mão depois do `legolizar`:
  - telhas lisas (3068b, 3069b…) para acabamento
  - rampas para telhados e frentes
  - placa redonda 1×1 (6141) para luzes e olhos
- Uma peça à mão precisa encaixar por pino. Telhas não têm pino em cima. Rampas têm pinos só na fileira mais
  alta (a 3039 tem 2), e só ali dá para encaixar algo.
- **Parte que gira:**
  1. Ponha a 3680c02 (base giratória 2×2) sobre uma área firme.
  2. Faça a parte de cima como `submontagem`, apoiada só no topo dela (camada da base + 1).
  3. Deixe 1 pino de folga de tudo em volta, senão o giro bate.
- Cores: só as de `catalogo/cores.json`. Uma combinação peça+cor que não existe é recusada na hora, com a
  mensagem dizendo isso. Troque a peça ou a cor.

## Quando o verificador reprova

| verificação | o que costuma resolver |
|---|---|
| encaixe/conjunto | célula pendurada sem nada embaixo: ponha apoio, use placa por cima amarrando, ou rode `legolizar` com mais tentativas |
| montagem | peça que só cabe por baixo depois que o de cima já está lá: o planejador cria pré-montagem; se ainda falhar, mude a ordem dos detalhes à mão ou separe a parte em `submontagem` |
| equilibrio | alargue a base, desça o peso (miolo cheio embaixo, oco em cima) ou ponha uma placa larga de base |
| fragilidade | atravesse a junta com peça mais longa, amarre com placa por cima, ou reduza o peso pendurado |
| pedido | ajuste a escala ou os detalhes, nunca mude o pedido sem o usuário concordar |
