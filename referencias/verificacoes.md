# O que o verificador confere

`scripts/verificar.py <pasta|arquivo.mpd> [--json saida.json]` lê o `.mpd` entregue de forma independente
(não importa nada do `construir.py`). Termina com código 1 se alguma verificação falhar. "Atenção" não reprova,
mas vai para o relatório e para a resposta ao usuário.

| Verificação | Regra | Tipo |
|---|---|---|
| catalogo | toda peça está em `catalogo/pecas.json`; a cor está em `catalogo/cores.json` e a combinação peça+cor foi produzida (Rebrickable `elements`). Combinação que apareceu em menos de 3 sets vira "rara" (atenção) | exato |
| grade | rotação múltipla de 90° no eixo vertical; posição alinhada a 1 pino (20 LDU) e 1 placa (8 LDU), com tolerância de 0,6 LDU | exato |
| colisao | nenhuma célula ocupada por duas peças; e a caixa real de cada peça (geometria LDraw, sem os pinos) não invade a de outra | exato |
| encaixe | toda peça fora da mesa tem pelo menos 1 pino encaixado (pino de cima de uma = base de outra, na mesma célula) | exato |
| conjunto | o modelo inteiro é um único bloco conectado por pinos (a mesa não conta como ligação) | exato |
| montagem | em cada etapa, cada peça nova (1) encaixa no que já está montado, ou fica na camada mais baixa do seu arquivo (apoiada na mesa); (2) tem caminho livre na vertical (de cima ou de baixo) até o lugar; (3) não fica prensada. Toda submontagem precisa terminar como um bloco único, porque ela é levantada para encaixar | exato |
| equilibrio | centro de massa (massa por volume) dentro do contorno da base com folga de `max(0,5 pino; 15% da menor largura da base)`. Com parte giratória, testa também girada 90°, 180° e 270° | estimado |
| fragilidade | ver abaixo | estimado |
| movimento | cada base giratória 3680c02: a parte de cima não tem ligação com peça fixa (senão está travada) e o círculo varrido no giro não bate em nada | exato |
| pedido | peças entre o mínimo e o máximo; altura (sem os pinos do topo) dentro de ±10% do pedido (no mínimo ±1 cm); partes móveis presentes se pedidas | exato |

## Fragilidade (estimativa)

Para cada **ligação única** (ponte: se ela soltar, um pedaço do modelo se separa do chão):

```
carga por pino = massa do lado pendurado (g) × (1 + braço em pinos) / pinos da ligação
```
O braço é a distância horizontal entre o centro de massa do lado pendurado e o centro dos pinos da ligação.

| uso | atenção acima de | falha acima de |
|---|---|---|
| exibicao | 15 | 40 |
| manuseio | 6 | 15 |

Também vira atenção:
- ligação de 1 pino que segura mais de 1 g
- peça 1×1 no meio de uma torre de peças 1×1, sem nada largo dos lados, quando a torre passa de 3 placas

Os números são conservadores e foram calibrados a olho, não em laboratório. Eles servem para apontar onde
reforçar, não para prometer resistência.

Para reforçar:
- troque a peça da ligação por uma mais comprida que atravesse a junta
- ponha uma placa por cima amarrando os dois lados
- diminua o peso pendurado

## Teste do próprio verificador

`scripts/testar_verificador.py` monta 1 modelo válido e 13 com erro plantado. Cada erro precisa ser acusado pela
verificação certa, e o válido precisa passar em tudo:
1. peça flutuando
2. peça sobreposta
3. peça meio sobreposta
4. peça fora da grade
5. peça inventada
6. cor inexistente para a peça
7. etapa fora de ordem
8. peça prensada
9. centro de massa fora da base
10. bloco pesado preso por 1 pino
11. parte giratória que bate ao girar
12. parte móvel presa a peça fixa
13. submontagem em dois pedaços

O `entregar.py` roda esse teste antes de tudo e para se ele falhar. Ao mudar qualquer regra, acrescente um erro
plantado novo para ela.
