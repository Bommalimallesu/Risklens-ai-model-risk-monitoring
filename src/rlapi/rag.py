"""TF-IDF retrieval over the control knowledge base; incident type gives an exact match first."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .kb import KB


class PolicyRetriever:
    def __init__(self, docs=None):
        self.docs = docs or KB
        self.vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.mat = self.vec.fit_transform([f"{d['title']} {d['text']}" for d in self.docs])

    def search(self, query, k=3):
        sims = cosine_similarity(self.vec.transform([query]), self.mat)[0]
        return [dict(self.docs[i], score=float(sims[i])) for i in sims.argsort()[::-1][:k] if sims[i] > 0]

    def for_alert_type(self, alert_type):
        for d in self.docs:
            if d["type"] == alert_type:
                return d
        hit = self.search(alert_type, 1)
        return hit[0] if hit else None
