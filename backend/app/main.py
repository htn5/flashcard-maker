import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.documents import router as documents_router
from app.api.vocabulary import router as vocabulary_router
from app.services.translation.local_translation_service import LocalTranslationService

logging.basicConfig(level=logging.INFO)

# Comma-separated list of allowed frontend origins.
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")


@asynccontextmanager
async def lifespan(app: FastAPI):
    translator = LocalTranslationService()
    translator.load()
    app.state.translator = translator
    yield

app = FastAPI(
    title="Vietnamese Vocabulary Builder",
    description="Convert Vietnamese vocabulary into Anki flashcards",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in CORS_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}

app.include_router(documents_router)
app.include_router(vocabulary_router)