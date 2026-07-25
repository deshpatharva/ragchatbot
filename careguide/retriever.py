"""Hybrid retriever: BM25 lexical ranking + TF-IDF vector cosine similarity.

Why this design rather than a neural embedding model:

* It is *fast and local* — the index builds in milliseconds, needs no model download, no GPU,
  and no network call, so retrieval keeps working even if the internet drops mid-demo.
* Patient-navigation queries are dominated by high-signal domain terms ("MRI", "contrast",
  "visiting hours", "prior authorization"). Lexical matching is strong exactly here, where a
  small general-purpose embedding model often blurs distinctions between near-synonyms.

TF-IDF vectors are real vectors and cosine similarity is real vector search; the vectors are
lexical rather than neural. `VectorIndex` is deliberately a narrow interface so a neural
embedding backend can be dropped in later without touching the rest of the system.
"""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .chunker import Chunk

# Words too common to carry retrieval signal.
STOPWORDS = {
    "a", "about", "after", "all", "also", "am", "an", "and", "any", "are", "as", "at", "be",
    "because", "been", "before", "being", "but", "by", "can", "could", "did", "do", "does",
    "doing", "done", "for", "from", "get", "getting", "had", "has", "have", "having", "he",
    "her", "here", "hers", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its",
    "just", "may", "me", "might", "mine", "more", "most", "much", "must", "my", "need", "no",
    "not", "of", "on", "one", "only", "or", "other", "our", "out", "over", "own", "please",
    "said", "same", "she", "should", "so", "some", "such", "than", "that", "the", "their",
    "them", "then", "there", "these", "they", "this", "those", "through", "to", "too", "up",
    "us", "very", "was", "we", "were", "what", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "would", "you", "your", "yours",
}

