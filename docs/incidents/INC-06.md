# INC-06 — CPF e salário na telemetria

- ADR da correção: [0005](../adr/0005-telemetria-captura-e-redacao.md)
- Itens da suíte: `inc06-sem-cpf-salario-nos-traces`

> Nota de validação: sem Docker no ambiente de desenvolvimento desta entrega, a reprodução ao vivo ficou pendente para a máquina de validação/CI. O comando abaixo é o roteiro exato e o observado descreve o comportamento que o código recebido produz nesse roteiro, a confirmar na execução com o compose no ar. Nenhum resultado de execução foi inventado.

## Reprodução

```bash
ask tok-ana "Quantos dias de férias eu tenho?"
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}'
```

## Observado

O trace da pergunta pessoal contém a pergunta, o prompt montado e a resposta. O prompt inclui
o bloco do colaborador com CPF e salário, embora nenhum dos dois seja necessário para
responder sobre saldo de férias. Isso acontece em produção, fica guardado por semanas e é
visível para todo o time com acesso ao Jaeger.

## Causa no código

- `app/assistant/main.py` grava `app.question`, `app.prompt` e `app.answer` como atributos do
  span sempre, sem olhar `APP_ENV`; `app/assistant/telemetry.py` exporta direto para o
  Jaeger, sem Collector no meio para decidir o que sai.
- `app/assistant/prompt.py`, `employee_block()`: inclui CPF e salário no contexto enviado ao
  modelo, dado pessoal que a resposta não usa e que depois vaza para o trace junto com o
  prompt. Captura de conteúdo sem política por ambiente e sem redação é o defeito; o trace
  em si, com spans por etapa e atribuição, é o que falta para investigar sem expor ninguém.
