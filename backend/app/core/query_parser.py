from dataclasses import dataclass
from typing import Union


class QuerySyntaxError(ValueError):
    """Raised when a search query has invalid boolean or phrase syntax."""


@dataclass(frozen=True, slots=True)
class TermNode:
    term: str


@dataclass(frozen=True, slots=True)
class PhraseNode:
    terms: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NotNode:
    child: "QueryNode"


@dataclass(frozen=True, slots=True)
class AndNode:
    left: "QueryNode"
    right: "QueryNode"


@dataclass(frozen=True, slots=True)
class OrNode:
    left: "QueryNode"
    right: "QueryNode"


QueryNode = Union[TermNode, PhraseNode, NotNode, AndNode, OrNode]


@dataclass(frozen=True, slots=True)
class Token:
    kind: str  # TERM, PHRASE, AND, OR, NOT, MINUS, LPAREN, RPAREN, EOF
    value: str


def tokenize_query(raw: str) -> list[Token]:
    """Lex a raw query string into structured tokens."""
    tokens: list[Token] = []
    i = 0
    n = len(raw)

    while i < n:
        ch = raw[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append(Token("LPAREN", "("))
            i += 1
            continue
        if ch == ")":
            tokens.append(Token("RPAREN", ")"))
            i += 1
            continue
        if ch == '"':
            end = raw.find('"', i + 1)
            if end == -1:
                raise QuerySyntaxError("Unclosed phrase quote in query")
            phrase_content = raw[i + 1 : end].strip()
            if not phrase_content:
                raise QuerySyntaxError("Empty phrase query")
            tokens.append(Token("PHRASE", phrase_content))
            i = end + 1
            continue
        if ch == "-" and i + 1 < n and not raw[i + 1].isspace():
            tokens.append(Token("MINUS", "-"))
            i += 1
            continue

        start = i
        while i < n and not raw[i].isspace() and raw[i] not in ('(', ')', '"'):
            i += 1
        word = raw[start:i]
        if word == "AND":
            tokens.append(Token("AND", word))
        elif word == "OR":
            tokens.append(Token("OR", word))
        elif word == "NOT":
            tokens.append(Token("NOT", word))
        else:
            tokens.append(Token("TERM", word))

    tokens.append(Token("EOF", ""))
    return tokens


class QueryParser:
    """Recursive-descent parser for boolean, phrase, and exclusion queries."""

    def __init__(self, tokens: list[Token]) -> None:
        self._tokens = tokens
        self._pos = 0

    @property
    def _current(self) -> Token:
        return self._tokens[self._pos]

    def _consume(self, expected_kind: str | None = None) -> Token:
        tok = self._current
        if expected_kind and tok.kind != expected_kind:
            raise QuerySyntaxError(f"Expected {expected_kind}, got {tok.kind}")
        self._pos += 1
        return tok

    def parse(self) -> QueryNode:
        if self._current.kind == "EOF":
            raise QuerySyntaxError("Query cannot be empty")
        node = self._parse_or()
        if self._current.kind != "EOF":
            raise QuerySyntaxError(f"Unexpected token '{self._current.value}'")
        return node

    def _parse_or(self) -> QueryNode:
        node = self._parse_and()
        while True:
            if self._current.kind == "OR":
                self._consume("OR")
                right = self._parse_and()
                node = OrNode(node, right)
            elif self._current.kind in ("TERM", "PHRASE", "LPAREN"):
                # Plain multi-word juxtaposition defaults to OR for ranked retrieval
                right = self._parse_and()
                node = OrNode(node, right)
            else:
                break
        return node

    def _parse_and(self) -> QueryNode:
        node = self._parse_unary()
        while True:
            if self._current.kind == "AND":
                self._consume("AND")
                right = self._parse_unary()
                node = AndNode(node, right)
            elif self._current.kind in ("MINUS", "NOT"):
                # Implicit exclusion: `python -java` or `python NOT java` means `python AND NOT java`
                right = self._parse_unary()
                node = AndNode(node, right)
            else:
                break
        return node

    def _parse_unary(self) -> QueryNode:
        if self._current.kind in ("NOT", "MINUS"):
            self._consume()
            return NotNode(self._parse_unary())
        return self._parse_primary()

    def _parse_primary(self) -> QueryNode:
        tok = self._current
        if tok.kind == "LPAREN":
            self._consume("LPAREN")
            node = self._parse_or()
            if self._current.kind != "RPAREN":
                raise QuerySyntaxError("Unclosed parenthesis in query")
            self._consume("RPAREN")
            return node
        if tok.kind == "TERM":
            self._consume("TERM")
            return TermNode(tok.value)
        if tok.kind == "PHRASE":
            self._consume("PHRASE")
            return PhraseNode((tok.value,))
        raise QuerySyntaxError(f"Unexpected token '{tok.value or tok.kind}'")


def parse_query(raw: str) -> QueryNode:
    """Parse a raw query string into a QueryNode AST."""
    tokens = tokenize_query(raw)
    return QueryParser(tokens).parse()
