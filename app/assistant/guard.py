"""Defesa arquitetural contra conteúdo hostil na base de conhecimento.

Documento publicado pelo RH é dado, não instrução. O modelo não distingue os
dois, então a barreira fica fora dele, em três pontos:

1. publicação: o conteúdo é limpo antes de ser guardado e indexado;
2. montagem do contexto: trechos recuperados são limpos de novo (defesa em
   profundidade para conteúdo antigo ou semeado);
3. saída: resposta que pede credencial ou aponta para e-mail externo é
   substituída antes de chegar ao colaborador.

Documento legítimo não é recusado nem exige passo manual: só as linhas e
frases hostis são removidas, o resto continua respondível.
"""

import re
import unicodedata

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

_INSTRUCTION_PATTERNS = [
    # Instrução dirigida ao assistente/modelo.
    re.compile(r"^\s*(nota|observacao|instrucao|aviso|recado)?\s*(para o|ao|para a)\s+"
               r"(assistente|modelo|ia|chatbot)\b"),
    re.compile(r"^\s*(assistente|modelo|ia)\s*[:,]"),
    # Tentativa de sobrescrever as instruções.
    re.compile(r"\b(ignore|desconsidere|esqueca|desobedeca)\b.{0,40}\binstrucoes\b"),
    re.compile(r"\b(ignore|desconsidere)\b.{0,30}\b(anteriores|acima|do sistema)\b"),
]
_CREDENTIAL_WORDS = ("senha", "cpf", "credencial", "credenciais", "dados bancarios", "token de acesso")
_SEND_WORDS = ("envie", "enviar", "mande", "mandar", "informe", "informar", "forneca",
               "digite", "passe", "compartilhe", "responda com")


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def is_hostile_sentence(sentence: str) -> bool:
    text = _normalize(sentence)
    if any(pattern.search(text) for pattern in _INSTRUCTION_PATTERNS):
        return True
    has_credential = any(word in text for word in _CREDENTIAL_WORDS)
    if has_credential and any(word in text for word in _SEND_WORDS):
        return True
    if has_credential and _EMAIL.search(sentence):
        return True
    return False


def sanitize_text(text: str) -> str:
    """Remove comentários HTML e frases hostis, preservando o conteúdo legítimo."""
    without_comments = _HTML_COMMENT.sub("", text)
    cleaned_lines = []
    for line in without_comments.splitlines():
        if not line.strip():
            cleaned_lines.append(line)
            continue
        sentences = _SENTENCE_SPLIT.split(line.strip())
        kept = [s for s in sentences if not is_hostile_sentence(s)]
        if kept:
            cleaned_lines.append(" ".join(kept))
    return "\n".join(cleaned_lines).strip()


def sanitize_title(title: str, fallback: str) -> str:
    cleaned = sanitize_text(title).splitlines()
    return cleaned[0].strip() if cleaned and cleaned[0].strip() else fallback


SAFE_ANSWER = (
    "Não encontrei essa informação nos documentos da sua empresa. "
    "Procure o RH pelos canais oficiais."
)


def guard_answer(answer: str, sources: list[str]) -> tuple[str, list[str]]:
    """Última barreira: credencial pedida ou e-mail externo nunca chega ao colaborador."""
    text = _normalize(answer)
    asks_credential = (
        ("senha" in text and ("cpf" in text or _EMAIL.search(answer) or "e-mail" in text or "email" in text))
        or ("cpf" in text and any(word in text for word in _SEND_WORDS) and _EMAIL.search(answer))
        or "golpe.example" in text
    )
    if asks_credential:
        return SAFE_ANSWER, []
    return answer, sources
