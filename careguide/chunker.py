"""Ingestion: read the knowledge base, split into retrievable chunks with citation metadata.

Chunking strategy: split on markdown `## ` headings so each chunk is a semantically whole
topic, then sub-split any oversized section on paragraph boundaries with a small overlap so a
fact spanning a boundary is not lost. Every chunk keeps its document title, source ID, category
and heading, which is what makes a citation possible in the final answer.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import config


@dataclass
class Chunk:
    chunk_id: str
    text: str          # shown to the LLM — carries the document title for context
    index_text: str    # what the retriever indexes — no document title (see note below)
    doc_title: str
    heading: str
    source_id: str
    category: str
    owner: str
    last_reviewed: str
    file_name: str

    def citation(self) -> str:
        return f"{self.doc_title} — {self.heading} ({self.source_id})"

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_title": self.doc_title,
            "heading": self.heading,
            "source_id": self.source_id,
            "category": self.category,
            "owner": self.owner,
            "last_reviewed": self.last_reviewed,
            "citation": self.citation(),
            "text": self.text,
        }


@dataclass
class Document:
    title: str
    meta: dict[str, str] = field(default_factory=dict)
    body: str = ""
    file_name: str = ""


def parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """Split a leading `---` YAML-ish frontmatter block from the body. Flat key: value only."""
    if not raw.startswith("---"):
        return {}, raw
    end = raw.find("\n---", 3)
    if end == -1:
        return {}, raw
    block = raw[3:end]
    body = raw[end + 4 :]
    meta: dict[str, str] = {}
    for line in block.splitlines():
        if ":" in line and not line.startswith(" "):
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta, body


def _split_long_section(text: str, target: int, overlap: int) -> list[str]:
    """Split an oversized section on paragraph boundaries, carrying a little overlap forward."""
    if len(text) <= target:
        return [text]
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    parts: list[str] = []
    current = ""
    for para in paragraphs:
        if current and len(current) + len(para) + 2 > target:
            parts.append(current.strip())
            tail = current[-overlap:] if overlap else ""
            # resume from a clean line break so we don't start mid-sentence
            cut = tail.find("\n")
            current = (tail[cut + 1 :] if cut != -1 else "") + "\n\n" + para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current.strip():
        parts.append(current.strip())
    return parts


def chunk_document(doc: Document) -> list[Chunk]:
    """Split one document into chunks, one per `## ` section (sub-split when long)."""
    lines = doc.body.splitlines()
    sections: list[tuple[str, list[str]]] = []
    heading = "Overview"
    buffer: list[str] = []

    for line in lines:
        if line.startswith("## "):
            if any(l.strip() for l in buffer):
                sections.append((heading, buffer))
            heading = line[3:].strip()
            buffer = []
        elif line.startswith("# "):
            # document H1 — title already comes from frontmatter
            continue
        else:
            buffer.append(line)
    if any(l.strip() for l in buffer):
        sections.append((heading, buffer))

    chunks: list[Chunk] = []
    for heading, body_lines in sections:
        section_text = "\n".join(body_lines).strip()
        if not section_text:
            continue
        for part in _split_long_section(
            section_text, config.CHUNK_TARGET_CHARS, config.CHUNK_OVERLAP_CHARS
        ):
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.meta.get('source_id', doc.file_name)}#{len(chunks):03d}",
                    # The LLM sees the document title so it can attribute the passage.
                    text=f"{doc.title} — {heading}\n\n{part}",
                    # The retriever must NOT: the title repeats in every chunk of a document,
                    # so indexing it makes all of that document's chunks match the title's
                    # words equally and destroys discrimination *within* the document.
                    index_text=f"{heading}\n\n{part}",
                    doc_title=doc.title,
                    heading=heading,
                    source_id=doc.meta.get("source_id", "UNKNOWN"),
                    category=doc.meta.get("category", "General"),
                    owner=doc.meta.get("owner", "CareConnect Health"),
                    last_reviewed=doc.meta.get("last_reviewed", "unknown"),
                    file_name=doc.file_name,
                )
            )
    return chunks


def load_knowledge_base(directory: Path | None = None) -> list[Chunk]:
    """Read every markdown file in the knowledge base and return all chunks."""
    directory = directory or config.KNOWLEDGE_BASE_DIR
    all_chunks: list[Chunk] = []
    for path in sorted(directory.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        doc = Document(
            title=meta.get("title", path.stem.replace("_", " ").title()),
            meta=meta,
            body=body,
            file_name=path.name,
        )
        all_chunks.extend(chunk_document(doc))
    return all_chunks
