"""Cache only the public corpus and its fitted TF-IDF matrix."""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PATH = Path(__file__).resolve().parents[2] / "data" / "knowledge_base.json"


@dataclass(frozen=True)
class Reference:
    id: str
    title: str
    text: str
    source: str
    url: str
    reviewed: str


@lru_cache(maxsize=1)
def index():
    records = json.loads(PATH.read_text(encoding="utf-8"))["documents"]
    docs = tuple(Reference(**record) for record in records)
    if not docs:
        return docs, None, None
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform(f"{d.title} {d.text}" for d in docs)
    return docs, vectorizer, matrix


def retrieve(posting: str) -> tuple[Reference, ...]:
    docs, vectorizer, matrix = index()
    if not docs:
        return ()
    scores = cosine_similarity(vectorizer.transform([posting]), matrix)[0]
    return tuple(docs[i] for i in scores.argsort()[::-1][:3] if scores[i] >= 0.10)
