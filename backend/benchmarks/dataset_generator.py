import random

TOPICS = [
    "search", "index", "ranking", "bm25", "tfidf", "sqlite", "python", "fastapi",
    "distributed", "latency", "throughput", "cache", "posting", "token", "stemming",
    "boolean", "phrase", "memory", "storage", "query", "vector", "cosine", "matrix",
    "database", "transaction", "compression", "shard", "replica", "cluster", "node",
    "algorithm", "complexity", "heap", "binary", "tree", "hash", "graph", "stream",
    "network", "protocol", "http", "rest", "schema", "migration", "async", "thread",
    "lock", "concurrency", "benchmark", "evaluation",
]

STOPWORDS = ["the", "of", "and", "in", "to", "a", "for", "with", "on", "is"]


def generate_corpus(num_docs: int, words_per_doc: int = 60, seed: int = 42) -> list[dict]:
    """Generate a deterministic synthetic corpus with Zipfian-like term frequency."""
    rng = random.Random(seed)
    # Zipf weights for topics so common terms appear much more often than rare terms
    weights = [1.0 / (i + 1) ** 0.85 for i in range(len(TOPICS))]

    docs: list[dict] = []
    for i in range(num_docs):
        topic_words = rng.choices(TOPICS, weights=weights, k=words_per_doc)
        # Interleave some stop words and occasional exact phrases
        tokens: list[str] = []
        for idx, w in enumerate(topic_words):
            tokens.append(w)
            if idx % 5 == 0:
                tokens.append(rng.choice(STOPWORDS))
        if i % 50 == 0:
            tokens.extend(["state", "of", "the", "art", "search", "engine"])

        title = f"Document {i}: {topic_words[0].title()} {topic_words[1].title()} Systems"
        content = " ".join(tokens) + f" docmarker{i}"
        docs.append(
            {
                "title": title,
                "content": content,
                "metadata": {"partition": str(i % 10), "batch": str(i // 1000)},
            }
        )
    return docs
