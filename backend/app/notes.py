"""Everything between an uploaded note and a checked citation."""

import re

from sqlalchemy import select

from app.ai.base import Embedder
from app.config import get_settings
from app.db import SessionLocal
from app.models import Chunk, Note
from app.schemas import Source


def split_into_chunks(text: str, max_chars: int = 400) -> list[str]:
    """Keep paragraphs together, and start a new chunk at each heading."""
    pieces: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        paragraph = paragraph.strip()
        while len(paragraph) > max_chars:
            cut = paragraph.rfind(" ", 1, max_chars)
            cut = cut if cut > 0 else max_chars
            pieces.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        if paragraph:
            pieces.append(paragraph)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        too_long = len(current) + len(piece) + 2 > max_chars
        if current and (too_long or piece.startswith("#")):
            chunks.append(current)
            current = ""
        current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


def find_sources(question_vector: list[float], embedder: Embedder) -> list[Source]:
    distance = Chunk.embedding.cosine_distance(question_vector)
    query = (
        select(Chunk, Note.name, distance.label("distance"))
        .join(Note, Note.id == Chunk.note_id)
        .where(Chunk.embedding_model == embedder.model)
        .order_by(distance)
        .limit(get_settings().search_results)
    )
    with SessionLocal() as session:
        rows = session.execute(query).all()
    close_enough = [row for row in rows if 1 - row.distance >= embedder.min_similarity]
    return [
        Source(
            number=number,
            note_name=row.name,
            text=row.Chunk.text,
            similarity=round(1 - row.distance, 3),
        )
        for number, row in enumerate(close_enough, start=1)
    ]


def check_citations(answer: str, sources: list[Source]) -> tuple[str, list[int]]:
    """Remove citations to sources that do not exist. Return the clean answer and the real ones."""
    allowed = {source.number for source in sources}
    used: list[int] = []

    def check(match: re.Match[str]) -> str:
        real = [n for n in map(int, re.findall(r"\d+", match[0])) if n in allowed]
        used.extend(n for n in real if n not in used)
        return "".join(f"[{n}]" for n in real)

    clean = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", check, answer)
    return clean, used
