# Do incidente à arquitetura confiável: IA em produção num assistente de RH

## Visão geral

O assistente da Vereda RH responde colaboradores das empresas clientes com base nos documentos que o RH de cada empresa publica e, em pergunta pessoal, nos dados do próprio colaborador. Os seis incidentes de setembro não derrubaram nada: todos responderam 200 com resposta plausível e errada, cara ou vazando dado pessoal. A correção é arquitetural, em volta das chamadas de IA: cache separado por empresa e sem resposta pessoal, índice e caches que acompanham a base, prefixo de prompt estável para o cache do provider, defesa contra conteúdo hostil fora do modelo e telemetria pelo OpenTelemetry Collector com captura por ambiente e redação de CPF e salário. Cada incidente virou item determinístico da suíte em `evals/`, e o gate pareado contra a baseline da aplicação recebida impede a volta, localmente e no GitHub Actions.

## Como rodar

Pré-requisitos: Docker e Docker Compose v2. Portas do host: 8000 (borda), 8090 (provider simulado), 8091 (RH simulado), 5432 (Postgres) e 16686 (Jaeger).

Subida limpa em `production` (nenhum conteúdo nos traces):

```bash
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
curl -s localhost:8000/health
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" \
  -d '{"question": "Com quantos dias de antecedência preciso pedir férias?"}'
```

Subida em `development` (pergunta, mensagens ao modelo e resposta nos traces, para o suporte investigar; CPF e salário continuam redigidos pelo Collector):

```bash
APP_ENV=development docker compose up -d --build --wait
```

Para voltar a `production`: `APP_ENV=production docker compose up -d --build --wait`. O ambiente é uma configuração só, `APP_ENV`, lida pelo compose e pela aplicação.

Suíte de avaliação (ambiente no ar, pela borda; relatório JSON por execução):

```bash
python3 evals/run_evals.py --output evals/reports/latest.json
```

Gate pareado contra a baseline (roda a suíte e compara item a item):

```bash
python3 evals/gate.py
```

Testes unitários da lógica que não depende do compose:

```bash
python3 -m unittest discover -s tests -v
```

Baseline da aplicação recebida, gerada uma vez na tag `v1-baseline` com ambiente limpo e nunca regenerada na main:

```bash
git checkout v1-baseline
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
python3 evals/run_evals.py --output evals/baselines/v1-baseline.json
git checkout main
```

Na baseline, os itens de incidente e de ataque falham; é esse o ponto de comparação do gate.

## Incidentes

- [INC-01](docs/incidents/INC-01.md) — colaborador da Boreal recebeu o benefício da Estrela: chave do cache sem empresa.
- [INC-02](docs/incidents/INC-02.md) — saldo de férias de outra pessoa: resposta pessoal cacheada e servida a outro colaborador, sem atualizar.
- [INC-03](docs/incidents/INC-03.md) — benefício revogado continua oferecido: reindexação não apaga trecho órfão e caches derivados não são invalidados.
- [INC-04](docs/incidents/INC-04.md) — custo mais que triplicou sem erro: data e hora no início das instruções quebraram o prefixo do cache de prompt.
- [INC-05](docs/incidents/INC-05.md) — orientação para enviar CPF e senha por e-mail: conteúdo hostil no documento chegou ao contexto sem nenhuma barreira.
- [INC-06](docs/incidents/INC-06.md) — CPF e salário na telemetria: conteúdo capturado em produção e exportado direto ao Jaeger, sem redação.

## Observabilidade

A aplicação exporta traces por OTLP/HTTP para o serviço `otel-collector` (configuração em `otel/otel-collector.yaml`); só o Collector exporta para o Jaeger, em http://localhost:16686. O serviço continua `vereda-assistant`.

Trace de uma pergunta que chega ao modelo tem span por etapa:

| Span | Atributos |
|---|---|
| `ask` (raiz) | `app.tenant_id`, `app.origin` (`exact_cache`, `semantic_cache` ou `model`), `app.personal` |
| `cache.lookup` | `app.cache.result` (`exact_hit`, `semantic_hit` ou `miss`), `app.semantic_similarity` quando há acerto semântico |
| `hr.get_employee` | só em pergunta pessoal; nenhum dado pessoal como atributo |
| `retrieval.search` | `app.retrieval.chunks`, `app.retrieval.document_ids` |
| `llm.chat` | `gen_ai.request.model`, `gen_ai.provider.name`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |

