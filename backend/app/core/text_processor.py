from dataclasses import dataclass
import math
import re
import unicodedata

TOKEN_PATTERN = re.compile(r"\b[a-z0-9]+(?:['-][a-z0-9]+)*\b")

STOP_WORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
        "can", "could", "did", "do", "does", "doing", "done", "for", "from", "had",
        "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
        "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its",
        "itself", "just", "me", "more", "most", "my", "myself", "no", "nor", "not",
        "of", "on", "once", "only", "or", "other", "our", "ours", "ourselves",
        "out", "over", "own", "s", "same", "she", "should", "so", "some", "such",
        "t", "than", "that", "the", "their", "theirs", "them", "themselves", "then",
        "there", "these", "they", "this", "those", "through", "to", "too", "under",
        "until", "up", "very", "was", "we", "were", "what", "when", "where",
        "which", "while", "who", "whom", "why", "will", "with", "would", "you",
        "your", "yours", "yourself", "yourselves",
    }
)


class PorterStemmer:
    """Self-contained Porter Stemming algorithm implementation."""

    _VOWELS = frozenset("aeiou")

    def _is_consonant(self, word: str, i: int) -> bool:
        ch = word[i]
        if ch in self._VOWELS:
            return False
        if ch == "y":
            return True if i == 0 else not self._is_consonant(word, i - 1)
        return True

    def _measure(self, word: str) -> int:
        """Count VC sequences (m) in a word."""
        m = 0
        i = 0
        n = len(word)
        while i < n and self._is_consonant(word, i):
            i += 1
        while i < n:
            while i < n and not self._is_consonant(word, i):
                i += 1
            if i >= n:
                break
            while i < n and self._is_consonant(word, i):
                i += 1
            m += 1
        return m

    def _has_vowel(self, stem: str) -> bool:
        return any(not self._is_consonant(stem, i) for i in range(len(stem)))

    def _ends_double_consonant(self, word: str) -> bool:
        return (
            len(word) >= 2
            and word[-1] == word[-2]
            and self._is_consonant(word, len(word) - 1)
        )

    def _cvc(self, word: str) -> bool:
        if len(word) < 3:
            return False
        return (
            self._is_consonant(word, len(word) - 3)
            and not self._is_consonant(word, len(word) - 2)
            and self._is_consonant(word, len(word) - 1)
            and word[-1] not in ("w", "x", "y")
        )

    def _replace_suffix(self, word: str, suffix: str, replacement: str, min_m: int = 0) -> tuple[str, bool]:
        if word.endswith(suffix):
            stem = word[: -len(suffix)]
            if self._measure(stem) > min_m:
                return stem + replacement, True
            return word, True
        return word, False

    def stem(self, word: str) -> str:
        """Return the Porter-stemmed form of a lowercase word."""
        if len(word) <= 2 or not word.isalpha():
            return word

        # Step 1a
        if word.endswith("sses"):
            word = word[:-2]
        elif word.endswith("ies"):
            word = word[:-2]
        elif word.endswith("ss"):
            pass
        elif word.endswith("s"):
            word = word[:-1]

        # Step 1b
        step1b_extra = False
        if word.endswith("eed"):
            stem = word[:-3]
            if self._measure(stem) > 0:
                word = word[:-1]
        elif word.endswith("ed"):
            stem = word[:-2]
            if self._has_vowel(stem):
                word = stem
                step1b_extra = True
        elif word.endswith("ing"):
            stem = word[:-3]
            if self._has_vowel(stem):
                word = stem
                step1b_extra = True

        if step1b_extra:
            if word.endswith(("at", "bl", "iz")):
                word += "e"
            elif self._ends_double_consonant(word) and word[-1] not in ("l", "s", "z"):
                word = word[:-1]
            elif self._measure(word) == 1 and self._cvc(word):
                word += "e"

        # Step 1c
        if word.endswith("y") and self._has_vowel(word[:-1]):
            word = word[:-1] + "i"

        # Step 2
        step2_rules = (
            ("ational", "ate"), ("tional", "tion"), ("enci", "ence"), ("anci", "ance"),
            ("izer", "ize"), ("abli", "able"), ("alli", "al"), ("entli", "ent"),
            ("eli", "e"), ("ousli", "ous"), ("ization", "ize"), ("ation", "ate"),
            ("ator", "ate"), ("alism", "al"), ("iveness", "ive"), ("fulness", "ful"),
            ("ousness", "ous"), ("aliti", "al"), ("iviti", "ive"), ("biliti", "ble"),
        )
        for suffix, repl in step2_rules:
            word, matched = self._replace_suffix(word, suffix, repl, min_m=0)
            if matched:
                break

        # Step 3
        step3_rules = (
            ("icate", "ic"), ("ative", ""), ("alize", "al"),
            ("iciti", "ic"), ("ical", "ic"), ("ful", ""), ("ness", ""),
        )
        for suffix, repl in step3_rules:
            word, matched = self._replace_suffix(word, suffix, repl, min_m=0)
            if matched:
                break

        # Step 4
        step4_suffixes = (
            "al", "ance", "ence", "er", "ic", "able", "ible", "ant",
            "ement", "ment", "ent", "ion", "ou", "ism", "ate", "iti",
            "ous", "ive", "ize",
        )
        for suffix in step4_suffixes:
            if word.endswith(suffix):
                stem = word[: -len(suffix)]
                if suffix == "ion":
                    if stem.endswith(("s", "t")) and self._measure(stem) > 1:
                        word = stem
                elif self._measure(stem) > 1:
                    word = stem
                break

        # Step 5a
        if word.endswith("e"):
            stem = word[:-1]
            m = self._measure(stem)
            if m > 1 or (m == 1 and not self._cvc(stem)):
                word = stem

        # Step 5b
        if self._measure(word) > 1 and self._ends_double_consonant(word) and word.endswith("l"):
            word = word[:-1]

        return word


