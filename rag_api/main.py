"""Internal FastAPI service. Run on loopback; do not expose it publicly."""
import logging
from uuid import UUID, uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from rag_api.schemas import ChatRequest, ChatResponse, Readiness
from rag_api.service import RagService, ServiceUnavailable

logger = logging.getLogger(__name__)
REQUEST_ID_HEADER = "X-Request-ID"


def _request_id(raw):
    try:
        return str(UUID(raw)) if raw else str(uuid4())
    except (TypeError, ValueError):
        return str(uuid4())


def error(request, status, code, message):
    return JSONResponse(status_code=status, content={
        "code": code, "message": message, "requestId": request.state.request_id,
    })


def create_app(service=None):
    service = service if service is not None else RagService()
    api = FastAPI(title="HeritageGPT Internal RAG API", version="1.0.0")

    @api.middleware("http")
    async def track_request(request, call_next):
        request.state.request_id = _request_id(request.headers.get(REQUEST_ID_HEADER))
        try:
            response = await call_next(request)
        except Exception as exc:
            # Never echo prompts, API keys, tracebacks or provider payloads.
            logger.error("Internal API request %s failed: %s",
                         request.state.request_id, type(exc).__name__)
            response = error(request, 500, "INTERNAL_ERROR", "The RAG service could not complete the request.")
        response.headers[REQUEST_ID_HEADER] = request.state.request_id
        return response

    @api.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return error(request, 422, "INVALID_REQUEST", "Check the question, language, filters and history limits.")

    @api.exception_handler(ServiceUnavailable)
    async def unavailable(request: Request, exc: ServiceUnavailable):
        return error(request, 503, exc.code, "The RAG service is not ready or is busy.")

    @api.get("/internal/v1/health")
    def health():
        return {"status": "UP"}

    @api.get("/internal/v1/ready", response_model=Readiness)
    def ready(response: Response):
        status = service.readiness()
        if status.status != "UP":
            response.status_code = 503
        return status

    @api.post("/internal/v1/chat", response_model=ChatResponse)
    def chat(body: ChatRequest, request: Request):
        result = service.chat(body)
        # Deliberately expose only contract fields, never retrieved_chunks,
        # internal retry diagnostics or provider payloads.
        payload = ChatResponse.model_validate({**result, "request_id": request.state.request_id})
        if payload.status == "success":
            if (not payload.sources or
                    [s.source_number for s in payload.sources] != list(range(1, len(payload.sources) + 1))):
                raise RuntimeError("Invalid citation identity")
        elif payload.sources or payload.map_markers:
            raise RuntimeError("Failed answer has sources")
        if len(payload.sources) > payload.retrieved_count:
            raise RuntimeError("Invalid retrieval count")
        return payload

    return api


app = create_app()
