"""Turns the 1648 Larger Catechism into structured JSON.

The source is text extracted from the Free Presbyterian edition's PDF, which
keeps the Assembly's proof keys as superscripts running unbroken from 1 to 1303
across all 196 answers, with a matching numbered proof section at the end:

    A. Man's chief and highest end is to glorify God,1 and fully to enjoy him
    forever.2
    ...
    1
     Romans 11:36. For of him, and through him... 1 Corinthians 10:31. ...

Two things make this harder than the Shorter Catechism source. The markers
extract as bare digits, so they have to be told apart from the enumerations
inside some answers ("these rules are to be observed: 1. That the law..."); and
the proof section prints the full KJV text around each reference, so references
must be found in prose rather than split out of a list.

Both risks are covered by the same check: the markers must form the unbroken
run 1..N, and every note in that run must yield at least one reference.

Usage:  python3 pipeline/parse_wlc.py
Writes: out/wlc.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import clauses as clauses_mod
import gaps
import refs as refs_mod

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "sources" / "wlc-1648.txt"
OUTPUT = ROOT / "out" / "wlc.json"

VERSE_PREFIX = "b:"

QUESTION_START = re.compile(r"^\s*Q\.\s*(\d+)\.\s*(.*)$")
ANSWER_START = re.compile(r"^\s*A\.\s*(.*)$")
NOTE_NUMBER = re.compile(r"^\s*(\d+)\s*$")
# Page footers left by the PDF extraction, e.g. "ref-130".
ARTEFACT = re.compile(r"^\s*ref-\d+\s*$")

DIVISIONS = [
    ("intro",  "The Scriptures and what they teach",            1,   5),
    ("god",    "What man ought to believe concerning God",      6,  90),
    ("duty",   "The duty God requires: the moral law",         91, 152),
    ("means",  "The outward means: Word and sacraments",      153, 177),
    ("prayer", "Prayer, and the Lord's Prayer expounded",     178, 196),
]


def division_for(number: int) -> str:
    for div_id, _title, first, last in DIVISIONS:
        if first <= number <= last:
            return div_id
    raise ValueError(f"question {number} falls outside every division")


def is_heading(line: str) -> bool:
    """A running head or section title -- all caps, and not a question."""
    letters = [c for c in line if c.isalpha()]
    return len(letters) > 8 and all(c.isupper() for c in letters)


# Proof notes follow each other within a few lines; page numbers are a whole
# page apart. Anything closer than this is a note, not a footer.
NOTE_PROXIMITY = 30


def find_proof_section(lines: list[str]) -> int:
    """Returns the index where the numbered proof notes begin.

    The page numbers running through the question section are bare digits too,
    and they also count 1, 2, 3 -- so a consecutive run is not enough to go on.
    Notes are distinguished by sitting a few lines apart rather than a page,
    and the proof section is the last such run in the file.
    """
    numbered = [
        (i, int(m.group(1)))
        for i, line in enumerate(lines)
        if (m := NOTE_NUMBER.match(line))
    ]

    found: int | None = None
    for position, (index, value) in enumerate(numbered):
        window = numbered[position:position + 3]
        if value != 1 or [v for _, v in window] != [1, 2, 3]:
            continue
        if window[-1][0] - index <= NOTE_PROXIMITY:
            found = index

    if found is None:
        raise ValueError("could not locate the proof-text section")
    return found


def parse_questions(lines: list[str]) -> list[tuple[int, str, str]]:
    """Returns (number, question, answer-with-markers) for each question."""
    entries: list[tuple[int, list[str], list[str]]] = []
    target: list[str] | None = None

    for line in lines:
        if not line.strip() or is_heading(line) or NOTE_NUMBER.match(line):
            continue  # blank, running head, or page number
        if ARTEFACT.match(line):
            continue

        start = QUESTION_START.match(line)
        if start:
            entries.append((int(start.group(1)), [start.group(2)], []))
            target = entries[-1][1]
            continue

        if not entries:
            continue  # front matter, before the first question

        answer = ANSWER_START.match(line)
        if answer:
            target = entries[-1][2]
            target.append(answer.group(1))
        elif target is not None:
            target.append(line.strip())

    parsed = []
    for number, question, answer in entries:
        if not answer:
            raise ValueError(f"Q{number} has no answer")
        parsed.append((
            number,
            " ".join(" ".join(question).split()),
            " ".join(" ".join(answer).split()),
        ))
    return parsed


def parse_notes(lines: list[str]) -> dict[int, str]:
    """Returns {note number: the prose of that note}."""
    notes: dict[int, list[str]] = {}
    current: list[str] | None = None

    for line in lines:
        if ARTEFACT.match(line):
            continue
        match = NOTE_NUMBER.match(line)
        if match:
            number = int(match.group(1))
            if number in notes:
                raise ValueError(f"proof note {number} appears twice")
            notes[number] = []
            current = notes[number]
        elif current is not None and line.strip():
            current.append(line.strip())

    return {n: " ".join(" ".join(text).split()) for n, text in notes.items()}


def ref_json(ref: refs_mod.Ref) -> dict:
    out = {"display": ref.display, "book": ref.book, "chapter": ref.chapter}
    if ref.whole_chapter:
        out["wholeChapter"] = True
    else:
        verse_ids, moved = gaps.resolve(ref.verse_ids)
        out["verseIds"] = verse_ids
        if moved:
            out["relocated"] = moved
    absent = [v for v in ref.verse_ids if gaps.is_known_gap(v)]
    if absent:
        out["missingInTranslation"] = absent
    return out


def main() -> int:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    boundary = find_proof_section(lines)

    questions_raw = parse_questions(lines[:boundary])
    notes = parse_notes(lines[boundary:])

    errors: list[str] = []
    if len(questions_raw) != 196:
        errors.append(f"parsed {len(questions_raw)} questions, expected 196")

    questions = []
    seen_markers: list[int] = []

    for number, question_text, answer_raw in questions_raw:
        answer, clause_list = clauses_mod.split(answer_raw, clauses_mod.ATTACHED_MARKER)
        for clause in clause_list:
            if clause["marker"] is not None:
                seen_markers.append(clause["marker"])

        for clause in clause_list:
            marker = clause.pop("marker")
            found: list[refs_mod.Ref] = []
            if marker is not None:
                note = notes.get(marker)
                if note is None:
                    errors.append(f"Q{number}: marker {marker} has no proof note")
                else:
                    found = refs_mod.scan(note, VERSE_PREFIX)
                    if not found:
                        errors.append(
                            f"Q{number}: proof note {marker} yielded no reference "
                            f"from {note[:70]!r}"
                        )
            clause["proofs"] = [ref_json(r) for r in found]
            clause["secondaryProofs"] = []

        questions.append({
            "number": number,
            "divisionId": division_for(number),
            "question": question_text,
            "answer": answer,
            "clauses": clause_list,
        })

    # The strongest check available: superscripts run 1..N unbroken, so any
    # enumeration mistaken for a marker, or any marker missed, breaks the run.
    expected = list(range(1, len(seen_markers) + 1))
    if seen_markers != expected:
        for index, (got, want) in enumerate(zip(seen_markers, expected)):
            if got != want:
                errors.append(
                    f"marker sequence breaks at position {index}: got {got}, expected {want}"
                )
                break
        else:
            errors.append(
                f"marker run is {len(seen_markers)} long, expected {len(expected)}"
            )

    unused = set(notes) - set(seen_markers)
    if unused:
        errors.append(f"{len(unused)} proof notes match no marker: {sorted(unused)[:10]}")

    if errors:
        print(f"FAILED with {len(errors)} problem(s):", file=sys.stderr)
        for err in errors[:25]:
            print(f"  {err}", file=sys.stderr)
        if len(errors) > 25:
            print(f"  ... and {len(errors) - 25} more", file=sys.stderr)
        return 1

    document = {
        "catechism": {
            "id": "wlc",
            "name": "Westminster Larger Catechism",
            "yearAdopted": 1648,
            "questionCount": len(questions),
            "textLicense": "Public domain (text approved 1648)",
            "translation": "World English Bible",
            "translationLicense": "Public domain",
            "versePrefix": VERSE_PREFIX,
            "source": "sources/wlc-1648.txt",
        },
        "divisions": [
            {"id": d, "title": t, "firstQuestion": f, "lastQuestion": l}
            for d, t, f, l in DIVISIONS
        ],
        "questions": questions,
    }

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")

    clause_count = sum(len(q["clauses"]) for q in questions)
    proof_count = sum(len(c["proofs"]) for q in questions for c in q["clauses"])
    print(f"OK  {len(questions)} questions, {clause_count} clauses")
    print(f"    {len(seen_markers)} proof markers, {proof_count} references")
    print(f"    -> {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
