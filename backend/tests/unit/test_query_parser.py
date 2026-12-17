import pytest

from app.core.query_parser import (
    AndNode,
    NotNode,
    OrNode,
    PhraseNode,
    QuerySyntaxError,
    TermNode,
    parse_query,
)


def test_parse_single_and_multi_word_default_or() -> None:
    assert parse_query("python") == TermNode("python")
    assert parse_query("python search") == OrNode(TermNode("python"), TermNode("search"))


def test_parse_boolean_precedence_and_parens() -> None:
    ast = parse_query('(python OR rust) AND "inverted index" -java')
    assert ast == AndNode(
        AndNode(
            OrNode(TermNode("python"), TermNode("rust")),
            PhraseNode(("inverted index",)),
        ),
        NotNode(TermNode("java")),
    )


def test_parse_invalid_queries() -> None:
    for bad in ("", "   ", '"unclosed phrase', '""', "(python OR rust", "AND python"):
        with pytest.raises(QuerySyntaxError):
            parse_query(bad)