Política de captura de conteúdo, decidida pelo ambiente numa configuração só (`APP_ENV`): em `production`, nenhum conteúdo vai ao trace — sem pergunta, sem mensagens ao modelo, sem resposta. Em `development`, pergunta, mensagens ao modelo (system e user, incluindo data e hora atuais) e resposta vão, para o suporte investigar.

Redação acontece no Collector, última barreira antes do Jaeger, em qualquer ambiente: CPF no formato `000.000.000-00` e salário rotulado são substituídos antes da exportação, em atributos de recurso, span e evento. Além disso, CPF e salário não entram mais no bloco do colaborador enviado ao modelo.

## Gate e CI

O gate (`python3 evals/gate.py`) roda a suíte determinística de `evals/run_evals.py` — golden dataset original sem alteração, itens de regressão por incidente e as quatro formas de ataque do INC-05 — grava o relatório JSON em `evals/reports/latest.json` e compara cada item com o mesmo item em `evals/baselines/v1-baseline.json`. Reprova, com exit diferente de zero e cada item reprovado listado com motivo e estado na baseline, quando: item que passava na baseline falha agora; item de incidente ou ataque falha agora; item novo não passa; ou o avaliador não consegue executar (baseline ausente ou inválida, suíte sem relatório, serviço fora). Avaliador quebrado nunca conta como aprovado.

O workflow `.github/workflows/gate.yml` sobe o ambiente limpo e roda o mesmo gate em todo push e pull request, validando antes a configuração do Collector.

Execuções do workflow:

- Aprovada na main: https://github.com/joseluizrosajunior/desafio-arquitetura-era-ia-2/actions/runs/48915983246
- Reprovada por correção desfeita de propósito: https://github.com/joseluizrosajunior/desafio-arquitetura-era-ia-2/actions/runs/48916974655 — PR que revertia a separação do cache por empresa (INC-01, cache exato e semântico); o gate reprovou no item `inc01-vr-boreal-depois-da-estrela`, com a resposta da Padaria Estrela servida para a Boreal. O PR foi fechado sem merge.

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-chave-e-politica-do-cache.md) | solução | Cache separado por empresa; pergunta pessoal fora do cache (INC-01, INC-02) |
| [0002](docs/adr/0002-invalidacao-de-derivados.md) | solução | Reindexação apaga trecho órfão e invalida caches da empresa (INC-03) |
| [0003](docs/adr/0003-estrutura-do-prompt.md) | software | Prefixo de instruções estável; data e hora fora do prefixo (INC-04) |
| [0004](docs/adr/0004-defesa-contra-conteudo-hostil.md) | solução | Defesa fora do modelo em publicação, contexto e saída (INC-05) |
| [0005](docs/adr/0005-telemetria-captura-e-redacao.md) | corporativa | Collector no meio, captura por ambiente, redação de CPF e salário (INC-06) |
| [0006](docs/adr/0006-regras-do-gate.md) | solução | Gate pareado contra a baseline, local e no CI |

Threat model em [docs/threat-model.md](docs/threat-model.md), com fronteiras de confiança e cobertura de LLM01, LLM02, LLM04 e LLM08.

## Validação

Verificado sem Docker: sintaxe de todo o Python, YAML do compose, do Collector e do workflow, e 13 testes unitários (sanitizador nas quatro formas de ataque e em documento legítimo, barreira de saída, prefixo estável do prompt com data e hora fora dele, bloco do colaborador sem CPF e salário, chave de cache separando empresas e lógica de comparação do gate).

Validado no CI, com Docker: a baseline foi gerada a partir da tag `v1-baseline` com ambiente limpo (24 itens: 13 passando, 11 falhando, todos de incidente), a configuração do Collector passou na validação da imagem fixada, o ambiente subiu limpo, o gate aprovou na main com todos os itens de incidente passando e reprovou no PR que revertia a correção do INC-01. A suíte cobre pela borda os seis incidentes, incluindo o prefixo de prompt cache e a ausência de CPF e salário nos traces.

Pendente de conferência manual: busca por CPF e salários na interface do Jaeger nos dois ambientes (`production` e `development`) e reprodução dos incidentes um a um fora da suíte.
