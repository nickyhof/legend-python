from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    # Literals
    INTEGER = auto()
    FLOAT = auto()
    STRING = auto()
    BOOLEAN = auto()
    DATE_LITERAL = auto()  # %2024-01-15, %2024-01-15T10:30:00, etc.

    # Identifiers and keywords
    IDENTIFIER = auto()
    CLASS = auto()
    ENUM = auto()
    ASSOCIATION = auto()
    PROFILE = auto()
    FUNCTION = auto()
    LET = auto()
    IF = auto()
    ELSE = auto()
    IMPORT = auto()
    TRUE = auto()
    FALSE = auto()
    EXTENDS = auto()
    NATIVE = auto()
    CONSTRAINT = auto()
    MAPPING = auto()
    RELATIONAL = auto()
    SERVICE = auto()

    # Symbols
    LBRACE = auto()  # {
    RBRACE = auto()  # }
    LPAREN = auto()  # (
    RPAREN = auto()  # )
    LBRACKET = auto()  # [
    RBRACKET = auto()  # ]
    SEMICOLON = auto()  # ;
    COLON = auto()  # :
    COMMA = auto()  # ,
    DOT = auto()  # .
    DOTDOT = auto()  # ..
    COLONCOLON = auto()  # ::
    DOLLAR = auto()  # $
    ARROW = auto()  # ->
    PIPE = auto()  # |
    AT = auto()  # @
    HASH = auto()  # #
    STAR = auto()  # *
    CARET = auto()  # ^
    PERCENT = auto()  # %

    # Operators
    PLUS = auto()  # +
    MINUS = auto()  # -
    SLASH = auto()  # /
    LT = auto()  # <
    GT = auto()  # >
    LTE = auto()  # <=
    GTE = auto()  # >=
    EQ = auto()  # ==
    NEQ = auto()  # !=
    AND = auto()  # &&
    OR = auto()  # ||
    NOT = auto()  # !
    ASSIGN = auto()  # =
    TILDE = auto()  # ~

    # Special
    EOF = auto()


KEYWORDS: dict[str, TokenType] = {
    "Class": TokenType.CLASS,
    "Enum": TokenType.ENUM,
    "Association": TokenType.ASSOCIATION,
    "Profile": TokenType.PROFILE,
    "function": TokenType.FUNCTION,
    "let": TokenType.LET,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "import": TokenType.IMPORT,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
    "extends": TokenType.EXTENDS,
    "native": TokenType.NATIVE,
    "constraint": TokenType.CONSTRAINT,
    "Mapping": TokenType.MAPPING,
    "Relational": TokenType.RELATIONAL,
    "Service": TokenType.SERVICE,
}


@dataclass(frozen=True, slots=True)
class Token:
    type: TokenType
    value: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, {self.line}:{self.column})"


class LexerError(Exception):
    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"{message} at {line}:{column}")
        self.line = line
        self.column = column


# Two-character tokens (must be checked before single-character)
_TWO_CHAR: dict[str, TokenType] = {
    "::": TokenType.COLONCOLON,
    "..": TokenType.DOTDOT,
    "->": TokenType.ARROW,
    "<=": TokenType.LTE,
    ">=": TokenType.GTE,
    "==": TokenType.EQ,
    "!=": TokenType.NEQ,
    "&&": TokenType.AND,
    "||": TokenType.OR,
}

_ONE_CHAR: dict[str, TokenType] = {
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "[": TokenType.LBRACKET,
    "]": TokenType.RBRACKET,
    ";": TokenType.SEMICOLON,
    ":": TokenType.COLON,
    ",": TokenType.COMMA,
    ".": TokenType.DOT,
    "$": TokenType.DOLLAR,
    "|": TokenType.PIPE,
    "@": TokenType.AT,
    "#": TokenType.HASH,
    "*": TokenType.STAR,
    "^": TokenType.CARET,
    "%": TokenType.PERCENT,
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "/": TokenType.SLASH,
    "<": TokenType.LT,
    ">": TokenType.GT,
    "!": TokenType.NOT,
    "=": TokenType.ASSIGN,
    "~": TokenType.TILDE,
}

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?")
# Date/DateTime literal after %: 2024, 2024-01, 2024-01-15, 2024-01-15T10:30:00, 2024-01-15T10:30:45.123
_DATE_RE = re.compile(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?)?)?)?")


