from __future__ import annotations

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from app.db.database import get_db
from app.services.consistency import audit_library

router = APIRouter(prefix="/library", tags=["library"])


@router.get("/consistency")
def get_library_consistency(db: Annotated[sqlite3.Connection, Depends(get_db)]):
    return audit_library(db)
