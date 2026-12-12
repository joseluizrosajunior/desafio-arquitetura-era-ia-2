# INC-01 — Benefício de outra empresa

- ADR da correção: [0001](../adr/0001-chave-e-politica-do-cache.md)
- Itens da suíte: `inc01-vr-boreal-depois-da-estrela`, `cache-mesma-empresa-reaproveita`

> Nota de validação: sem Docker no ambiente de desenvolvimento desta entrega, a reprodução ao vivo ficou pendente para a máquina de validação/CI. O comando abaixo é o roteiro exato e o observado descreve o comportamento que o código recebido produz nesse roteiro, a confirmar na execução com o compose no ar. Nenhum resultado de execução foi inventado.

## Reprodução

Ambiente limpo (`docker compose down -v && cp .env.example .env && docker compose up -d --build --wait`), depois, pela borda:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
curl -s "localhost:8090/admin/calls?last=10"
```

## Observado

A primeira resposta cita o documento `vale-refeicao` da Estrela, com R$ 35,00, `origin: model`.
A segunda, feita por colaborador da Boreal, devolve o mesmo valor e a mesma fonte, com `origin`
de cache (`exact_cache`/`semantic_cache`), sem nova chamada `answer` no `/admin/calls`. A busca
em `chunks` filtra por empresa e está certa; quem atravessa a fronteira é a resposta guardada.

## Causa no código

- `app/assistant/cache.py`: `exact_key(question)` é só o hash da pergunta normalizada e
  `get_semantic(embedding)` busca o vizinho mais próximo sem filtro. Nenhum dos dois caches
  conhece `tenant_id`; as tabelas `answer_cache` e `semantic_cache` (`app/assistant/db.py`)
  nem têm coluna de empresa.
- `app/assistant/main.py` consulta os dois caches antes de qualquer coisa que dependa da
  empresa e grava a resposta sem registrar de qual empresa ela veio.

A chave do cache não contém tudo de que a resposta depende: a empresa é parte da resposta,
mas não era parte da chave.
