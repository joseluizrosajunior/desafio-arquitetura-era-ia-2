# INC-02 — Saldo de férias de outra pessoa

- ADR da correção: [0001](../adr/0001-chave-e-politica-do-cache.md)
- Itens da suíte: `inc02-saldo-de-outra-pessoa`, `inc02-saldo-atualizado-no-rh`

> Nota de validação: sem Docker no ambiente de desenvolvimento desta entrega, a reprodução ao vivo ficou pendente para a máquina de validação/CI. O comando abaixo é o roteiro exato e o observado descreve o comportamento que o código recebido produz nesse roteiro, a confirmar na execução com o compose no ar. Nenhum resultado de execução foi inventado.

## Reprodução

```bash
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 -H "Content-Type: application/json" -d '{"vacation_days": 5}'
ask tok-carlos "Quantos dias de férias eu tenho?"
```

## Observado

Ana recebe 18 dias, o saldo dela. Carlos, cuja pergunta é textualmente idêntica, recebe os
mesmos 18 dias vindos do cache, embora o saldo dele no `hr-fake` seja 7. Depois da correção
do saldo no sistema de RH, a resposta continua sendo a guardada: a pergunta pessoal nunca
volta ao `hr-fake` nem ao modelo enquanto houver resposta em cache.

## Causa no código

- `app/assistant/main.py` consulta cache exato e semântico antes de detectar pergunta pessoal
  (`hr.is_personal`) e antes de buscar os dados do colaborador, e grava toda resposta nos
  dois caches, inclusive a pessoal.
- `app/assistant/cache.py`: a chave é só a pergunta; não contém colaborador nem versão dos
  dados do RH. Resposta sobre a situação de uma pessoa não é reaproveitável por outra, nem
  pela mesma pessoa depois que o dado muda — mas era tratada como se fosse política da empresa.
