"""CareGuide AI orchestration — the full RAG pipeline.

    patient question
        -> 1. TRIAGE      deterministic safety classification (guardrails.py)
        -> 2. RETRIEVE    hybrid BM25 + TF-IDF vector search over the knowledge base
        -> 3. AUGMENT     assemble a grounded context block with citation headers
        -> 4. GENERATE    Groq LLM, constrained by the system prompt
        -> 5. GOVERN      attach citations, escalation banners, and an audit trail

Steps 1 and 5 are the parts a hospital compliance office cares about: the model sits in the
middle of the pipeline, not at either end.
"""

import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from . import config, guardrails, llm, prompts
from .chunker import load_knowledge_base
from .guardrails import Risk
from .retriever import RetrievalResult, VectorIndex


@dataclass
class Answer:
    text: str
    risk: str
    escalated: bool
    sources: list[dict[str, Any]] = field(default_factory=list)
    audit: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# A "Sources" heading at the start of a line, plus everything after it.
# Some models typeset phone numbers with non-breaking punctuation: "(615) 555‑0140" uses
# U+2011 and U+202F rather than a hyphen and a space. It looks identical on screen but does not
# survive a copy-paste into a phone dialer — and in this product the phone number *is* the
# escalation path to a human. Only these two are folded; en dashes and curly quotes are left
# alone, since those are genuinely better typography and carry no such risk.
_UNDIALABLE = {0x2011: "-", 0x2010: "-", 0x202F: " ", 0x00A0: " "}


def _normalize_punctuation(text: str) -> str:
    return text.translate(_UNDIALABLE)


_TRAILING_SOURCES = re.compile(
    r"\n+[*_\s]*sources?\b[*_\s]*:?[*_\s]*\n?.*\Z", re.IGNORECASE | re.DOTALL
)
MIN_ANSWER_CHARS = 80


def _strip_model_citations(text: str) -> str:
    """Remove the model's own trailing "Sources:" block.

    The prompt asks for it so the model has to think about attribution, but the UI renders
    citations from the retrieval record instead — that is the auditable version, since it
    reflects what was actually put in front of the model rather than what it recalls using.
    Left in, the two lists sit on top of each other.
    """
    stripped = _TRAILING_SOURCES.sub("", text).rstrip()
    # If stripping would leave nothing meaningful, the word "Sources" was part of the answer
    # rather than a citation footer — keep the original.
    return stripped if len(stripped) >= MIN_ANSWER_CHARS else text.rstrip()


def _format_context(results: list[RetrievalResult]) -> str:
    """Render retrieved chunks with citation headers the model can quote back."""
    blocks = []
    for i, result in enumerate(results, start=1):
        chunk = result.chunk
        blocks.append(
            f"[Excerpt {i}]\n"
            f"Document: {chunk.doc_title}\n"
            f"Section: {chunk.heading}\n"
            f"Source ID: {chunk.source_id} | Category: {chunk.category} "
            f"| Last reviewed: {chunk.last_reviewed}\n"
            f"---\n{chunk.text}"
        )
    return "\n\n".join(blocks)


