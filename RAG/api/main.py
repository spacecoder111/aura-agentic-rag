from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

RAG_DIR = Path(__file__).resolve().parents[1]
if str(RAG_DIR) not in sys.path:
    sys.path.insert(0, str(RAG_DIR))

from api.routes import auth, chat, conversations, documents, evals, system, workspaces
from core.config import (
    ALLOWED_ORIGINS,
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    FRONTEND_DIST_DIR,
    RATE_LIMIT_REQUESTS_PER_MINUTE,
)
from core.security import SlidingWindowRateLimiter

_limiter = SlidingWindowRateLimiter(max_requests=RATE_LIMIT_REQUESTS_PER_MINUTE, window_seconds=60)

app = FastAPI(
    title=f"{APP_NAME} — {APP_TAGLINE}",
    version=APP_VERSION,
    description="Production agentic RAG knowledge base with hybrid BM25+vector retrieval, per-page PDF & image OCR, knowledge map, and real workspace benchmarks.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc) or "Internal server error."})


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health":
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = _limiter.allow(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": f"Rate limit exceeded. Retry in {retry_after}s."},
                headers={"Retry-After": str(retry_after)},
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


app.include_router(system.router)
app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(conversations.router)
app.include_router(evals.router)

if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and FRONTEND_DIST_DIR.resolve() in candidate.parents
        ):
            return FileResponse(str(candidate))
        index_file = FRONTEND_DIST_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return JSONResponse(
            status_code=503,
            content={"detail": "Frontend build not found. Run 'npm run build' in frontend/."},
        )
