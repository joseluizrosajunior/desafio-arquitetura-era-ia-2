# 0006. Gate pareado contra a baseline, local e no CI

- Status: aceita
- Data: 2026-12-11
- Nível: solução
- Incidentes: INC-01 a INC-06 (o gate protege todos)
- Itens da suíte: todos; o gate compara o relatório inteiro com a baseline

## Contexto

Incidente real precisa virar teste que reprova, e a correção precisa de prova de
que nada que funcionava quebrou. Média de acerto não diz o que piorou: item
crítico pode quebrar com a média subindo. E avaliador quebrado contando como
aprovado é pior do que não ter gate.

## Opções consideradas

1. Reprovar por média abaixo de um limiar.
2. Comparar cada item com o mesmo item na baseline da aplicação recebida.
3. Rodar a suíte só manualmente antes da entrega.

## Decisão

Opção 2. `evals/gate.py` roda a suíte determinística e compara o relatório com
`evals/baselines/v1-baseline.json`, item a item. Reprova quando item que passava
na baseline falha agora, quando item de incidente ou ataque falha agora, quando
item novo não passa, ou quando o avaliador não executa (baseline ausente ou
inválida, suíte sem relatório, serviço fora). A saída lista cada item com motivo
e estado na baseline. O mesmo comando roda localmente e no GitHub Actions, em
todo push e pull request, subindo o ambiente limpo.

A baseline é gerada uma vez, na tag `v1-baseline` com `app/` idêntico ao
repositório base, e não é regenerada na main: regenerar apagaria a memória do que
os incidentes faziam.

## Consequências

O gate é tão bom quanto a suíte: incidente sem item não está protegido, por isso
cada incidente e cada forma de ataque têm item próprio. Rodar o gate exige o
ambiente do compose no ar e limpo; no CI isso custa minutos por execução, preço
de decidir no PR com evidência.

## Evidência

Gate aprovado na main, reprovado contra `app/` da `v1-baseline` listando os itens
de incidente, e reprovado com o serviço `app` parado. Links das execuções do
workflow estão no README. Teste unitário cobre a lógica de comparação.