class CareGuideEngine:
    """Loads the knowledge base once, then answers questions against it."""

    def __init__(self) -> None:
        started = time.perf_counter()
        self.chunks = load_knowledge_base()
        self.index = VectorIndex(self.chunks)
        self.index_build_ms = round((time.perf_counter() - started) * 1000, 1)

    # -- introspection used by the UI's "how it works" panel ----------------------------------
    @property
    def stats(self) -> dict[str, Any]:
        return {
            **self.index.stats,
            "index_build_ms": self.index_build_ms,
            "model": config.GROQ_MODEL,
            "retrieval": "Hybrid BM25 (0.55) + TF-IDF cosine (0.45)",
            "top_k": config.TOP_K,
        }

    def answer(self, question: str, *, top_k: int | None = None) -> Answer:
        top_k = top_k or config.TOP_K
        started = time.perf_counter()
        audit: dict[str, Any] = {"question_chars": len(question)}

        # --- 1. TRIAGE ------------------------------------------------------------------------
        verdict = guardrails.triage(question)
        audit["risk"] = verdict.risk.value
        audit["triage_reasons"] = verdict.reasons
        audit["phi_redacted"] = verdict.phi_found

        if verdict.blocks_llm:
            # Emergency: never reaches the model. Fixed, reviewed clinical-safety response.
            audit["llm_called"] = False
            audit["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
            return Answer(
                text=guardrails.EMERGENCY_RESPONSE,
                risk=verdict.risk.value,
                escalated=True,
                sources=[],
                audit=audit,
            )

        query = verdict.sanitized_query or question

        # --- 2. RETRIEVE ----------------------------------------------------------------------
        results = self.index.search(query, top_k=top_k)
        relevant = [r for r in results if r.score >= config.MIN_RELEVANCE]
        audit["chunks_retrieved"] = len(results)
        audit["chunks_above_threshold"] = len(relevant)
        audit["top_score"] = results[0].score if results else 0.0

        escalate = verdict.risk is Risk.CLINICAL_ADVICE

        if not relevant:
            # Nothing relevant in approved materials — refuse honestly rather than improvise.
            audit["llm_called"] = False
            audit["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
            text = prompts.NO_CONTEXT_FALLBACK
            if escalate:
                text += "\n\n" + guardrails.CLINICAL_ESCALATION_NOTE
            return Answer(text=text, risk=verdict.risk.value, escalated=escalate, sources=[], audit=audit)

        # --- 3. AUGMENT -----------------------------------------------------------------------
        context_block = _format_context(relevant)
        user_prompt = prompts.build_user_prompt(query, context_block, escalate)
        audit["context_chars"] = len(context_block)

        # --- 4. GENERATE ----------------------------------------------------------------------
        try:
            text = _normalize_punctuation(
                _strip_model_citations(llm.complete(prompts.SYSTEM_PROMPT, user_prompt))
            )
            audit["llm_called"] = True
        except llm.LLMError as exc:
            # Graceful degradation: the retrieval half still works without the model, so show
            # the patient the source material rather than an error page.
            audit["llm_called"] = False
            audit["llm_error"] = str(exc)
            text = (
                "I'm having trouble reaching my language service right now, so I can't write a "
                "summary. Here is the approved CareConnect material that matches your question:\n\n"
                + "\n\n".join(
                    f"**{r.chunk.doc_title} — {r.chunk.heading}**\n\n{r.chunk.text.split(chr(10) + chr(10), 1)[-1]}"
                    for r in relevant[:2]
                )
                + f"\n\n_(Technical detail: {exc})_"
            )

        # --- 5. GOVERN ------------------------------------------------------------------------
        if escalate:
            text += "\n\n" + guardrails.CLINICAL_ESCALATION_NOTE

        if verdict.phi_found:
            text += (
                "\n\n---\n**A note on your privacy:** it looks like you included personal "
                f"identifiers ({', '.join(verdict.phi_found)}) in your message. I removed them and "
                "never store them. Please don't share identifiers like these with a general "
                "assistant — I can't look up your record anyway. Use the secure CareConnect "
                "Patient Portal, or call (615) 555-0100, for anything specific to your account."
            )

        audit["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)

        return Answer(
            text=text,
            risk=verdict.risk.value,
            escalated=escalate,
            sources=[
                {
                    "citation": r.chunk.citation(),
                    "doc_title": r.chunk.doc_title,
                    "heading": r.chunk.heading,
                    "source_id": r.chunk.source_id,
                    "category": r.chunk.category,
                    "last_reviewed": r.chunk.last_reviewed,
                    "score": r.score,
                    "excerpt": r.chunk.text[:260].replace("\n", " ") + "…",
                }
                for r in relevant
            ],
            audit=audit,
        )
