"""Turns the 1647 Shorter Catechism into structured JSON.

The Assembly numbered each proof text to a specific clause of the answer --
"Man's chief end is to glorify God,(1) and to enjoy him for ever.(2)" -- so the
clause boundaries the app needs for cloze drilling and clause-level proof texts
are already authored in the source. This script preserves those boundaries
rather than guessing at them with sentence splitting.

Usage:  python3 pipeline/parse_wsc.py
Writes: out/wsc.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import gaps
import refs as refs_mod

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "sources" / "wsc-1647.txt"
OUTPUT = ROOT / "out" / "wsc.json"

VERSE_PREFIX = "b:"  # matches HiddenWord's AppLanguage.ENGLISH.versePrefix

QUESTION_START = re.compile(r"^(\d+)\.\s+(.*)$")
PROOF_START = re.compile(r"^\((\d+)\)\s*(.*)$")
MARKER = re.compile(r"\s*\((\d+)\)")
# Secondary proofs sit in brackets: "(1) I Cor. 10:31. [ Ps 86; Is 60:21 ]"
BRACKETED = re.compile(r"\[([^\]]*)\]")

DIVISIONS = [
    ("intro",  "Man's chief end and the rule of Scripture",   1,   3),
    ("god",    "What man is to believe concerning God",       4,  38),
    ("duty",   "The duty God requires: the moral law",       39,  84),
    ("means",  "The outward means: Word and sacraments",     85,  97),
    ("prayer", "Prayer, and the Lord's Prayer expounded",    98, 107),
]


def division_for(number: int) -> str:
    for div_id, _title, first, last in DIVISIONS:
        if first <= number <= last:
            return div_id
    raise ValueError(f"question {number} falls outside every division")


def split_blocks(text: str) -> list[tuple[int, list[str]]]:
    """Splits the file into (question number, lines) blocks."""
    blocks: list[tuple[int, list[str]]] = []
    current: tuple[int, list[str]] | None = None

    for line in text.splitlines():
        match = QUESTION_START.match(line)
        if match:
            if current:
                blocks.append(current)
            current = (int(match.group(1)), [match.group(2)])
        elif current:
            current[1].append(line)

    if current:
        blocks.append(current)
    return blocks


def partition(lines: list[str]) -> tuple[str, str, list[str]]:
    """Separates a block into question text, answer text, and proof lines.

    Paragraphs are blank-line separated; the first is the question, the last
    group of "(n) ..." lines are the proofs, and everything between is answer.
    """
    paragraphs: list[list[str]] = [[]]
    for line in lines:
        if line.strip():
            paragraphs[-1].append(line.strip())
        elif paragraphs[-1]:
            paragraphs.append([])
    paragraphs = [p for p in paragraphs if p]

    if len(paragraphs) < 2:
        raise ValueError("expected at least a question and an answer")

    question = " ".join(paragraphs[0])

    answer_parts: list[str] = []
    proof_lines: list[str] = []
    for para in paragraphs[1:]:
        if PROOF_START.match(para[0]):
            # Proof paragraphs may wrap; each "(n)" starts a new reference.
            for line in para:
                if PROOF_START.match(line):
                    proof_lines.append(line)
                elif proof_lines:
                    proof_lines[-1] += " " + line
                else:
                    raise ValueError(f"orphan proof continuation: {line!r}")
        else:
            answer_parts.append(" ".join(para))

    if not answer_parts:
        raise ValueError("no answer text found")
    return question, " ".join(answer_parts), proof_lines


def split_clauses(answer: str) -> tuple[str, list[dict]]:
    """Removes the (n) markers, returning the clean answer and clause spans.

    Every clause satisfies clean[start:end] == text, so the app can highlight a
    clause in the full answer without re-deriving offsets.
    """
    clean_parts: list[str] = []
    clauses: list[dict] = []
    cursor = 0
    position = 0

    def add(segment: str, marker: int | None) -> None:
        nonlocal position
        start = position
        clean_parts.append(segment)
        position += len(segment)
        # Pull the start past the whitespace and punctuation the previous
        # clause ended on, so a clause reads as a phrase rather than ", and...".
        offset = 0
        while offset < len(segment) and segment[offset] in " ,;:":
            offset += 1
        clauses.append({"marker": marker, "start": start + offset, "end": position})

    for match in MARKER.finditer(answer):
        add(answer[cursor:match.start()], int(match.group(1)))
        cursor = match.end()

    trailing = answer[cursor:]
    if trailing.strip():
        add(trailing, None)

    clean = "".join(clean_parts)
    for clause in clauses:
        clause["text"] = clean[clause["start"]:clause["end"]].strip()
        clause["end"] = clause["start"] + len(clause["text"])
    return clean, [c for c in clauses if c["text"]]


def parse_proofs(proof_lines: list[str], number: int) -> dict[int, dict]:
    """Parses proof lines into {marker: {primary: [...], secondary: [...]}}."""
    parsed: dict[int, dict] = {}

    for line in proof_lines:
        match = PROOF_START.match(line)
        if not match:
            raise ValueError(f"Q{number}: not a proof line: {line!r}")
        marker = int(match.group(1))
        body = match.group(2)

        secondary_text = " ".join(BRACKETED.findall(body))
        primary_text = BRACKETED.sub("", body).strip()

        try:
            primary = refs_mod.parse_line(primary_text, VERSE_PREFIX)
            secondary = (
                refs_mod.parse_line(secondary_text, VERSE_PREFIX)
                if secondary_text.strip() else []
            )
        except refs_mod.ParseError as exc:
            raise ValueError(f"Q{number} proof ({marker}): {exc}") from exc

        parsed[marker] = {"primary": primary, "secondary": secondary}

    return parsed


def ref_json(ref: refs_mod.Ref) -> dict:
    out = {"display": ref.display, "book": ref.book, "chapter": ref.chapter}
    if ref.whole_chapter:
        out["wholeChapter"] = True
    else:
        out["verseIds"] = ref.verse_ids
    if ref.comparison:
        out["comparison"] = True
    if ref.is_title:
        out["psalmTitle"] = True
    absent = [v for v in ref.verse_ids if gaps.is_known_gap(v)]
    if absent:
        # The app should show the reference with a note rather than a blank.
        out["missingInTranslation"] = absent
    return out


def main() -> int:
    text = SOURCE.read_text(encoding="utf-8")
    blocks = split_blocks(text)

    questions = []
    errors: list[str] = []
    total_primary = total_secondary = 0

    for number, lines in blocks:
        try:
            question_text, answer_raw, proof_lines = partition(lines)
            answer, clauses = split_clauses(answer_raw)
            proofs = parse_proofs(proof_lines, number)

            markers_in_answer = {c["marker"] for c in clauses if c["marker"]}
            missing = markers_in_answer - set(proofs)
            unused = set(proofs) - markers_in_answer
            if missing:
                errors.append(f"Q{number}: markers {sorted(missing)} have no proof line")
            if unused:
                errors.append(f"Q{number}: proof lines {sorted(unused)} match no marker")

            for clause in clauses:
                entry = proofs.get(clause["marker"], {"primary": [], "secondary": []})
                clause["proofs"] = [ref_json(r) for r in entry["primary"]]
                clause["secondaryProofs"] = [ref_json(r) for r in entry["secondary"]]
                total_primary += len(entry["primary"])
                total_secondary += len(entry["secondary"])
                clause.pop("marker")

            questions.append({
                "number": number,
                "divisionId": division_for(number),
                "question": question_text,
                "answer": answer,
                "clauses": clauses,
            })
        except (ValueError, refs_mod.ParseError) as exc:
            errors.append(f"Q{number}: {exc}")

    if errors:
        print(f"FAILED with {len(errors)} problem(s):", file=sys.stderr)
        for err in errors:
            print(f"  {err}", file=sys.stderr)
        return 1

    if len(questions) != 107:
        print(f"FAILED: parsed {len(questions)} questions, expected 107", file=sys.stderr)
        return 1

    document = {
        "catechism": {
            "id": "wsc",
            "name": "Westminster Shorter Catechism",
            "yearAdopted": 1647,
            "questionCount": len(questions),
            "textLicense": "Public domain (original text of 1647)",
            "translation": "World English Bible",
            "translationLicense": "Public domain",
            "versePrefix": VERSE_PREFIX,
            "source": "sources/wsc-1647.txt",
        },
        "divisions": [
            {"id": d, "title": t, "firstQuestion": f, "lastQuestion": l}
            for d, t, f, l in DIVISIONS
        ],
        "questions": questions,
    }

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")

    clauses = sum(len(q["clauses"]) for q in questions)
    print(f"OK  {len(questions)} questions, {clauses} clauses")
    print(f"    {total_primary} primary proofs, {total_secondary} secondary")
    print(f"    -> {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
