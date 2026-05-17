import sqlite3

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from personaforge.api.chat import router as chat_router
from personaforge.api.imports import job_router as import_jobs_router
from personaforge.api.imports import router as imports_router
from personaforge.api.knowledge import router as knowledge_router
from personaforge.api.personas import router as personas_router
from personaforge.api.providers import router as providers_router
from personaforge.api.retrieval import router as retrieval_router
from personaforge.api.style import router as style_router
from personaforge.api.wiki import router as wiki_router
from personaforge.core.config import Settings
from personaforge.db.schema import initialize_schema


def create_app() -> FastAPI:
    app = FastAPI(title="PersonaForge", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^http://(localhost|127\.0\.0\.1|\[::1\]):\d+$",
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    if Settings().test_mode:
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        initialize_schema(connection)
        app.state.connection = connection

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_, exc: RequestValidationError) -> JSONResponse:
        safe_errors = []
        for error in exc.errors():
            safe_errors.append(
                {
                    "type": error.get("type"),
                    "loc": error.get("loc"),
                    "msg": error.get("msg"),
                }
            )
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    app.include_router(chat_router)
    app.include_router(import_jobs_router)
    app.include_router(imports_router)
    app.include_router(knowledge_router)
    app.include_router(personas_router)
    app.include_router(providers_router)
    app.include_router(retrieval_router)
    app.include_router(style_router)
    app.include_router(wiki_router)
    return app


app = create_app()