# Query expansion: patients rarely use the vocabulary the source documents use.
# Each key, when present in a query, adds its expansion terms to the search.
SYNONYMS = {
    "scan": ["imaging", "mri", "ct", "radiology"],
    "mri": ["magnetic", "resonance", "imaging", "radiology", "scanner"],
    "ct": ["computed", "tomography", "imaging", "radiology"],
    "xray": ["x", "ray", "imaging", "radiology"],
    "sonogram": ["ultrasound", "imaging"],
    "nervous": ["anxiety", "anxious", "claustrophobia", "worried", "scared", "afraid"],
    "anxious": ["anxiety", "nervous", "claustrophobia", "worried"],
    "scared": ["anxiety", "nervous", "worried", "afraid"],
    "worried": ["anxiety", "nervous", "concerned"],
    "claustrophobic": ["claustrophobia", "anxiety", "enclosed", "nervous"],
    "where": ["location", "directions", "entrance", "floor", "level", "suite", "wayfinding"],
    "go": ["location", "directions", "entrance", "arrive"],
    "find": ["location", "directions", "wayfinding"],
    "park": ["parking", "garage", "valet"],
    "parking": ["garage", "valet", "visitor"],
    "prepare": ["preparation", "instructions", "before", "prep"],
    "prep": ["preparation", "instructions"],
    "eat": ["fasting", "food", "drink", "npo", "nothing"],
    "drink": ["fasting", "water", "fluids"],
    "fast": ["fasting", "eat", "drink", "food"],
    "cost": ["billing", "price", "charge", "estimate", "payment", "financial"],
    "pay": ["payment", "billing", "financial", "copayment"],
    "bill": ["billing", "statement", "charge", "payment"],
    "insurance": ["coverage", "plan", "authorization", "deductible", "copayment"],
    "cover": ["coverage", "insurance", "benefits"],
    "afford": ["financial", "assistance", "charity", "payment", "plan"],
    "visit": ["visitor", "visiting", "hours", "guest"],
    "visitors": ["visitor", "visiting", "hours", "guest"],
    "kids": ["children", "child", "pediatric"],
    "child": ["children", "pediatric", "kids"],
    "results": ["result", "report", "portal", "radiologist"],
    "appointment": ["appointments", "scheduling", "schedule", "visit"],
    "cancel": ["cancellation", "reschedule", "show", "policy"],
    "reschedule": ["cancel", "scheduling", "change"],
    # patients say "I keep missing appointments"; the policy is filed under "No-Show"
    "missing": ["show", "missed", "policy", "attend", "cancel"],
    "missed": ["show", "policy", "attend", "cancel"],
    "miss": ["show", "missed", "policy", "attend"],
    "skip": ["show", "missed", "cancel"],
    # patients say "cafeteria"; the campus directory says "Main Café"
    "cafeteria": ["cafe", "food", "dining", "amenities", "lounge"],
    "lunch": ["cafe", "food", "dining", "amenities"],
    "coffee": ["cafe", "kiosk", "amenities"],
    "wifi": ["amenities", "guest", "internet"],
    "chapel": ["amenities", "meditation", "chaplain"],
    "remind": ["reminder", "reminders", "notification"],
    "video": ["telehealth", "virtual", "online"],
    "virtual": ["telehealth", "video", "online"],
    "telehealth": ["video", "virtual", "portal"],
    "translator": ["interpreter", "interpretation", "language"],
    "interpreter": ["interpretation", "language", "translation"],
    "wheelchair": ["accessibility", "accessible", "disability"],
    "privacy": ["hipaa", "confidential", "confidentiality", "protected"],
    "records": ["record", "medical", "information", "health"],
    "medication": ["medications", "prescription", "medicine", "drug"],
    "medicine": ["medication", "prescription", "drug"],
    "refill": ["prescription", "medication", "pharmacy"],
    "food": ["nutrition", "eat", "meal", "fasting"],
    "help": ["assistance", "support", "resources"],
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# "my 8-year-old", "a 3 yr old" — patients state an age where the policy states a category.
_AGE_RE = re.compile(r"\b(\d{1,2})[\s-]*(?:year|yr)s?[\s-]*old\b")

# Terms a stated child's age should reach. Full weight: this is a direct translation of what
# the patient said, not a synonym guess.
CHILD_TERMS = ["child", "children", "age", "under", "pediatric", "supervised", "adult"]
ADULT_TERMS = ["adult", "age", "visitor"]


def fold(text: str) -> str:
    """Strip accents so 'Café' indexes as 'cafe'. Without this the tokenizer truncates it
    to 'caf' and no patient query can ever reach it."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def stem(word: str) -> str:
    """Very light suffix stripping — enough to match appointment/appointments, scan/scanning."""
    for suffix in ("ings", "ing", "ies", "ied", "es", "ed", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            if suffix == "ies":
                return word[: -len(suffix)] + "y"
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN_RE.findall(fold(text)) if t not in STOPWORDS and len(t) > 1]


# An expanded term is our guess; a term the patient typed is evidence. Weighting them
# equally lets a broad expansion ("where" -> location, entrance, floor, level, suite,
# directions, wayfinding) outvote the one word that actually identifies the topic.
EXPANSION_WEIGHT = 0.35


def expand_query(query: str, vocab: dict[str, int] | set[str] | None = None) -> dict[str, float]:
    """Tokenize a query into {token: weight}, adding domain synonyms.

    Synonyms bridge patient vocabulary to document vocabulary ("scan" -> "imaging"), but they
    normally carry less weight than what the patient actually wrote.

    The exception: when the patient's own word does not appear anywhere in the corpus, its
    synonyms are the *only* route to the documents, so they inherit full weight. A patient
    asking about the "cafeteria" — a word the directory never uses, since it says "Main Café" —
    would otherwise be outvoted by the generic words in their own sentence.
    """
    folded = fold(query)
    raw = [t for t in _TOKEN_RE.findall(folded) if len(t) > 1]
    weights: dict[str, float] = {}

    for token in raw:
        if token not in STOPWORDS:
            weights[stem(token)] = 1.0

    # A stated age is the patient's way of naming a category the documents state as a rule.
    # "Can I bring my 8-year-old?" shares no words at all with "Visitors Under Age 12", and
    # the bare digit is dropped by the tokenizer, so nothing bridges the two without this.
    for match in _AGE_RE.finditer(folded):
        terms = CHILD_TERMS if int(match.group(1)) < 18 else ADULT_TERMS
        for term in terms:
            key = stem(term)
            weights[key] = max(weights.get(key, 0.0), 1.0)

    for word in raw:
        expansions = SYNONYMS.get(word)
        if not expansions:
            continue
        # A stopword is never in the vocabulary, so it would always look "unmatchable".
        # Promoting its expansions is exactly wrong: the seven generic location words behind
        # "where" would then outweigh the one word that names the topic.
        unmatchable = (
            vocab is not None and word not in STOPWORDS and stem(word) not in vocab
        )
        weight = 1.0 if unmatchable else EXPANSION_WEIGHT
        for extra in expansions:
            key = stem(extra)
            # never let an expansion downgrade a term the patient typed
            weights[key] = max(weights.get(key, 0.0), weight)

    return weights


@dataclass
class RetrievalResult:
    chunk: Chunk
    score: float
    bm25: float
    cosine: float


class VectorIndex:
    """In-memory hybrid index over the knowledge base chunks."""

    K1 = 1.5             # BM25 term-frequency saturation
    B = 0.75             # BM25 length normalisation
    BM25_WEIGHT = 0.55
    COSINE_WEIGHT = 0.45
    HEADING_BOOST = 1.0   # a heading fully covered by the query doubles that chunk's score
    CEILING_TERMS = 8     # query terms counted when normalising BM25 (see _bm25_ceiling)
    MAX_PER_SECTION = 1   # a second chunk of the same section adds little
    MAX_PER_DOCUMENT = 4  # stop one document from consuming the whole context budget

    def __init__(self, chunks: list[Chunk]):
        if not chunks:
            raise ValueError("Cannot build an index over an empty knowledge base.")
        self.chunks = chunks
        self._build()

    def _build(self) -> None:
        self.doc_tokens = [tokenize(c.index_text) for c in self.chunks]
        self.doc_lengths = np.array([len(t) or 1 for t in self.doc_tokens], dtype=np.float64)
        self.avg_doc_length = float(self.doc_lengths.mean())

        vocab: dict[str, int] = {}
        for tokens in self.doc_tokens:
            for token in tokens:
                if token not in vocab:
                    vocab[token] = len(vocab)
        self.vocab = vocab

        n_docs, n_terms = len(self.chunks), len(vocab)
        counts = np.zeros((n_docs, n_terms), dtype=np.float64)
        for i, tokens in enumerate(self.doc_tokens):
            for token, count in Counter(tokens).items():
                counts[i, vocab[token]] = count
        self.counts = counts

        # Document frequency -> IDF, shared by both scorers.
        doc_freq = (counts > 0).sum(axis=0).astype(np.float64)
        self.doc_freq = doc_freq
        self.bm25_idf = np.log(1.0 + (n_docs - doc_freq + 0.5) / (doc_freq + 0.5))
        self.tfidf_idf = np.log((1.0 + n_docs) / (1.0 + doc_freq)) + 1.0

        # IDF we assign to a query term the knowledge base has never seen. It scores nothing
        # but still counts against the query's achievable total, so an off-topic question is
        # penalised for the words we could not match.
        self.oov_idf = float(np.log(1.0 + (n_docs + 0.5) / 0.5))

        # Heading-coverage matrix. Each heading term holds 1/(number of heading terms), so
        # `heading_matrix @ query_weights` yields the fraction of the *heading* the query
        # covers. A heading whose words the query almost entirely accounts for is very likely
        # the right section.
        #
        # This is measured without IDF on purpose. In a corpus that is entirely about one
        # hospital, the words naming a topic — "visit", "hour", "appointment" — appear
        # everywhere and IDF drives them toward zero, which is precisely backwards: those are
        # the words a patient uses to say what they want. A rare token like "old", picked up
        # incidentally from "8-year-old", would otherwise outweigh four occurrences of the
        # actual subject.
        self.heading_matrix = np.zeros((n_docs, n_terms), dtype=np.float64)
        for i, chunk in enumerate(self.chunks):
            heading_terms = set(tokenize(chunk.heading))
            if not heading_terms:
                continue
            share = 1.0 / len(heading_terms)
            for token in heading_terms:
                index = vocab.get(token)
                if index is not None:
                    self.heading_matrix[i, index] = share

        # L2-normalised TF-IDF matrix so cosine similarity is a plain dot product.
        tf = np.where(counts > 0, 1.0 + np.log(np.maximum(counts, 1e-9)), 0.0)
        tfidf = tf * self.tfidf_idf
        norms = np.linalg.norm(tfidf, axis=1, keepdims=True)
        self.doc_vectors = tfidf / np.maximum(norms, 1e-9)

    def _bm25_scores(self, weights: dict[str, float]) -> np.ndarray:
        scores = np.zeros(len(self.chunks), dtype=np.float64)
        length_norm = self.K1 * (1 - self.B + self.B * self.doc_lengths / self.avg_doc_length)
        for token, weight in weights.items():
            index = self.vocab.get(token)
            if index is None:
                continue
            freq = self.counts[:, index]
            scores += weight * self.bm25_idf[index] * (freq * (self.K1 + 1)) / (freq + length_norm)
        return scores

    def _cosine_scores(self, weights: dict[str, float]) -> np.ndarray:
        vector = np.zeros(len(self.vocab), dtype=np.float64)
        for token, weight in weights.items():
            index = self.vocab.get(token)
            if index is not None:
                vector[index] = weight * self.tfidf_idf[index]
        norm = np.linalg.norm(vector)
        if norm < 1e-9:
            return np.zeros(len(self.chunks), dtype=np.float64)
        return self.doc_vectors @ (vector / norm)

    def _bm25_ceiling(self, weights: dict[str, float]) -> float:
        """Largest BM25 score this query could realistically achieve against one chunk.

        Normalising by the query's own maximum (rather than by the best score actually seen)
        is what makes scores comparable *between* queries. Min-max normalisation would force
        every query's top hit to 1.0, so an off-topic question would look as confident as a
        well-answered one — and the relevance threshold would be meaningless.

        The ceiling counts only the most informative CEILING_TERMS terms. Summing over every
        term instead would punish long questions: a patient who writes three sentences would
        score lower than one who writes four words, purely for being verbose. Off-topic terms
        still count against the score when they rank among the query's most informative — which
        is exactly the case for a question the knowledge base has nothing to say about.
        """
        contributions = sorted(
            (
                weight * (self.bm25_idf[i] if (i := self.vocab.get(token)) is not None else self.oov_idf)
                for token, weight in weights.items()
            ),
            reverse=True,
        )
        return sum(contributions[: self.CEILING_TERMS]) * (self.K1 + 1)

    def search(self, query: str, top_k: int = 5) -> list[RetrievalResult]:
        """Return the top_k chunks for a query, ranked by the blended hybrid score."""
        weights = expand_query(query, self.vocab)
        if not weights:
            return []

        bm25 = self._bm25_scores(weights)
        cosine = self._cosine_scores(weights)

        ceiling = self._bm25_ceiling(weights)
        bm25_norm = bm25 / ceiling if ceiling > 1e-9 else bm25

        blended = self.BM25_WEIGHT * bm25_norm + self.COSINE_WEIGHT * cosine

        # Heading coverage — what fraction of the section's title the query accounts for.
        # Applied multiplicatively, so it scales evidence the scorers already found rather
        # than contributing score of its own; a heading match alone cannot manufacture a hit.
        query_mask = np.zeros(len(self.vocab), dtype=np.float64)
        for token, weight in weights.items():
            index = self.vocab.get(token)
            if index is not None:
                query_mask[index] = weight
        heading_coverage = np.minimum(self.heading_matrix @ query_mask, 1.0)
        blended = blended * (1.0 + self.HEADING_BOOST * heading_coverage)

        return self._diversify(blended, bm25, cosine, top_k)

    def _diversify(
        self, blended: np.ndarray, bm25: np.ndarray, cosine: np.ndarray, top_k: int
    ) -> list["RetrievalResult"]:
        """Take the best chunks in score order, but spread them across sections and documents.

        Patients ask compound questions — "how do I prepare, and where do I go?" — whose answer
        lives in two different documents. Pure top-k fills every slot from whichever document
        matches most strongly and silently drops the other half of the question. Capping per
        section and per document keeps the runner-up topics in the context window.
        """
        selected: list[RetrievalResult] = []
        per_section: dict[tuple[str, str], int] = {}
        per_document: dict[str, int] = {}

        for i in np.argsort(-blended):
            if len(selected) >= max(top_k, 1):
                break
            if blended[i] <= 0:
                break
            chunk = self.chunks[i]
            section = (chunk.file_name, chunk.heading)
            if per_section.get(section, 0) >= self.MAX_PER_SECTION:
                continue
            if per_document.get(chunk.file_name, 0) >= self.MAX_PER_DOCUMENT:
                continue
            per_section[section] = per_section.get(section, 0) + 1
            per_document[chunk.file_name] = per_document.get(chunk.file_name, 0) + 1
            selected.append(
                RetrievalResult(
                    chunk=chunk,
                    score=round(float(blended[i]), 4),
                    bm25=round(float(bm25[i]), 4),
                    cosine=round(float(cosine[i]), 4),
                )
            )
        return selected

    @property
    def stats(self) -> dict[str, int | float]:
        return {
            "chunks": len(self.chunks),
            "documents": len({c.file_name for c in self.chunks}),
            "vocabulary_terms": len(self.vocab),
            "avg_chunk_tokens": round(self.avg_doc_length, 1),
        }
