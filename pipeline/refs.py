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


# The Larger Catechism edition prints each proof as a reference followed by the
# verse text -- "Romans 11:36. For of him, and through him..." -- so references
# have to be found inside prose rather than split out of a list. The book name
# is anchored to a capital letter and the chapter:verse colon does most of the
# discriminating; anything this matches is still checked against web_bible.txt.
_BOOK = r"""(?:[1-3]\s+|I{1,3}\s+)?[A-Z][a-z]+\.?(?:\s+of\s+[A-Z][a-z]+)?"""

SCAN = re.compile(
    rf"""\b(?P<book>{_BOOK})
        \s+(?P<chapter>\d+):(?P<verses>\d+(?:\s*[-–]\s*\d+)?
                             (?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*)""",
    re.VERBOSE,
)

# A handful of proofs cite a whole chapter, or a verse of a one-chapter book,
# with no colon at all: "Psalm 145. I will extol thee..." / "3 John 12.".
# Only matched at the start of a note or after a sentence ends, so an ordinary
# capitalised word inside quoted scripture cannot be mistaken for one.
COLONLESS = re.compile(
    rf"""(?:^|(?<=[.;]\s))
        (?P<book>{_BOOK})
        \s+(?P<chapter>\d+)
        (?=[.,;]|\s|$)""",
    re.VERBOSE,
)


def scan(text: str, prefix: str = "b:") -> list[Ref]:
    """Finds every scripture reference in a block of prose.

    Unrecognised book names are skipped rather than raised on: the text being
    scanned is scripture quotation, so a capitalised word followed by numbers
    is not necessarily a malformed reference. Coverage is checked instead by
    asserting that every proof note yields at least one reference.
    """
    found: list[tuple[int, Ref]] = []
    spans: list[tuple[int, int]] = []

    for match in SCAN.finditer(text):
        book = books.lookup(match.group("book"))
        if book is None:
            continue
        try:
            verses = parse_verse_spec(match.group("verses"), match.group(0))
        except ParseError:
            continue
        chapter = int(match.group("chapter"))
        spans.append(match.span())
        found.append((match.start(), Ref(
            book=book,
            chapter=chapter,
            verses=verses,
            display=f"{book} {chapter}:{compress(verses)}",
            verse_ids=[f"{prefix}{book}.{chapter}.{v}" for v in verses],
        )))

    for match in COLONLESS.finditer(text):
        # A colon-form reference already covers this text; don't count it twice.
        if any(start < match.end() and match.start() < end for start, end in spans):
            continue
        book = books.lookup(match.group("book"))
        if book is None:
            continue
        number = int(match.group("chapter"))
        if book in books.SINGLE_CHAPTER:
            chapter, verses = 1, [number]
            display = f"{book} {number}"
        else:
            chapter, verses = number, None
            display = f"{book} {number}"
        found.append((match.start(), Ref(
            book=book,
            chapter=chapter,
            verses=verses,
            display=display,
            verse_ids=[f"{prefix}{book}.{chapter}.{v}" for v in (verses or [])],
        )))

    return [ref for _, ref in sorted(found, key=lambda pair: pair[0])]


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
