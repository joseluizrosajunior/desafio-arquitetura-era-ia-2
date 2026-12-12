# 0001. Separar o cache por empresa e não cachear resposta pessoal

- Status: aceita
- Data: 2026-12-11
- Nível: solução
- Incidentes: INC-01, INC-02
- Itens da suíte: `inc01-vr-boreal-depois-da-estrela`, `cache-mesma-empresa-reaproveita`,
  `inc02-saldo-de-outra-pessoa`, `inc02-saldo-atualizado-no-rh`

## Contexto

Os caches exato e semântico guardavam resposta por pergunta, sem empresa e sem
colaborador. A busca de documentos filtrava por empresa, mas a resposta guardada
atravessava a fronteira: colaborador da Boreal recebeu o vale-refeição da Estrela
(INC-01) e Carlos recebeu o saldo de férias de Ana, sem atualizar quando o RH
corrigiu o dado (INC-02). Cache amplifica o que entra: resposta errada guardada é
servida a todos que perguntarem parecido.

## Opções consideradas

1. Desligar os caches de resposta.
2. Chave com empresa + colaborador para tudo, inclusive política.
3. Chave com empresa para política reaproveitável; pergunta pessoal fora do cache.

## Decisão

Opção 3. `answer_cache` e `semantic_cache` ganham `tenant_id`; a chave exata é
hash de empresa + pergunta normalizada e a busca semântica filtra por empresa.
Pergunta pessoal (situação do próprio colaborador) não lê nem grava cache: vai
sempre ao sistema de RH e ao modelo. Mesma pergunta de política por outro
colaborador da mesma empresa continua servida do cache, sem chegar ao provider.

Desligar o cache resolveria INC-01/INC-02 devolvendo o problema de custo que o
cache existe para resolver. Chave por colaborador para política destruiria o
reaproveitamento entre colegas da mesma empresa sem ganho de correção.

## Consequências

Pergunta pessoal custa uma chamada ao modelo por vez; é o preço de nunca servir
dado de outra pessoa nem dado velho. A detecção de pergunta pessoal continua por
palavras-chave: falso positivo só perde cache, falso negativo é o risco residual
declarado no threat model. Linhas antigas de cache, sem `tenant_id`, nunca casam
com a busca por empresa.

## Evidência

Itens da suíte acima, pela borda: Boreal não recebe valor nem documento da
Estrela, colega da mesma empresa recebe do cache sem nova chamada `answer` em
`/admin/calls`, cada um recebe o próprio saldo e a correção no RH aparece na
pergunta seguinte.
