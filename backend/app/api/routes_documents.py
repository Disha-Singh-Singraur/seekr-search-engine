import csv
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.api.dependencies import get_engine
from app.core.engine import SearchEngine
from app.db.repository import DuplicateDocumentError
from app.models.document import (
    BulkIngestRequest,
    BulkIngestResponse,
    DocumentCreate,
    DocumentResponse,
    DocumentUpdate,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def ingest_document(
    payload: DocumentCreate,
    engine: SearchEngine = Depends(get_engine),
) -> DocumentResponse:
    try:
        doc = engine.ingest_document(
            title=payload.title,
            content=payload.content,
            metadata=payload.metadata,
            doc_id=payload.doc_id,
        )
    except DuplicateDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document with identical content or doc_id already exists",
        ) from exc

    return DocumentResponse(
        doc_id=doc.doc_id,
        title=doc.title,
        content=doc.content,
        metadata=doc.metadata,
        doc_length=doc.doc_length,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post("/bulk", response_model=BulkIngestResponse)
def bulk_ingest_json(
    payload: BulkIngestRequest,
    engine: SearchEngine = Depends(get_engine),
) -> BulkIngestResponse:
    docs = [d.model_dump() for d in payload.documents]
    counts = engine.ingest_bulk(docs)
    return BulkIngestResponse(
        ingested=counts["ingested"],
        duplicates=counts["duplicates"],
        failed=0,
    )


@router.post("/bulk/upload", response_model=BulkIngestResponse)
async def bulk_ingest_file(
    file: UploadFile = File(...),
    engine: SearchEngine = Depends(get_engine),
) -> BulkIngestResponse:
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=422, detail="File must be UTF-8 encoded") from exc

    filename = (file.filename or "").lower()
    valid_docs: list[dict[str, Any]] = []
    failed = 0

    if filename.endswith(".json"):
        try:
            data = json.loads(text)
            if not isinstance(data, list):
                raise ValueError("JSON root must be an array")
            for item in data:
                if isinstance(item, dict) and item.get("title") and item.get("content"):
                    valid_docs.append(
                        {
                            "title": str(item["title"]),
                            "content": str(item["content"]),
                            "metadata": item.get("metadata") if isinstance(item.get("metadata"), dict) else {},
                            "doc_id": item.get("doc_id"),
                        }
                    )
                else:
                    failed += 1
        except (json.JSONDecodeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"Invalid JSON payload: {exc}") from exc
    elif filename.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            title = (row.get("title") or "").strip()
            content = (row.get("content") or "").strip()
            if not title or not content:
                failed += 1
                continue
            meta = {
                k: v
                for k, v in row.items()
                if k not in ("title", "content", "doc_id") and v is not None and v != ""
            }
            valid_docs.append(
                {
                    "title": title,
                    "content": content,
                    "metadata": meta,
                    "doc_id": row.get("doc_id") or None,
                }
            )
    else:
        raise HTTPException(status_code=422, detail="Unsupported file type; upload .json or .csv")

    if not valid_docs:
        return BulkIngestResponse(ingested=0, duplicates=0, failed=failed)

    counts = engine.ingest_bulk(valid_docs)
    return BulkIngestResponse(
        ingested=counts["ingested"],
        duplicates=counts["duplicates"],
        failed=failed,
    )


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(
    doc_id: str,
    engine: SearchEngine = Depends(get_engine),
) -> DocumentResponse:
    doc = engine.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentResponse(
        doc_id=doc.doc_id,
        title=doc.title,
        content=doc.content,
        metadata=doc.metadata,
        doc_length=doc.doc_length,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.put("/{doc_id}", response_model=DocumentResponse)
def update_document(
    doc_id: str,
    payload: DocumentUpdate,
    engine: SearchEngine = Depends(get_engine),
) -> DocumentResponse:
    try:
        doc = engine.update_document(
            doc_id=doc_id,
            title=payload.title,
            content=payload.content,
            metadata=payload.metadata,
        )
    except DuplicateDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Updated content duplicates another document",
        ) from exc

    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentResponse(
        doc_id=doc.doc_id,
        title=doc.title,
        content=doc.content,
        metadata=doc.metadata,
        doc_length=doc.doc_length,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    doc_id: str,
    engine: SearchEngine = Depends(get_engine),
) -> Response:
    deleted = engine.delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
