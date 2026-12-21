"""Serve the local UI and API with Host validation and one CSRF token per app instance."""

import base64
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi import Path as PathParam
from fastapi import Request as HTTPRequest
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .library import Note, publish, versions
from .schemas import LabError, Request, Review
from .service import Lab


def create_app(lab: Lab, *, filing_access: dict[str, str] | None = None) -> FastAPI:
    app = FastAPI(title="Public Evidence Lab", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"]
    )
    csrf = secrets.token_urlsafe(32)
    credentials = {}
    if filing_access is not None:
        if (
            set(filing_access) != {"reader", "editor"}
            or len(set(filing_access.values())) != 2
            or min(map(len, filing_access.values())) < 16
        ):
            raise ValueError("distinct reader and editor passwords required")
        credentials = {
            name: b"Basic " + base64.b64encode(f"{name}:{password}".encode())
            for name, password in filing_access.items()
        }

    @app.middleware("http")
    async def local_boundary(request: HTTPRequest, call_next):
        if credentials:
            supplied = request.headers.get("authorization", "").encode()
            roles = [r for r, key in credentials.items() if secrets.compare_digest(supplied, key)]
            if not roles:
                return JSONResponse(
                    {"detail": "SIGN_IN_REQUIRED"},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="Filings", charset="UTF-8"'},
                )
            request.state.role = roles[0]
            if request.method not in {"GET", "HEAD"} and request.url.path != "/api/search":
                if request.state.role != "editor":
                    return JSONResponse({"detail": "REJECTED"}, status_code=403)
        if request.method not in {"GET", "HEAD"}:
            if not secrets.compare_digest(request.headers.get("x-lab-token", ""), csrf):
                return JSONResponse({"detail": "REJECTED"}, status_code=403)
            if int(request.headers.get("content-length", "0")) > 16_384:
                return JSONResponse({"detail": "INVALID_REQUEST"}, status_code=413)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(LabError)
    async def safe_error(request, error):
        return JSONResponse({"detail": error.code}, status_code=409)

    @app.get("/", response_class=HTMLResponse)
    def home(request: HTTPRequest):
        if credentials:
            return (
                (Path(__file__).parent / "static/filings.html")
                .read_text(encoding="utf-8")
                .replace("CSRF_TOKEN", csrf)
                .replace("ACCESS_ROLE", request.state.role)
                .replace(
                    "ENCODER_NAME",
                    "MiniLM"
                    if lab.retriever.encoder.identity.startswith("sentence-transformers:")
                    else "token hashing",
                )
            )
        html = (
            (Path(__file__).parent / "static/index.html")
            .read_text(encoding="utf-8")
            .replace("CSRF_TOKEN", csrf)
        )

        chunks = lab.corpus.all_chunks(lab.corpus.revision)
        if chunks and all(e.document_id.startswith("population-") for e in chunks):
            html = html.replace(
                "Ask a question. Inspect its evidence. Decide what deserves your approval.",
                "Compare populations, investigate the methods, "
                "check each source, and export a reviewed report.",
            )
            html = html.replace(
                "Demo corpus: original, synthetic PebbleKit documentation. No real product policy.",
                "World Bank population estimates, 2000–2024. Eight countries plus World. "
                "Growth measures total change over the selected period. CC BY 4.0.",
            ).replace("What is beacon batch limit?", "What is India population 2024?")
            html = html.replace(
                '<option value="fixture">Fixture / extractive</option>',
                '<option value="population">Cited numbers / deterministic extraction</option>'
                '<option value="evidence">Search source passages</option>',
            ).replace(
                "Try “What is opal retry limit?” or "
                "“What is harbor batch limit and iris cache capacity?”",
                "Try “World population 2024”, “Nigeria population growth 2000 2024”, "
                "or “India China population difference 2024”. "
                "Search source passages to explore methodology without a model.",
            )
        elif chunks and all(e.source_url for e in chunks):
            html = html.replace(
                "Demo corpus: original, synthetic PebbleKit documentation. No real product policy.",
                "Developer onboarding: five Python 3.12.8 Tutorial chapters. "
                "Public PSF documentation; pinned source hashes and exact evidence offsets.",
            ).replace("What is beacon batch limit?", "How do I handle exceptions?")
            html = html.replace(
                '<option value="fixture">Fixture / extractive</option>',
                '<option value="evidence">Evidence search / no generated answer</option>',
            ).replace(
                "Try “What is opal retry limit?” or "
                "“What is harbor batch limit and iris cache capacity?”",
                "Try “list comprehensions”, “reading and writing files”, or “import modules”.",
            )
        if lab.retriever.encoder.identity.startswith("sentence-transformers:"):
            html = html.replace(
                "Dense defaults to token-hash cosine, not learned semantics.",
                "Document search uses the configured local MiniLM learned embeddings.",
            )
        if lab.agent.model is None:
            html = html.replace(
                '<option value="local-model">Local model / opt-in</option>',
                '<option value="local-model" disabled>Local model unavailable</option>',
            )
        return html

    @app.get("/health")
    def health():
        return {
            "status": "ready",
            "corpus_revision": lab.corpus.revision,
            "model_configured": lab.agent.model is not None,
            "model_connectivity": "not_probed",
        }

    @app.post("/api/search")
    def search(request: Request):
        return lab.search(request)

    @app.get("/app.js")
    def script():
        return PlainTextResponse(
            (Path(__file__).parent / "static/app.js").read_text(encoding="utf-8"),
            media_type="application/javascript",
        )

    @app.get("/style.css")
    def style():
        return PlainTextResponse(
            (Path(__file__).parent / "static/style.css").read_text(encoding="utf-8"),
            media_type="text/css",
        )

    @app.post("/api/ask")
    def ask(request: Request):
        return lab.ask(request)

    @app.post("/api/review/{thread}")
    def review(thread: str, request: Review):
        return lab.approve(thread, request)

    @app.post("/api/export/{thread}")
    def export(thread: str):
        return lab.export(thread)

    @app.get("/api/documents/{document_id}")
    def document(document_id: str):
        if len(document_id) > 80:
            raise HTTPException(404)
        return lab.corpus.document(document_id)

    if credentials:

        @app.get("/filings.js")
        def filing_script():
            return PlainTextResponse(
                (Path(__file__).parent / "static/filings.js").read_text(encoding="utf-8"),
                media_type="application/javascript",
            )

        @app.get("/api/notes/{note_id}")
        def history(note_id: str = PathParam(pattern=r"^note-[a-z0-9_-]{1,75}$")):
            return {"versions": versions(lab.corpus, note_id)}

        @app.put("/api/notes/{note_id}")
        def ingest(note: Note, note_id: str = PathParam(pattern=r"^note-[a-z0-9_-]{1,75}$")):
            return publish(lab, note_id, note)

    return app
