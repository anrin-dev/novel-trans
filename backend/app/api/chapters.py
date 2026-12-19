import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.db.database import get_db
from app.schemas.chapter import ChapterCreate, ChapterResponse

router = APIRouter(tags=["chapters"])


@router.post("/chapters", response_model=ChapterResponse, status_code=status.HTTP_201_CREATED)
def create_chapter(
    payload: ChapterCreate,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
):
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO chapters (title, text) VALUES (?, ?)",
        (payload.title, payload.text),
    )
    db.commit()
    chapter_id = cursor.lastrowid
    return ChapterResponse(id=chapter_id, title=payload.title, text=payload.text)
