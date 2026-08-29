from typing import Optional
from pydantic import BaseModel, Field


class ReviewActionRequest(BaseModel):
    suggestion_id: int
    reviewer: Optional[str] = "anonymous"
    note: Optional[str] = Field(default=None, max_length=500)


class SuggestionOut(BaseModel):
    id: int
    post_id: str
    file_path: Optional[str] = None
    subject: Optional[str] = None
    similarity_score: Optional[float] = None
    guard_triggered: bool
    guard_reason: Optional[str] = None
    status: str  # pending | approved | rejected | no_match
    reviewer: Optional[str] = None
    review_note: Optional[str] = None
    created_at: str
    reviewed_at: Optional[str] = None
