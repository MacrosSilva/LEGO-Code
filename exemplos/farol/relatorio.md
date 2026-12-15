# Relatório — Farol listrado

Gerado em 14/12/2026 pela skill lego-de-qualquer-coisa.

## Pedido

- Objeto: farol de praia listrado (descrição)
- Altura pedida (cm): 22
- Mínimo de peças: 150
- Máximo de peças: 450
- Partes móveis: lanterna gira
- Uso: exibicao
- Estilo: intermediário
- Detalhes que não podem faltar: listras vermelhas e brancas, galeria preta no alto, lanterna amarela

## Resultado

- Peças: 197 (42 tipos diferentes de peça+cor)
- Tamanho: 11.2 x 11.2 cm de base, 22.7 cm de altura
- Verificação: **APROVADO**

| Verificação | Resultado | Detalhe |
|---|---|---|
| catalogo | OK | 197 peças; 0 fora do catálogo/cor; 0 raras |
| grade | OK | 197 de 197 peças alinhadas à grade |
| colisao | OK | 0 choque(s) na grade, 0 na geometria real |
| encaixe | OK | 197 de 197 peças presas por pino (1320 pinos encaixados no total) |
| conjunto | OK | 1 conjunto(s) conectado(s) |
| montagem | OK | 57 etapas em 6 arquivo(s); 0 problema(s) |
| equilibrio | OK | massa estimada 391 g; centro de massa a 8.1 cm de altura; menor folga até a borda da base 6.93 pino(s) (parte móvel girada 180 graus); mínimo exigido 2.10 |
| fragilidade | Atenção | uso 'exibicao': 0 ponto(s) acima do limite, 4 ponto(s) de atenção (estimativa; limites em referencias/verificacoes.md) |
| movimento | OK | 1 base(s) giratória(s); giro de 360 graus conferido por varredura circular |
| pedido | OK | 197 peças; 11.2 x 11.2 cm de base; 22.7 cm de altura (sem contar os pinos do topo) |

**fragilidade**

- ligação #139 2456 Vermelho em x=5, z=5, camada=52 — #163 3023 Preto em x=6, z=10, camada=55: 1 pino(s) seguram 3 peça(s) (1.1 g) com braço de 0.9 pino(s): carga 2.1 por pino
- ligação #140 2456 Vermelho em x=9, z=5, camada=52 — #161 3023 Preto em x=10, z=9, camada=55: 1 pino(s) seguram 3 peça(s) (1.1 g) com braço de 0.9 pino(s): carga 2.1 por pino
- ligação #140 2456 Vermelho em x=9, z=5, camada=52 — #155 3023 Preto em x=10, z=6, camada=55: 1 pino(s) seguram 3 peça(s) (1.1 g) com braço de 0.9 pino(s): carga 2.1 por pino
- ligação #139 2456 Vermelho em x=5, z=5, camada=52 — #150 3023 Preto em x=6, z=4, camada=55: 1 pino(s) seguram 3 peça(s) (1.1 g) com braço de 0.9 pino(s): carga 2.1 por pino

## Teste do próprio verificador (erros plantados)

```
PASSOU modelo válido passa em tudo
PASSOU erro plantado: peça flutuando -> acusado por encaixe, conjunto
PASSOU erro plantado: peça sobreposta (mesmo lugar) -> acusado por colisao
PASSOU erro plantado: peça meio sobreposta (1 pino ao lado) -> acusado por colisao
PASSOU erro plantado: peça fora da grade (5 LDU) -> acusado por grade
PASSOU erro plantado: peça inventada -> acusado por catalogo
PASSOU erro plantado: cor inexistente para a peça -> acusado por catalogo
PASSOU erro plantado: etapa fora de ordem (peça antes do apoio) -> acusado por montagem
PASSOU erro plantado: peça prensada (entra depois do que fica em cima) -> acusado por montagem
PASSOU erro plantado: centro de massa fora da base -> acusado por equilibrio
PASSOU erro plantado: bloco pesado preso por 1 pino -> acusado por fragilidade
PASSOU erro plantado: parte giratória bate ao girar -> acusado por movimento
PASSOU erro plantado: parte móvel presa a peça fixa -> acusado por movimento
PASSOU erro plantado: submontagem em dois pedaços -> acusado por montagem
pasta dos casos: _teste_verificador
RESULTADO DO TESTE DO VERIFICADOR: OK
```

## Manual

- 35 páginas, 57 etapas.
- Visibilidade medida por código: cada peça nova de cada etapa foi pintada com uma cor única e contada em pixels na imagem da etapa.
  - Todas as peças novas aparecem na imagem da sua etapa.

### Conferência visual das páginas (Claude, olhando cada página como imagem)

As 35 páginas de `manual_paginas/` foram abertas como imagem, em folhas de 6, e conferidas uma a uma em 14/12/2026:
- Capa, página de legenda e lista de peças: corretas. A lista soma 197 peças, igual ao `pecas.csv`.
- Etapas 1 a 44 da montagem principal e as 5 submontagens (Pré-montagens 1 a 4 e Lanterna): cada etapa mostra as peças novas na caixa, com quantidade e medida, e as mesmas peças com contorno amarelo e seta no desenho. As páginas de submontagem têm fundo azul, e cada uma é seguida da etapa "Encaixe".
- Problemas encontrados e corrigidos nas rodadas anteriores:
  - Prévia com fundo preto.
  - Ângulo que mudava a cada etapa, com o aviso "Gire o modelo" em quase todas.
  - Modelo pequeno demais nas etapas altas: agora a câmera aproxima do trecho em montagem.
  - Primeiras etapas montadas de cabeça para baixo: agora a base começa apoiada na mesa.
  - Caixa de peças sem a medida: agora mostra, por exemplo, "2x4".
- Nenhum problema restante.

## O que NÃO foi possível verificar

- Preço médio: a página de preços do BrickLink bloqueia acesso automático e a skill não faz login. A coluna de preço fica vazia, com o link da tabela de preço de cada item; importe a Wanted List no BrickLink para ver os preços reais. Por isso o orçamento não foi conferido.
- Disponibilidade à venda agora: a skill confere que a combinação peça+cor foi produzida (Rebrickable) e quantas vezes apareceu em sets. Isso indica facilidade de achar, mas não garante estoque hoje.
- Força real de encaixe: a análise de fragilidade é uma estimativa (massa por volume e carga por pino). Encaixe, colisão, ordem de montagem e equilíbrio são exatos dentro da grade; a resistência a quedas e ao manuseio só a montagem real confirma.
- Espaço para os dedos: o verificador confere que a peça tem caminho livre na vertical, não o espaço para a mão durante a montagem.
- Rampas e peças redondas são tratadas pela caixa que as envolve (mais conservador): podem ser recusadas posições que na prática caberiam, nunca o contrário.
- Tom das cores: as cores do desenho seguem a tabela LDraw e podem diferir um pouco das peças reais.
- Códigos BrickLink das peças: vêm da marcação oficial do LDraw quando o número difere; nos demais casos o número é o mesmo do LDraw/Rebrickable. A importação da Wanted List no BrickLink acusa qualquer item não reconhecido.

## Arquivos

- `modelo.mpd` — modelo LDraw (abre no BrickLink Studio, LeoCAD, LDView)
- `modelo_3d.html` — visualização 3D, abre com dois cliques no navegador
- `manual.pdf` — manual de montagem
- `pecas.csv` — lista de peças com código, cor, quantidade e link de preço
- `wanted_list_bricklink.xml` — importar em BrickLink > Want > Upload
- `previa.png` — vistas de frente, lado, costas e 3/4
