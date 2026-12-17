from typing import Any

from pydantic import BaseModel, Field


class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    doc_id: str | None = Field(default=None, max_length=128)


class DocumentUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentResponse(BaseModel):
    doc_id: str
    title: str
    content: str
    metadata: dict[str, Any]
    doc_length: int
    created_at: str
    updated_at: str


class BulkIngestRequest(BaseModel):
    documents: list[DocumentCreate] = Field(..., min_length=1)


class BulkIngestResponse(BaseModel):
    ingested: int
    duplicates: int
    failed: int = 0