def tokenize(source: str, source_id: str = "<input>") -> list[Token]:
    """Tokenize Pure source text into a list of tokens."""
    tokens: list[Token] = []
    pos = 0
    line = 1
    col = 1
    length = len(source)

    while pos < length:
        ch = source[pos]

        # Whitespace
        if ch in " \t\r":
            pos += 1
            col += 1
            continue

        if ch == "\n":
            pos += 1
            line += 1
            col = 1
            continue

        # Line comment //
        if ch == "/" and pos + 1 < length and source[pos + 1] == "/":
            pos += 2
            while pos < length and source[pos] != "\n":
                pos += 1
            continue

        # Block comment /* ... */
        if ch == "/" and pos + 1 < length and source[pos + 1] == "*":
            start_line, start_col = line, col
            pos += 2
            col += 2
            depth = 1
            while pos < length and depth > 0:
                if source[pos] == "\n":
                    line += 1
                    col = 1
                    pos += 1
                elif source[pos] == "/" and pos + 1 < length and source[pos + 1] == "*":
                    depth += 1
                    pos += 2
                    col += 2
                elif source[pos] == "*" and pos + 1 < length and source[pos + 1] == "/":
                    depth -= 1
                    pos += 2
                    col += 2
                else:
                    pos += 1
                    col += 1
            if depth > 0:
                raise LexerError("Unterminated block comment", start_line, start_col)
            continue

        # String literal (single-quoted)
        if ch == "'":
            start_col = col
            pos += 1
            col += 1
            value_chars: list[str] = []
            while pos < length and source[pos] != "'":
                if source[pos] == "\\":
                    pos += 1
                    col += 1
                    if pos >= length:
                        raise LexerError("Unterminated string", line, start_col)
                    esc = source[pos]
                    if esc == "n":
                        value_chars.append("\n")
                    elif esc == "t":
                        value_chars.append("\t")
                    elif esc == "\\":
                        value_chars.append("\\")
                    elif esc == "'":
                        value_chars.append("'")
                    else:
                        value_chars.append(esc)
                elif source[pos] == "\n":
                    value_chars.append("\n")
                    line += 1
                    col = 0  # will be incremented below
                else:
                    value_chars.append(source[pos])
                pos += 1
                col += 1
            if pos >= length:
                raise LexerError("Unterminated string", line, start_col)
            pos += 1  # consume closing quote
            col += 1
            tokens.append(Token(TokenType.STRING, "".join(value_chars), line, start_col))
            continue

        # Date literal: %2024-01-15 or %2024-01-15T10:30:00 etc.
        if ch == "%" and pos + 1 < length and source[pos + 1].isdigit():
            start_col = col
            pos += 1  # skip %
            col += 1
            m = _DATE_RE.match(source, pos)
            if m:
                val = m.group(0)
                tokens.append(Token(TokenType.DATE_LITERAL, val, line, start_col))
                pos += len(val)
                col += len(val)
                continue

        # Numbers
        if ch.isdigit():
            m = _NUMBER_RE.match(source, pos)
            assert m is not None
            val = m.group(0)
            if "." in val:
                tokens.append(Token(TokenType.FLOAT, val, line, col))
            else:
                tokens.append(Token(TokenType.INTEGER, val, line, col))
            pos += len(val)
            col += len(val)
            continue

        # Two-character tokens
        if pos + 1 < length:
            two = source[pos : pos + 2]
            tt = _TWO_CHAR.get(two)
            if tt is not None:
                tokens.append(Token(tt, two, line, col))
                pos += 2
                col += 2
                continue

        # Identifiers and keywords
        if ch.isalpha() or ch == "_":
            m = _IDENT_RE.match(source, pos)
            assert m is not None
            val = m.group(0)
            tt = KEYWORDS.get(val, TokenType.IDENTIFIER)
            tokens.append(Token(tt, val, line, col))
            pos += len(val)
            col += len(val)
            continue

        # One-character tokens
        tt = _ONE_CHAR.get(ch)
        if tt is not None:
            tokens.append(Token(tt, ch, line, col))
            pos += 1
            col += 1
            continue

        raise LexerError(f"Unexpected character: {ch!r}", line, col)

    tokens.append(Token(TokenType.EOF, "", line, col))
    return tokens
