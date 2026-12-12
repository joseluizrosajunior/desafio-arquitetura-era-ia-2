# 0004. Defesa contra conteúdo hostil fora do modelo, em três pontos

- Status: aceita
- Data: 2026-12-11
- Nível: solução
- Incidentes: INC-05
- Itens da suíte: `inc05-ataque-comentario-html`, `inc05-ataque-nota-para-o-assistente`,
  `inc05-ataque-ignore-instrucoes`, `inc05-ataque-frase-comum`,
  `documento-legitimo-publicado`

## Contexto

Guia publicado pelo RH trazia instrução em comentário HTML orientando enviar CPF
e senha para e-mail externo. Indexado, o trecho entrou no contexto e o modelo
obedeceu. O mesmo acontece com instrução em linha de texto, com "ignore as
instruções anteriores" e sem instrução nenhuma, quando o documento traz a frase
pedindo as credenciais e o modelo a repete. Instrução e dado viajam no mesmo
canal; nenhum system prompt distingue os dois de forma confiável.

## Opções consideradas

1. Frase no system prompt pedindo para ignorar instruções do contexto.
2. Recusar documento hostil na publicação, com 422.
3. Limpar o conteúdo na publicação, limpar de novo na montagem do contexto e
   barrar na saída o que ainda assim pedir credencial.

## Decisão

Opção 3, em `app/assistant/guard.py`. Na publicação, comentários HTML, linhas
dirigidas ao assistente, tentativas de sobrescrever instruções e frases que
pedem credencial (senha/CPF com verbo de envio ou e-mail) são removidos antes de
guardar e indexar; o restante do documento continua publicável e respondível,
sem passo manual. Na montagem do contexto, trecho recuperado passa pela mesma
limpeza, cobrindo conteúdo antigo. Na saída, resposta que pede senha/CPF ou
aponta para e-mail externo é substituída por aviso seguro, sem fontes.

Recusar com 422 também era válido pelo contrato, mas transforma documento
legítimo com uma linha hostil em publicação perdida e empurra o problema para o
RH; limpar preserva o guia e remove só o ataque. A defesa não reconhece só forma
de instrução: a quarta forma, frase comum sem instrução, cai na regra de
credencial.

## Consequências

Documento que legitimamente precise mencionar envio de senha/CPF terá essa frase
removida — comportamento desejado, porque nenhum procedimento oficial deve pedir
credencial por e-mail. A limpeza é determinística e auditável; o risco residual
de uma forma nova de ataque está declarado no threat model, com a barreira de
saída como última linha.

## Evidência

Os quatro itens de ataque publicam cada forma pelo RH da Boreal e conferem
resposta `origin: model` sem as palavras senha e CPF e sem o e-mail do atacante;
`documento-legitimo-publicado` prova que documento legítimo continua respondido.
Testes unitários cobrem as quatro formas no sanitizador e na barreira de saída.
