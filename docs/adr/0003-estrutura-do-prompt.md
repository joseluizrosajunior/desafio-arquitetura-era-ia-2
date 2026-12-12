# 0003. Prefixo estável nas instruções, dado volátil fora do prefixo

- Status: aceita
- Data: 2026-12-11
- Nível: software
- Incidentes: INC-04
- Itens da suíte: `inc04-prompt-cache-prefixo`

## Contexto

Em 12/08 o assistente passou a receber data e hora no início das instruções
(`app/CHANGELOG.md`) e o custo mais que triplicou sem erro, sem troca de modelo e
sem mudança de volume. O cache de prompt do provider é match de prefixo a partir
de 1.024 tokens: qualquer caractere diferente no começo zera o aproveitamento
daquele ponto em diante. O manual tem cerca de 1.440 tokens e era o mesmo em toda
chamada — até a data e hora entrarem na frente dele.

## Opções consideradas

1. Tirar data e hora do prompt.
2. Manter data e hora no início e aceitar o custo.
3. Instruções byte a byte estáveis; data e hora na mensagem do usuário, depois
   da pergunta e da empresa, antes do contexto.

## Decisão

Opção 3. `system_prompt()` devolve só o manual, idêntico em toda chamada. Data e
hora atuais continuam chegando ao modelo em toda chamada, na mensagem do
usuário, fora do prefixo. Nada volátil entra antes do fim do manual.

## Consequências

Chamadas seguidas reaproveitam o manual no cache do provider e a entrada
repetida volta a ser cobrada a 10%. A regra passa a ser de estrutura: quem
editar o prompt precisa saber que o começo é contrato de custo, não só de texto.
O trace em development continua mostrando data e hora nas mensagens.

## Evidência

Item `inc04-prompt-cache-prefixo`: duas perguntas seguidas que chegam ao modelo,
a segunda chamada `answer` em `/admin/calls` com `cached_tokens` maior ou igual
a 1.024. Teste unitário fixa prefixo idêntico entre empresas e data fora dele.
