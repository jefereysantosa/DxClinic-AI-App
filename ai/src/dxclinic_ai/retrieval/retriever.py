import math
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer

from dxclinic_ai.retrieval.corpus import LoadedCorpus
from dxclinic_ai.retrieval.types import RetrievedEvidence


class TfidfCorpusRetriever:
    def __init__(self, corpus: LoadedCorpus) -> None:
        self.corpus = corpus
        self._vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            token_pattern=r"(?u)\b\w+\b",
            ngram_range=corpus.ngram_range,
            sublinear_tf=True,
            norm="l2",
        )
        try:
            self._document_matrix = self._vectorizer.fit_transform(
                [chunk.text for chunk in corpus.chunks]
            )
        except ValueError as error:
            raise ValueError("Korpus tidak memiliki token yang dapat diindeks.") from error

    def to_public_dict(self) -> dict[str, Any]:
        result = self.corpus.to_public_dict()
        result["retrieval"].update(
            {
                "lowercase": True,
                "strip_accents": "unicode",
                "sublinear_tf": True,
                "normalization": "l2",
                "similarity": "cosine",
            }
        )
        return result

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> tuple[RetrievedEvidence, ...]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query retrieval wajib berupa string yang terisi.")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise ValueError("top_k harus berupa integer positif.")
        if isinstance(min_score, bool) or not isinstance(min_score, int | float):
            raise ValueError("min_score harus berupa angka antara 0 dan 1.")
        if not math.isfinite(min_score) or not 0 <= min_score <= 1:
            raise ValueError("min_score harus berupa angka antara 0 dan 1.")

        query_vector = self._vectorizer.transform([query])
        scores = (query_vector @ self._document_matrix.T).toarray()[0]
        candidates = []
        for score, chunk in zip(scores, self.corpus.chunks, strict=True):
            score = float(score)
            if score <= 0 or score < min_score:
                continue
            candidates.append((min(score, 1.0), chunk))
        candidates.sort(key=lambda item: (-item[0], item[1].chunk_id))

        return tuple(
            RetrievedEvidence(
                source=chunk.source,
                chunk_id=chunk.chunk_id,
                excerpt=chunk.text,
                retrieval_score=score,
            )
            for score, chunk in candidates[:top_k]
        )
