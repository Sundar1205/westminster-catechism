"""Splits an answer at its proof-text markers.

Both catechisms key each proof to a point in the answer, but they mark it
differently -- the Shorter Catechism source uses "(1)", the Larger Catechism
edition prints a superscript that extracts as a bare digit stuck to the
preceding word ("glorify God,1"). The splitting logic is the same either way,
so the marker pattern is a parameter.

Every clause satisfies clean[start:end] == text, so the app can highlight a
clause inside the full answer without re-deriving offsets. validate.py
re-checks that on each build.
"""

from __future__ import annotations

import re

# "(1)" with any whitespace before it -- the Shorter Catechism source.
PAREN_MARKER = re.compile(r"\s*\((\d+)\)")

# A run of digits attached to the preceding character -- the Larger Catechism
# edition. The lookbehind is what keeps enumerations inside an answer ("these
# rules are to be observed: 1. That the law is perfect") from matching, since
# those always follow a space.
ATTACHED_MARKER = re.compile(r"(?<=\S)(\d+)")


def split(answer: str, marker: re.Pattern[str]) -> tuple[str, list[dict]]:
    """Returns the answer with markers removed, plus the clause spans."""
    parts: list[str] = []
    clauses: list[dict] = []
    cursor = 0
    position = 0

    def add(segment: str, number: int | None) -> None:
        nonlocal position
        start = position
        parts.append(segment)
        position += len(segment)
        # Pull the start past the whitespace and punctuation the previous
        # clause ended on, so a clause reads as a phrase rather than ", and...".
        offset = 0
        while offset < len(segment) and segment[offset] in " ,;:":
            offset += 1
        clauses.append({"marker": number, "start": start + offset, "end": position})

    for match in marker.finditer(answer):
        add(answer[cursor:match.start()], int(match.group(1)))
        cursor = match.end()

    trailing = answer[cursor:]
    if trailing.strip():
        add(trailing, None)

    clean = "".join(parts)
    for clause in clauses:
        clause["text"] = clean[clause["start"]:clause["end"]].strip()
        clause["end"] = clause["start"] + len(clause["text"])
    return clean, [c for c in clauses if c["text"]]
