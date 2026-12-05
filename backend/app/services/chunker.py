import re
from dataclasses import dataclass
from typing import List, Optional


_ENCODER = None
_ENCODER_CHECKED = False


def count_tokens(text: str) -> int:
    global _ENCODER, _ENCODER_CHECKED
    if not _ENCODER_CHECKED:
        _ENCODER_CHECKED = True
        try:
            import tiktoken

            _ENCODER = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _ENCODER = None

    if _ENCODER is not None:
        try:
            return len(_ENCODER.encode(text))
        except Exception:
            pass
    # Deterministic fallback (~1.3 tokens per word)
    words = re.findall(r"\S+", text)
    return max(1, int(len(words) * 1.3)) if words else 0


@dataclass
class TextChunk:
    chunk_index: int
    heading: Optional[str]
    content: str
    token_count: int
    char_start: int
    char_end: int


_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")


def _split_into_sections(text: str) -> List[tuple[Optional[str], str]]:
    """Split text into (heading, section_body) pairs while preserving paragraph structure."""
    lines = text.split("\n")
    sections: List[tuple[Optional[str], List[str]]] = []
    current_heading: Optional[str] = None
    current_lines: List[str] = []

    for line in lines:
        m = _HEADING_RE.match(line.strip())
        if m:
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_heading, [body]))
                current_lines = []
            current_heading = m.group(2).strip()[:240]
            current_lines.append(line)
        else:
            current_lines.append(line)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_heading, [body]))

    if not sections:
        return [(None, text)]
    return [(h, "\n".join(b)) for h, b in sections]


def _split_oversized_paragraph(para: str, max_tokens: int, overlap_tokens: int) -> List[str]:
    sentences = re.split(r"(?<=[.!?])\s+", para)
    pieces: List[str] = []
    current: List[str] = []
    cur_tokens = 0

    for sent in sentences:
        sent_tokens = count_tokens(sent)
        if sent_tokens > max_tokens:
            # Word-level split as last resort
            words = sent.split()
            step = max(50, int(max_tokens / 1.3))
            ov = max(10, int(overlap_tokens / 1.3))
            i = 0
            while i < len(words):
                seg = " ".join(words[i : i + step])
                pieces.append(seg)
                if i + step >= len(words):
                    break
                i += max(1, step - ov)
            continue

        if cur_tokens + sent_tokens > max_tokens and current:
            pieces.append(" ".join(current))
            # Retain tail overlap
            overlap_buf: List[str] = []
            ov_count = 0
            for prev in reversed(current):
                pt = count_tokens(prev)
                if ov_count + pt <= overlap_tokens:
                    overlap_buf.insert(0, prev)
                    ov_count += pt
                else:
                    break
            current = overlap_buf
            cur_tokens = ov_count

        current.append(sent)
        cur_tokens += sent_tokens

    if current:
        pieces.append(" ".join(current))
    return pieces


def chunk_text(
    text: str,
    chunk_size_tokens: int = 700,
    chunk_overlap_tokens: int = 100,
) -> List[TextChunk]:
    """
    Heading-aware text chunker with configurable token target (~700) and overlap (~100).
    """
    if not text or not text.strip():
        return []

    chunk_size_tokens = max(120, chunk_size_tokens)
    chunk_overlap_tokens = max(0, min(chunk_overlap_tokens, chunk_size_tokens // 2))

    sections = _split_into_sections(text)
    paragraphs_with_heading: List[tuple[Optional[str], str]] = []
    for heading, body in sections:
        paras = [p.strip() for p in re.split(r"\n{2,}", body) if p.strip()]
        for p in paras:
            if count_tokens(p) > chunk_size_tokens:
                for sub in _split_oversized_paragraph(p, chunk_size_tokens, chunk_overlap_tokens):
                    paragraphs_with_heading.append((heading, sub))
            else:
                paragraphs_with_heading.append((heading, p))

    chunks: List[TextChunk] = []
    buf: List[tuple[Optional[str], str]] = []
    buf_tokens = 0
    cursor = 0

    def _flush(items: List[tuple[Optional[str], str]], idx: int) -> TextChunk:
        nonlocal cursor
        content = "\n\n".join(p for _, p in items)
        heading = next((h for h, _ in items if h), None)
        pos = text.find(items[0][1][:40], cursor)
        char_start = pos if pos >= 0 else cursor
        char_end = char_start + len(content)
        cursor = max(cursor, char_start)
        return TextChunk(
            chunk_index=idx,
            heading=heading,
            content=content,
            token_count=count_tokens(content),
            char_start=char_start,
            char_end=char_end,
        )

    for heading, para in paragraphs_with_heading:
        ptokens = count_tokens(para)
        if buf and buf_tokens + ptokens > chunk_size_tokens:
            chunks.append(_flush(buf, len(chunks)))
            # Build overlap tail
            overlap_items: List[tuple[Optional[str], str]] = []
            ov_tokens = 0
            for prev_h, prev_p in reversed(buf):
                t = count_tokens(prev_p)
                if ov_tokens + t <= chunk_overlap_tokens:
                    overlap_items.insert(0, (prev_h, prev_p))
                    ov_tokens += t
                else:
                    break
            buf = overlap_items
            buf_tokens = ov_tokens

        buf.append((heading, para))
        buf_tokens += ptokens

    if buf:
        chunks.append(_flush(buf, len(chunks)))

    return chunks
