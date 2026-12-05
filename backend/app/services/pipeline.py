from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import log_activity
from app.db.models import Document, DocumentChunk, Embedding
from app.db.session import SessionLocal
from app.services.chunker import chunk_text
from app.services.embeddings import embedding_service
from app.services.extractor import ExtractionError, extract_text_from_file
from app.services.intelligence import extract_document_intelligence, persist_document_intelligence
from app.services.storage import get_storage_backend


def process_document_sync(db: Session, doc: Document) -> Document:
    settings = get_settings()
    storage = get_storage_backend()

    doc.processing_status = "PROCESSING"
    doc.error_message = None
    db.commit()

    try:
        if not doc.extracted_text:
            raw_bytes = storage.read_file(doc.storage_path)
            cleaned_text, file_type, inferred_date = extract_text_from_file(doc.original_filename, raw_bytes)
            doc.extracted_text = cleaned_text
            doc.file_type = file_type
            if doc.document_date is None and inferred_date is not None:
                doc.document_date = inferred_date

        # Chunk text (~700 tokens, 100 overlap)
        chunks = chunk_text(
            doc.extracted_text,
            chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
            chunk_overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
        )
        if not chunks:
            raise ExtractionError("Document produced zero chunks after text cleaning")

        # Remove prior chunks/embeddings if reprocessing
        db.query(Embedding).filter(Embedding.document_id == doc.id).delete()
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        db.flush()

        # Generate embeddings
        chunk_texts = [
            f"{c.heading}\n{c.content}" if c.heading else c.content
            for c in chunks
        ]
        vectors, model_name = embedding_service.embed_texts(chunk_texts)

        for c, vec in zip(chunks, vectors):
            db_chunk = DocumentChunk(
                document_id=doc.id,
                organization_id=doc.organization_id,
                chunk_index=c.chunk_index,
                heading=c.heading,
                content=c.content,
                token_count=c.token_count,
                char_start=c.char_start,
                char_end=c.char_end,
            )
            db.add(db_chunk)
            db.flush()

            db_emb = Embedding(
                chunk_id=db_chunk.id,
                document_id=doc.id,
                organization_id=doc.organization_id,
                model_name=model_name,
                dimensions=len(vec),
                vector=vec,
            )
            db.add(db_emb)

        doc.chunk_count = len(chunks)

        # Extract meetings, decisions, budget/requirement updates, summary, topics
        intel = extract_document_intelligence(doc.title, doc.extracted_text, doc.document_date)
        persist_document_intelligence(db, doc, intel)

        doc.processing_status = "PROCESSED"
        doc.error_message = None
        db.commit()
        db.refresh(doc)

        log_activity(
            db=db,
            organization_id=doc.organization_id,
            user_id=doc.uploaded_by_id,
            action="DOCUMENT_PROCESSED",
            resource_type="document",
            resource_id=doc.id,
            details={"chunks": doc.chunk_count, "embedding_model": model_name},
        )
        return doc
    except Exception as exc:
        db.rollback()
        failed_doc = db.query(Document).filter(Document.id == doc.id).first()
        if failed_doc:
            failed_doc.processing_status = "FAILED"
            failed_doc.error_message = str(exc)[:1000]
            db.commit()
            db.refresh(failed_doc)
            return failed_doc
        raise


def process_document_background(document_id: str) -> None:
    """Background task entry point with dedicated SQLAlchemy session."""
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            process_document_sync(db, doc)
    finally:
        db.close()
