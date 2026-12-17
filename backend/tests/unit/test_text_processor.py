from app.core.text_processor import PorterStemmer, TextProcessor


def test_normalization_and_positions_preserve_stopwords() -> None:
    tp = TextProcessor(enable_stopwords=True, enable_stemming=False)
    processed = tp.process("The State of the Art in Search")

    # Positions must be 0-based original positions before stop-word filtering:
    # the(0), state(1), of(2), the(3), art(4), in(5), search(6)
    assert processed.term_positions["the"] == [0, 3]
    assert processed.term_positions["state"] == [1]
    assert processed.term_positions["of"] == [2]
    assert processed.term_positions["art"] == [4]
    assert processed.term_positions["search"] == [6]

    # doc_length counts only non-stop-word tokens: state, art, search
    assert processed.doc_length == 3
    assert processed.total_tokens == 7


def test_query_vs_phrase_processing() -> None:
    tp = TextProcessor(enable_stopwords=True, enable_stemming=False)

    # Ordinary query removes stop words
    assert tp.process_query_terms("state of the art") == ["state", "art"]

    # Phrase query preserves stop words in exact sequence
    assert tp.process_phrase_terms("state of the art") == ["state", "of", "the", "art"]


def test_stemming_consistent_with_positions() -> None:
    tp = TextProcessor(enable_stopwords=True, enable_stemming=True)
    processed = tp.process("Searching engines are running")

    assert "search" in processed.term_positions
    assert processed.term_positions["search"] == [0]
    assert processed.term_positions["engin"] == [1]
    assert processed.term_positions["run"] == [3]

    assert tp.process_query_terms("searching") == ["search"]
    assert tp.process_phrase_terms("are running") == ["ar", "run"]


def test_porter_stemmer_known_pairs() -> None:
    stemmer = PorterStemmer()
    assert stemmer.stem("caresses") == "caress"
    assert stemmer.stem("ponies") == "poni"
    assert stemmer.stem("relational") == "relat"
    assert stemmer.stem("triplicate") == "triplic"
