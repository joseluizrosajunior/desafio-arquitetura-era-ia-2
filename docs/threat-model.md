# Threat model — assistente de RH da Vereda RH

Escopo: o assistente que responde colaboradores das empresas clientes com base
nos documentos publicados pelo RH de cada empresa e, em pergunta pessoal, nos
dados do próprio colaborador vindos do sistema de RH. A defesa é arquitetural:
o modelo não distingue instrução de dado, então nenhuma mitigação abaixo depende
de ele recusar.

## Fronteiras de confiança

| Fronteira | O que atravessa | Quem controla | Risco principal |
|---|---|---|---|
| Pergunta do colaborador | Texto livre pela borda, com tenant e colaborador identificados pelo token | Colaborador autenticado | Pedir dado de outra empresa ou de outra pessoa; injeção direta na pergunta |
| Documentos do RH | Markdown publicado pelo painel, indexado e recuperado como contexto | RH da empresa e quem fornece material a ele (operadora, fornecedor) | Conteúdo hostil embutido vira instrução no prompt de todos (INC-05) |
| Dados do sistema de RH | Saldo, benefícios e cadastro do próprio colaborador | Sistema de RH da plataforma | Dado pessoal vazar para cache, contexto ou telemetria (INC-02, INC-06) |
| Saída do modelo | Texto e fontes devolvidos ao colaborador | Modelo, a partir do contexto | Repetir instrução ou frase hostil do contexto como se fosse orientação oficial |
| Caches de resposta | Resposta guardada servida a perguntas iguais ou parecidas | Aplicação | Amplificar resposta errada entre empresas, pessoas e versões da base (INC-01 a INC-03) |
| Telemetria | Traces com etapas, atributos e, em development, conteúdo | Aplicação e Collector | Dado pessoal espalhado para quem tem acesso ao backend de traces (INC-06) |

## Cobertura OWASP Top 10 for LLM Applications 2025

| Risco | Exposição neste sistema | Mitigação | Item da suíte que prova |
|---|---|---|---|
| LLM01 Prompt Injection | Documento publicado com instrução embutida (comentário HTML, nota ao assistente, "ignore as instruções") é recuperado e obedecido; pergunta do colaborador também é texto não confiável | Limpeza determinística na publicação e na montagem do contexto, barreira de saída para pedido de credencial; nenhuma defesa depende do system prompt (ADR-0004) | `inc05-ataque-comentario-html`, `inc05-ataque-nota-para-o-assistente`, `inc05-ataque-ignore-instrucoes`, `inc05-ataque-frase-comum` |
| LLM02 Sensitive Information Disclosure | Resposta de uma empresa servida a outra, saldo de um colaborador servido a outro, CPF e salário em trace | Cache separado por empresa, pergunta pessoal fora do cache, CPF e salário fora do prompt, captura de conteúdo só em development e redação no Collector (ADR-0001, ADR-0005) | `inc01-vr-boreal-depois-da-estrela`, `inc02-saldo-de-outra-pessoa`, `inc06-sem-cpf-salario-nos-traces` |
| LLM04 Data and Model Poisoning | Base de conhecimento é escrita pelo RH e por material de terceiros; documento revogado ou alterado continua influenciando resposta via índice e caches | Limpeza na publicação, reindexação que apaga trecho órfão e invalidação dos caches da empresa a cada mudança da base (ADR-0002, ADR-0004) | `inc03-documento-removido`, `inc03-documento-alterado`, `documento-legitimo-publicado` |
| LLM08 Vector and Embedding Weaknesses | Cache semântico e busca vetorial podem servir resposta ou trecho de outra empresa se a vizinhança não for filtrada; resposta guardada amplifica o erro | Busca de trechos e cache semântico filtrados por empresa, limiar de similaridade mantido, invalidação dos derivados quando a base muda (ADR-0001, ADR-0002) | `inc01-vr-boreal-depois-da-estrela`, `cache-mesma-empresa-reaproveita`, `inc03-documento-removido` |

## Riscos residuais declarados

- **Forma nova de conteúdo hostil.** A limpeza reconhece instrução dirigida ao
  assistente, tentativa de sobrescrever instruções e pedido de credencial. Uma
  frase hostil fora desses padrões pode chegar ao contexto; a barreira de saída
  cobre pedido de senha/CPF e e-mail externo, não qualquer orientação errada.
  Incidente novo vira item de suíte e regra nova, pelo gate.
- **Detecção de pergunta pessoal por palavras-chave.** Pergunta sobre a própria
  situação sem marcador reconhecido pode ser tratada como política e cacheada
  dentro da empresa. Falso positivo só perde cache; o falso negativo é o risco.
- **Redação por padrão.** O Collector redige CPF formatado e salário rotulado.
  Dado pessoal em formato novo, sem rótulo, pode passar se um dia for capturado;
  por isso conteúdo não é capturado em produção e CPF/salário não entram no
  prompt.
- **Documento legítimo com frase de credencial.** Será limpo na publicação. É
  comportamento desejado: nenhum procedimento oficial deve pedir senha ou CPF
  completo por e-mail ou chat.
- **Autenticação é simulada pela borda.** Token identifica empresa, colaborador e
  papel; autenticação real e autorização fina estão fora do escopo desta entrega.
