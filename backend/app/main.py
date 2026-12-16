from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routes import upload, question, comparison, papers, chats, visual_search

production = settings.app_env.lower() in {"production", "prod"}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    upload.load_library()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url=None if production else "/docs",
    redoc_url=None if production else "/redoc",
    openapi_url=None if production else "/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.cors_origins.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

app.include_router(upload.router)
app.include_router(question.router)
app.include_router(comparison.router)
app.include_router(papers.router)
app.include_router(chats.router)
app.include_router(visual_search.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.app_name}
