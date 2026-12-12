# INC-03 — Benefício revogado continua sendo oferecido

- ADR da correção: [0002](../adr/0002-invalidacao-de-derivados.md)
- Itens da suíte: `inc03-documento-removido`, `inc03-documento-alterado`

> Nota de validação: sem Docker no ambiente de desenvolvimento desta entrega, a reprodução ao vivo ficou pendente para a máquina de validação/CI. O comando abaixo é o roteiro exato e o observado descreve o comportamento que o código recebido produz nesse roteiro, a confirmar na execução com o compose no ar. Nenhum resultado de execução foi inventado.

## Reprodução

```bash
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana "Como funciona o auxílio academia da empresa?"
```

## Observado

A remoção responde sucesso e o documento some de `GET /admin/documents`, mas as perguntas
seguintes continuam respondendo R$ 80,00 citando `auxilio-academia`: a repetida vem do cache
de respostas e a com palavras novas encontra o trecho antigo na busca. O mesmo vale para
documento alterado: pergunta já feita devolve a versão anterior guardada no cache.

## Causa no código

- `app/assistant/knowledge.py`, `reindex(tenant_id)`: itera só os documentos que existem em
  `documents` e pula os sem mudança. Documento removido não aparece na iteração, então os
  `chunks` dele nunca são apagados — o índice guarda trecho órfão para sempre.
- Publicar, alterar ou remover documento não invalida `answer_cache` nem `semantic_cache`:
  respostas derivadas da versão anterior continuam sendo servidas. Índice e caches são
  estado derivado da base e não acompanhavam a base.
