"""Parses the catechism's scripture references into verse IDs.

The 1647 proof lines use a compact notation that has to survive intact:

    I Cor. 10:31; Rom. 11:36        two references, two books
    II Tim. 1:13; 3:16             the second inherits "II Tim."
    Dan. 9:4, 7-9, 16-19           one chapter, three verse groups
    Ps 86                          a whole chapter, no verse numbers
    Eph. 2:2-3, Gal. 3:10          a comma separating books, not verses
    Heb. 12:25. Cf. II Cor. 13:3   "Cf." marks a comparison reference
    Ps. 92 title                   a psalm superscription

Anything this module cannot parse raises ParseError rather than being dropped.
A proof text that silently vanishes is worse than a build that fails: the
question still looks complete in the app, just quietly missing its warrant.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import books


class ParseError(ValueError):
    pass


# "I Cor. 10:31" / "Ps 86" / "Ps. 92 title" / "3:16" -- book is optional so
# continuation references can inherit the book from the one before them.
SEGMENT = re.compile(
    r"""^\s*
        (?:(?P<book>(?:I{1,3}\s+)?[A-Za-z][A-Za-z]*\.?)\s+)?
        (?P<chapter>\d+)
        (?:\s+(?P<title>title))?
        (?::\s*(?P<verses>[\d,\s–-]+))?
        \s*\.?\s*$""",
    re.VERBOSE,
)

VERSE_GROUP = re.compile(r"^(\d+)(?:\s*[-–]\s*(\d+))?$")

# References are separated by semicolons, and sometimes by a comma -- but only
# when a book name follows. A comma before a digit continues the verse list.
SEPARATOR = re.compile(r";|,\s*(?=[IVX]+\s|[A-Za-z]{2})")

# "Cf." (confer) introduces a comparison rather than a direct proof.
COMPARE = re.compile(r"\bCf\.\s*")


@dataclass
class Ref:
    book: str
    chapter: int
    verses: list[int] | None  # None means the whole chapter
    display: str
    verse_ids: list[str] = field(default_factory=list)
    comparison: bool = False
    is_title: bool = False

    @property
    def whole_chapter(self) -> bool:
        return self.verses is None


def parse_verse_spec(spec: str, context: str) -> list[int]:
    """'4, 7-9, 16-19' -> [4, 7, 8, 9, 16, 17, 18, 19]"""
    verses: list[int] = []
    for group in spec.split(","):
        group = group.strip()
        if not group:
            continue
        match = VERSE_GROUP.match(group)
        if not match:
            raise ParseError(f"bad verse group {group!r} in {context!r}")
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else start
        if end < start:
            raise ParseError(f"reversed range {group!r} in {context!r}")
        verses.extend(range(start, end + 1))
    if not verses:
        raise ParseError(f"empty verse spec in {context!r}")
    return verses


def segments(line: str):
    """Yields (text, is_comparison) for each reference in a proof line."""
    for index, part in enumerate(COMPARE.split(line)):
        for segment in SEPARATOR.split(part):
            segment = segment.strip().rstrip(".").strip()
            if segment:
                yield segment, index > 0


def parse_line(line: str, prefix: str = "b:") -> list[Ref]:
    """Parses one proof line's worth of references, e.g. 'I Cor. 10:31; Rom. 11:36.'"""
    refs: list[Ref] = []
    current_book: str | None = None

    for segment, comparison in segments(line):
        match = SEGMENT.match(segment)
        if not match:
            raise ParseError(f"unparsed reference {segment!r}")

        book_token = match.group("book")
        if book_token:
            book = books.lookup(book_token)
            if book is None:
                raise ParseError(f"unknown book {book_token!r} in {segment!r}")
            current_book = book
        elif current_book is None:
            raise ParseError(f"reference {segment!r} has no book and none precedes it")

        book = current_book
        chapter = int(match.group("chapter"))
        spec = match.group("verses")
        is_title = bool(match.group("title"))

        if book in books.SINGLE_CHAPTER and spec is None and not is_title:
            # "III John 12" is verse 12 of the book's only chapter.
            chapter, spec = 1, str(chapter)

        if is_title:
            # WEB folds a psalm's superscription into verse 1 rather than
            # numbering it separately, so "Ps. 92 title" resolves to 92:1.
            verses = [1]
            display = f"{book} {chapter} (title)"
        elif spec:
            verses = parse_verse_spec(spec, segment)
            display = f"{book} {chapter}:{compress(verses)}"
        else:
            verses = None
            display = f"{book} {chapter}"

        refs.append(Ref(
            book=book,
            chapter=chapter,
            verses=verses,
            display=display,
            verse_ids=[f"{prefix}{book}.{chapter}.{v}" for v in (verses or [])],
            comparison=comparison,
            is_title=is_title,
        ))

    if not refs:
        raise ParseError(f"no references found in {line!r}")
    return refs


def compress(verses: list[int]) -> str:
    """[7, 8, 9, 16] -> '7-9, 16' -- keeps displays close to the printed text."""
    parts: list[str] = []
    start = prev = verses[0]
    for v in verses[1:] + [None]:
        if v is not None and v == prev + 1:
            prev = v
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        if v is not None:
            start = prev = v
    return ", ".join(parts)
