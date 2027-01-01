from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.books import router as books_router
from app.api.chapters import router as chapters_router
from app.api.deps import require_session
from app.api.library import router as library_router
from app.config import load_environment
from app.core.config import configured_model_id, cors_origins, inference_provider_name

load_environment()

app = FastAPI(title="TransWeave — Novel Translation Support System")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(auth_router)
app.include_router(chapters_router, dependencies=[Depends(require_session)])
app.include_router(books_router, dependencies=[Depends(require_session)])
app.include_router(library_router, dependencies=[Depends(require_session)])


@app.get("/health")
def health():
    return {
        "status": "ok",
        "provider": inference_provider_name(),
        "model": configured_model_id(),
    }