@dataclass(slots=True)
class ProcessedDocument:
    """Result of running the text pipeline on a document."""

    term_positions: dict[str, list[int]]
    doc_length: int
    total_tokens: int
    tf_norm: float


class TextProcessor:
    """Modular text normalization, tokenization, stemming, and stop-word pipeline."""

    def __init__(
        self,
        enable_stopwords: bool = True,
        enable_stemming: bool = False,
        stopwords: frozenset[str] = STOP_WORDS,
    ) -> None:
        self.enable_stopwords = enable_stopwords
        self.enable_stemming = enable_stemming
        self.stopwords = stopwords
        self._stemmer = PorterStemmer()

    def is_stopword(self, token: str) -> bool:
        """Check whether a normalized (pre-stem) token is a stop word."""
        return self.enable_stopwords and token in self.stopwords

    def normalize_token(self, token: str) -> str:
        """Normalize and optionally stem a single token."""
        norm = unicodedata.normalize("NFKC", token).lower()
        if self.enable_stemming:
            return self._stemmer.stem(norm)
        return norm

    def tokenize_with_positions(self, text: str) -> list[tuple[str, int]]:
        """Normalize text and return (raw_lower_token, original_position) pairs."""
        normalized = unicodedata.normalize("NFKC", text).lower()
        return [(match.group(0), idx) for idx, match in enumerate(TOKEN_PATTERN.finditer(normalized))]

    def process(self, text: str) -> ProcessedDocument:
        """Process document text, retaining original positions for all tokens (including stop words)."""
        raw_tokens = self.tokenize_with_positions(text)
        term_positions: dict[str, list[int]] = {}
        non_stop_tf: dict[str, int] = {}
        doc_length = 0

        for raw_tok, pos in raw_tokens:
            is_stop = self.is_stopword(raw_tok)
            term = self._stemmer.stem(raw_tok) if self.enable_stemming else raw_tok
            term_positions.setdefault(term, []).append(pos)
            if not is_stop:
                doc_length += 1
                non_stop_tf[term] = non_stop_tf.get(term, 0) + 1

        tf_norm = math.sqrt(sum((1.0 + math.log(tf)) ** 2 for tf in non_stop_tf.values()))
        return ProcessedDocument(
            term_positions=term_positions,
            doc_length=doc_length,
            total_tokens=len(raw_tokens),
            tf_norm=tf_norm,
        )

    def process_query_terms(self, text: str) -> list[str]:
        """Process ordinary query terms: normalize, filter stop words if enabled, and stem."""
        raw_tokens = self.tokenize_with_positions(text)
        terms: list[str] = []
        for raw_tok, _ in raw_tokens:
            if self.is_stopword(raw_tok):
                continue
            terms.append(self._stemmer.stem(raw_tok) if self.enable_stemming else raw_tok)
        return terms

    def process_phrase_terms(self, text: str) -> list[str]:
        """Process phrase query terms: normalize and stem without removing stop words."""
        raw_tokens = self.tokenize_with_positions(text)
        return [
            self._stemmer.stem(raw_tok) if self.enable_stemming else raw_tok
            for raw_tok, _ in raw_tokens
        ]
