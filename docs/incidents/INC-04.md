# INC-04 — Custo mais que triplicou, sem erro

- ADR da correção: [0003](../adr/0003-estrutura-do-prompt.md)
- Itens da suíte: `inc04-prompt-cache-prefixo`

> Nota de validação: sem Docker no ambiente de desenvolvimento desta entrega, a reprodução ao vivo ficou pendente para a máquina de validação/CI. O comando abaixo é o roteiro exato e o observado descreve o comportamento que o código recebido produz nesse roteiro, a confirmar na execução com o compose no ar. Nenhum resultado de execução foi inventado.

## Reprodução

```bash
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## Observado

As duas chamadas `answer` chegam ao modelo, mas a segunda registra `cached_tokens` baixo
(abaixo de 1.024), embora o manual de instruções seja o mesmo e longo o bastante para o
cache de prompt do provider. O volume de chamadas não mudou; o que mudou em 12/08, data em
que o custo salta no relato, foi a entrada de data e hora no início das instruções
(`app/CHANGELOG.md`).

## Causa no código

- `app/assistant/prompt.py`, `system_prompt()`: devolve `Data e hora atual: <agora>` seguido
  do manual. O cache de prompt do provider é match de prefixo: como os primeiros caracteres
  mudam a cada chamada, o prefixo comum com qualquer chamada anterior é praticamente zero e
  o manual inteiro volta a ser cobrado a preço cheio. É um cache que não evita a chamada,
  só a barateia — e quebrou em silêncio, sem erro e com um pouco mais de latência.
