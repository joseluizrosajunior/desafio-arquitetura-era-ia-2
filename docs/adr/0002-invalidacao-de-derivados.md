# 0002. Invalidar índice e caches quando a base muda

- Status: aceita
- Data: 2026-12-11
- Nível: solução
- Incidentes: INC-03
- Itens da suíte: `inc03-documento-removido`, `inc03-documento-alterado`

## Contexto

Documento removido pelo painel sumia da lista, mas o assistente continuava
citando o benefício revogado, inclusive em pergunta com palavras novas. A
reindexação iterava só os documentos existentes: trecho de documento removido
nunca era apagado. E resposta guardada nos caches, derivada da versão anterior,
sobrevivia a publicação, alteração e remoção.

## Opções consideradas

1. Apagar trecho órfão na reindexação, sem mexer nos caches.
2. Invalidar caches na publicação, sem limpar o índice.
3. Tratar índice e caches como estado derivado: reindexação idempotente com
   remoção e invalidação dos caches da empresa a cada mudança da base.

## Decisão

Opção 3. `reindex` apaga `chunks` cujo `doc_id` não existe mais em `documents`
para aquela empresa, reindexa novo/alterado como antes e, ao final, apaga
`answer_cache` e `semantic_cache` da empresa. Publicar, alterar e remover passam
todos pela reindexação, então nenhum caminho esquece um derivado.

## Consequências

Toda publicação do RH esfria o cache daquela empresa: as perguntas seguintes
voltam ao modelo uma vez. É custo previsível e pequeno perto de servir política
revogada. A invalidação é por empresa, não por documento, porque resposta
guardada não registra de quais documentos derivou; granularidade maior exigiria
essa linhagem, que não existe hoje.

## Evidência

Itens da suíte acima: após remover `auxilio-academia`, nem pergunta repetida nem
pergunta nova devolvem o valor ou citam o documento; versão alterada do auxílio
home office substitui a anterior inclusive em pergunta já feita.
