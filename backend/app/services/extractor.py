import csv
import io
import re
from datetime import date, datetime
from pathlib import Path
from typing import Optional, Tuple

from docx import Document as DocxDocument
from pptx import Presentation
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown", ".csv", ".pptx"}


class ExtractionError(Exception):
    pass


def clean_extracted_text(raw: str) -> str:
    text = raw.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    # Collapse trailing spaces on lines and >2 consecutive newlines
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def infer_document_date(text: str) -> Optional[date]:
    """Extract an explicit date from the header of a document if present. Never invents dates."""
    head = text[:1500]
    # ISO YYYY-MM-DD
    m_iso = re.search(r"\b(20\d{2}|19\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b", head)
    if m_iso:
        try:
            return date.fromisoformat(m_iso.group(0))
        except ValueError:
            pass

    # Month DD, YYYY
    months = (
        "January|February|March|April|May|June|July|August|September|October|November|December|"
        "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
    )
    m_named = re.search(rf"\b({months})\s+(\d{{1,2}}),?\s+(20\d{{2}}|19\d{{2}})\b", head, re.IGNORECASE)
    if m_named:
        month_str, day_str, year_str = m_named.group(1), m_named.group(2), m_named.group(3)
        for fmt in ("%B %d %Y", "%b %d %Y"):
            try:
                norm_month = "Sep" if month_str.lower() == "sept" else month_str
                return datetime.strptime(f"{norm_month} {day_str} {year_str}", fmt).date()
            except ValueError:
                continue
    return None


def _extract_pdf(content: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise ExtractionError(f"Corrupted or unreadable PDF file: {exc}") from exc

    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ExtractionError("Encrypted PDF files are not supported without decryption") from exc

    pages: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        txt = txt.strip()
        if txt:
            pages.append(f"## Page {idx}\n{txt}")
    return "\n\n".join(pages)


def _extract_docx(content: bytes) -> str:
    try:
        doc = DocxDocument(io.BytesIO(content))
    except Exception as exc:
        raise ExtractionError(f"Corrupted or unreadable DOCX file: {exc}") from exc

    parts: list[str] = []
    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        style_name = (para.style.name if para.style else "") or ""
        lower_style = style_name.lower()
        if "heading 1" in lower_style or lower_style == "title":
            parts.append(f"# {txt}")
        elif "heading 2" in lower_style:
            parts.append(f"## {txt}")
        elif "heading 3" in lower_style or "heading" in lower_style:
            parts.append(f"### {txt}")
        else:
            parts.append(txt)

    for table in doc.tables:
        rows_txt: list[str] = []
        for row in table.rows:
            cells = [re.sub(r"\s+", " ", c.text).strip() for c in row.cells]
            if any(cells):
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            parts.append("## Table\n" + "\n".join(rows_txt))

    return "\n\n".join(parts)


def _extract_pptx(content: bytes) -> str:
    try:
        prs = Presentation(io.BytesIO(content))
    except Exception as exc:
        raise ExtractionError(f"Corrupted or unreadable PPTX file: {exc}") from exc

    slides_out: list[str] = []
    for idx, slide in enumerate(prs.slides, start=1):
        title_txt = ""
        if slide.shapes.title and slide.shapes.title.text:
            title_txt = slide.shapes.title.text.strip()
        header = f"## Slide {idx}: {title_txt}" if title_txt else f"## Slide {idx}"
        body_lines: list[str] = []
        for shape in slide.shapes:
            if shape == slide.shapes.title:
                continue
            if getattr(shape, "has_text_frame", False) and shape.text_frame:
                for p in shape.text_frame.paragraphs:
                    t = p.text.strip()
                    if t:
                        body_lines.append(t)
            elif getattr(shape, "has_table", False) and shape.table:
                for row in shape.table.rows:
                    cells = [c.text.strip() for c in row.cells]
                    if any(cells):
                        body_lines.append(" | ".join(cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                body_lines.append(f"Speaker Notes: {notes}")
        if body_lines or title_txt:
            slides_out.append(header + ("\n" + "\n".join(body_lines) if body_lines else ""))
    return "\n\n".join(slides_out)


def _extract_csv(content: bytes) -> str:
    text = _decode_bytes(content)
    try:
        reader = list(csv.reader(io.StringIO(text)))
    except Exception as exc:
        raise ExtractionError(f"Invalid CSV file: {exc}") from exc
    if not reader:
        return ""
    headers = [h.strip() for h in reader[0]]
    lines: list[str] = []
    if len(reader) > 1 and any(headers):
        lines.append("# CSV Dataset")
        for row_idx, row in enumerate(reader[1:], start=1):
            if not any(cell.strip() for cell in row):
                continue
            pairs = []
            for i, cell in enumerate(row):
                col = headers[i] if i < len(headers) and headers[i] else f"Column {i + 1}"
                pairs.append(f"{col}: {cell.strip()}")
            lines.append(f"Row {row_idx}: " + "; ".join(pairs))
    else:
        for row in reader:
            if any(c.strip() for c in row):
                lines.append(" | ".join(c.strip() for c in row))
    return "\n".join(lines)


def _decode_bytes(content: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ExtractionError("Unable to decode text file encoding")


def extract_text_from_file(filename: str, content: bytes) -> Tuple[str, str, Optional[date]]:
    """
    Validate and extract clean text from supported organizational document formats.
    Returns (cleaned_text, file_type, inferred_date).
    """
    if not content or len(content.strip()) == 0:
        raise ExtractionError("Uploaded file is empty")

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(
            f"Unsupported file format '{ext or 'unknown'}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    if ext == ".pdf":
        raw = _extract_pdf(content)
        file_type = "PDF"
    elif ext == ".docx":
        raw = _extract_docx(content)
        file_type = "DOCX"
    elif ext == ".pptx":
        raw = _extract_pptx(content)
        file_type = "PPTX"
    elif ext == ".csv":
        raw = _extract_csv(content)
        file_type = "CSV"
    elif ext in (".md", ".markdown"):
        raw = _decode_bytes(content)
        file_type = "MARKDOWN"
    else:
        raw = _decode_bytes(content)
        file_type = "TXT"

    cleaned = clean_extracted_text(raw)
    if not cleaned:
        raise ExtractionError("No readable text content could be extracted from this file")

    inferred_date = infer_document_date(cleaned)
    return cleaned, file_type, inferred_date
