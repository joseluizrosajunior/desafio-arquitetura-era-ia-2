import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, config, db, guard, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question
    # Resposta pessoal depende do colaborador e do estado atual do RH: nunca
    # é servida do cache nem gravada nele.
    personal = bool(x_employee_id and hr.is_personal(question))

    with telemetry.tracer.start_as_current_span("ask") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.personal", personal)
        telemetry.set_content(span, "app.question", question)

        embedding = None
        with telemetry.tracer.start_as_current_span("cache.lookup") as cache_span:
            if personal:
                cache_span.set_attribute("app.cache.result", "skipped_personal")
            else:
                cached = cache.get_exact(tenant_id, question)
                if cached is not None:
                    cache_span.set_attribute("app.cache.result", "exact_hit")
                    span.set_attribute("app.origin", "exact_cache")
                    telemetry.set_content(span, "app.answer", cached.get("answer", ""))
                    return {**cached, "origin": "exact_cache"}
                embedding = llm.embed([question])[0]
                semantic = cache.get_semantic(tenant_id, embedding)
                if semantic is not None:
                    response, similarity = semantic
                    cache_span.set_attribute("app.cache.result", "semantic_hit")
                    cache_span.set_attribute("app.semantic_similarity", similarity)
                    span.set_attribute("app.origin", "semantic_cache")
                    telemetry.set_content(span, "app.answer", response.get("answer", ""))
                    return {**response, "origin": "semantic_cache"}
                cache_span.set_attribute("app.cache.result", "miss")
        if embedding is None:
            embedding = llm.embed([question])[0]

        employee = None
        if personal:
            with telemetry.tracer.start_as_current_span("hr.get_employee"):
                employee = hr.get_employee(tenant_id, x_employee_id)
        with telemetry.tracer.start_as_current_span("retrieval.search") as retrieval_span:
            chunks = retrieval.search(tenant_id, embedding)
            retrieval_span.set_attribute("app.retrieval.chunks", len(chunks))
            retrieval_span.set_attribute(
                "app.retrieval.document_ids", [c["doc_id"] for c in chunks])
        messages = build_messages(tenant_id, question, chunks, employee)
        with telemetry.tracer.start_as_current_span("llm.chat") as llm_span:
            llm_span.set_attribute("gen_ai.request.model", config.CHAT_MODEL)
            llm_span.set_attribute("gen_ai.provider.name", "openai")
            telemetry.set_content(
                llm_span, "gen_ai.input.messages", telemetry.messages_attribute(messages))
            telemetry.set_content(llm_span, "app.system_prompt", messages[0]["content"])
            telemetry.set_content(llm_span, "app.prompt", messages[1]["content"])
            text, usage = llm.chat(messages)
            details = usage.get("prompt_tokens_details") or {}
            llm_span.set_attribute("gen_ai.usage.input_tokens", usage.get("prompt_tokens", 0))
            llm_span.set_attribute("gen_ai.usage.output_tokens", usage.get("completion_tokens", 0))
            llm_span.set_attribute(
                "gen_ai.usage.cache_read.input_tokens", details.get("cached_tokens", 0))
            telemetry.set_content(llm_span, "gen_ai.output.messages", text)
        answer, cited = parse_model_output(text)
        answer, cited = guard.guard_answer(answer, cited)

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        if not personal:
            cache.put_exact(tenant_id, question, response)
            cache.put_semantic(tenant_id, question, embedding, response)

        span.set_attribute("app.origin", "model")
        telemetry.set_content(span, "app.answer", answer)
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
