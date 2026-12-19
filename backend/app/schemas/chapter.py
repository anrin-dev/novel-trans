from pydantic import BaseModel, Field


class ChapterCreate(BaseModel):
    title: str = Field(..., min_length=1, description="Tiêu đề chương")
    text: str = Field(..., min_length=1, description="Nội dung chương")


class ChapterResponse(BaseModel):
    id: int
    title: str
    text: str
