from bisect import bisect_left
from dataclasses import dataclass
from typing import Any

from app.core.text_processor import ProcessedDocument


@dataclass(slots=True)
class Posting:
    """Single posting entry for a term in a document."""

    doc_id: int
    tf: int
    positions: tuple[int, ...]


@dataclass(slots=True)
class DocMeta:
    """In-memory metadata for an active indexed document."""

    doc_int_id: int
    doc_id: str
    title: str
    doc_length: int
    tf_norm: float
    created_at: str
    metadata: dict[str, Any]


class InvertedIndex:
    """In-memory positional inverted index with tombstone deletion and compaction."""

    def __init__(self, compaction_ratio: float = 0.20) -> None:
        self.compaction_ratio = compaction_ratio
        self.postings: dict[str, list[Posting]] = {}
        self.active_docs: dict[int, DocMeta] = {}
        self.doc_terms: dict[int, tuple[str, ...]] = {}
        self.live_df: dict[str, int] = {}
        self.tombstones: set[int] = set()
        self.total_tokens: int = 0
        self.index_version: int = 0

    @property
    def total_docs(self) -> int:
        return len(self.active_docs)

    @property
    def avg_doc_length(self) -> float:
        if not self.active_docs:
            return 0.0
        return self.total_tokens / len(self.active_docs)

    @property
    def vocabulary_size(self) -> int:
        return sum(1 for df in self.live_df.values() if df > 0)

    def add_document(
        self,
        doc_int_id: int,
        doc_id: str,
        title: str,
        processed: ProcessedDocument,
        created_at: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Insert a processed document into the inverted index.

        Note: `doc_int_id` must be monotonically increasing for O(1) sorted append.
        """
        meta = DocMeta(
            doc_int_id=doc_int_id,
            doc_id=doc_id,
            title=title,
            doc_length=processed.doc_length,
            tf_norm=processed.tf_norm,
            created_at=created_at,
            metadata=metadata or {},
        )
        self.active_docs[doc_int_id] = meta
        self.total_tokens += processed.doc_length

        terms_in_doc: list[str] = []
        for term, positions in processed.term_positions.items():
            posting = Posting(
                doc_id=doc_int_id,
                tf=len(positions),
                positions=tuple(positions),
            )
            plist = self.postings.setdefault(term, [])
            if not plist or plist[-1].doc_id < doc_int_id:
                plist.append(posting)
            else:
                # Fallback if hydrating out of order
                idx = bisect_left([p.doc_id for p in plist], doc_int_id)
                plist.insert(idx, posting)
            self.live_df[term] = self.live_df.get(term, 0) + 1
            terms_in_doc.append(term)

        self.doc_terms[doc_int_id] = tuple(terms_in_doc)
        self.index_version += 1

    def remove_document(self, doc_int_id: int) -> bool:
        """Mark a document as deleted using tombstones; compact if threshold exceeded."""
        meta = self.active_docs.pop(doc_int_id, None)
        if meta is None:
            return False

        self.total_tokens = max(0, self.total_tokens - meta.doc_length)
        self.tombstones.add(doc_int_id)

        for term in self.doc_terms.pop(doc_int_id, ()):
            new_df = self.live_df.get(term, 0) - 1
            if new_df <= 0:
                self.live_df.pop(term, None)
            else:
                self.live_df[term] = new_df

        self.index_version += 1

        total_seen = len(self.active_docs) + len(self.tombstones)
        if total_seen > 0 and (len(self.tombstones) / total_seen) > self.compaction_ratio:
            self.compact()
        return True

    def compact(self) -> int:
        """Prune tombstoned postings from all posting lists."""
        if not self.tombstones:
            return 0
        removed = len(self.tombstones)
        empty_terms: list[str] = []
        for term, plist in self.postings.items():
            filtered = [p for p in plist if p.doc_id not in self.tombstones]
            if filtered:
                self.postings[term] = filtered
            else:
                empty_terms.append(term)
        for term in empty_terms:
            del self.postings[term]
        self.tombstones.clear()
        return removed

    def get_df(self, term: str) -> int:
        """Return live document frequency for a term in O(1)."""
        return self.live_df.get(term, 0)

    def get_postings(self, term: str) -> list[Posting]:
        """Return live postings for a term, skipping tombstoned documents."""
        plist = self.postings.get(term)
        if not plist:
            return []
        if not self.tombstones:
            return plist
        return [p for p in plist if p.doc_id not in self.tombstones]

    def get_posting_map(self, term: str) -> dict[int, Posting]:
        """Return a mapping of live doc_int_id -> Posting for a term."""
        return {p.doc_id: p for p in self.get_postings(term)}

    @staticmethod
    def intersect_doc_ids(lists: list[list[int]]) -> list[int]:
        """Intersect sorted doc_id lists using rarest-first two-pointer / galloping search."""
        if not lists:
            return []
        sorted_lists = sorted(lists, key=len)
        result = sorted_lists[0]
        if not result:
            return []

        for other in sorted_lists[1:]:
            if not other:
                return []
            if len(result) * 16 < len(other):
                # Galloping binary search when one list is much shorter
                merged: list[int] = []
                lo = 0
                for doc_id in result:
                    pos = bisect_left(other, doc_id, lo=lo)
                    if pos < len(other) and other[pos] == doc_id:
                        merged.append(doc_id)
                        lo = pos + 1
                result = merged
            else:
                # Two-pointer linear merge
                merged = []
                i = j = 0
                n, m = len(result), len(other)
                while i < n and j < m:
                    a, b = result[i], other[j]
                    if a == b:
                        merged.append(a)
                        i += 1
                        j += 1
                    elif a < b:
                        i += 1
                    else:
                        j += 1
                result = merged
            if not result:
                return []
        return result

    def phrase_match(self, terms: list[str]) -> list[int]:
        """Return live doc_int_ids containing the exact contiguous phrase sequence."""
        if not terms:
            return []
        if len(terms) == 1:
            return [p.doc_id for p in self.get_postings(terms[0])]

        posting_lists = [self.get_postings(t) for t in terms]
        if any(not plist for plist in posting_lists):
            return []

        candidate_ids = self.intersect_doc_ids(
            [[p.doc_id for p in plist] for plist in posting_lists]
        )
        if not candidate_ids:
            return []

        candidate_set = set(candidate_ids)
        doc_pos_maps: list[dict[int, tuple[int, ...]]] = [
            {p.doc_id: p.positions for p in plist if p.doc_id in candidate_set}
            for plist in posting_lists
        ]

        matched_docs: list[int] = []
        for doc_id in candidate_ids:
            first_positions = doc_pos_maps[0][doc_id]
            other_positions = [pos_map[doc_id] for pos_map in doc_pos_maps[1:]]
            if self._has_contiguous_positions(first_positions, other_positions):
                matched_docs.append(doc_id)
        return matched_docs

    @staticmethod
    def _has_contiguous_positions(
        first: tuple[int, ...],
        rest: list[tuple[int, ...]],
    ) -> bool:
        """Check whether any start position p has p + offset in rest[offset - 1]."""
        for start in first:
            matched = True
            for offset, pos_tuple in enumerate(rest, start=1):
                target = start + offset
                idx = bisect_left(pos_tuple, target)
                if idx >= len(pos_tuple) or pos_tuple[idx] != target:
                    matched = False
                    break
            if matched:
                return True
        return False

    def suggest_terms(self, prefix: str, limit: int = 8) -> list[str]:
        """Return vocabulary terms starting with `prefix`, ordered by document frequency."""
        if not prefix:
            return []
        matches = [
            (df, term)
            for term, df in self.live_df.items()
            if df > 0 and term.startswith(prefix)
        ]
        matches.sort(key=lambda item: (-item[0], item[1]))
        return [term for _, term in matches[:limit]]

    def clear(self) -> None:
        """Reset all in-memory index structures."""
        self.postings.clear()
        self.active_docs.clear()
        self.doc_terms.clear()
        self.live_df.clear()
        self.tombstones.clear()
        self.total_tokens = 0
        self.index_version += 1
