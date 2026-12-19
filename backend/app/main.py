from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.books import router as books_router
from app.api.chapters import router as chapters_router
from app.config import load_environment
from app.core.config import configured_model_id, cors_origins, inference_provider_name

load_environment()

app = FastAPI(title="Novel Translation Support System")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(chapters_router)
app.include_router(books_router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "provider": inference_provider_name(),
        "model": configured_model_id(),
    }
