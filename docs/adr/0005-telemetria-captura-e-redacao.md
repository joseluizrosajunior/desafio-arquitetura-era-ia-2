# 0005. Telemetria pelo Collector, captura por ambiente e redação na borda

- Status: aceita
- Data: 2026-12-11
- Nível: corporativa
- Incidentes: INC-06
- Itens da suíte: `inc06-sem-cpf-salario-nos-traces`

## Contexto

Traces de produção guardavam pergunta, prompt e resposta, e o prompt de pergunta
pessoal incluía CPF e salário do colaborador. Todo o time de engenharia tinha
acesso ao Jaeger e os traces ficavam por semanas. Ao mesmo tempo, o suporte
precisa ver o que o assistente recebeu para investigar reclamação, e um span por
requisição mostra que errou, não onde: a resposta vem de cache, busca e modelo.

## Opções consideradas

1. Parar de capturar conteúdo e manter exportação direta ao Jaeger.
2. Redigir só na aplicação, antes de exportar.
3. Collector no meio: aplicação instrumenta por etapa, captura decidida pelo
   ambiente, Collector redige CPF e salário antes do backend.

## Decisão

Opção 3. Serviço `otel-collector` no compose, configuração em `otel/`; a
aplicação exporta para o Collector e só ele exporta para o Jaeger. Trace do
`/ask` tem span por etapa (`cache.lookup`, `retrieval.search`, `llm.chat`, além
de `hr.get_employee` em pergunta pessoal), span raiz com `app.tenant_id` e
`app.origin`, e span do modelo nas GenAI semantic conventions
(`gen_ai.request.model`, `gen_ai.usage.input_tokens`,
`gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens`).

Captura de conteúdo é uma configuração só, o ambiente: em `production` nenhum
conteúdo vai ao trace; em `development` pergunta, mensagens ao modelo e resposta
vão. Em qualquer ambiente, o Collector redige CPF e salário antes de exportar.
Além disso, CPF e salário saíram do bloco do colaborador no prompt: dado que a
resposta não usa não entra no contexto, no trace nem no cache.

Esta política vale para outros sistemas da plataforma, não só para o assistente:
instrumentação em padrão aberto, destino reversível no Collector, conteúdo só
fora de produção e dado pessoal redigido na última barreira.

## Consequências

Investigar em produção mostra etapa, empresa, origem e tokens, não o texto; texto
exige reproduzir em development. Há um serviço a mais para operar, justificado
por ser o ponto onde se decide o que sai e para onde. Redação por padrão cobre
CPF formatado e salário rotulado; formato novo de dado pessoal exige regra nova,
risco residual no threat model.

## Evidência

Item `inc06-sem-cpf-salario-nos-traces` busca CPF e salário na API do Jaeger após
pergunta pessoal. No roteiro do avaliador: spans e atributos no trace, nenhum
conteúdo em production, mensagens com data e hora em development, e busca por CPF
e salários zerada nos dois ambientes.
