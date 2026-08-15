"""Checks out/wsc.json against the Bible file the app actually ships.

A proof reference that doesn't resolve renders as blank space in the app -- the
question looks fine, the warrant is just missing. So every verse ID is checked
against web_bible.txt here, at build time, rather than discovered by a user.

Also re-checks the clause span invariant (answer[start:end] == text), which the
memoriser relies on to highlight a clause inside the full answer.

Usage:  python3 pipeline/validate.py [path/to/web_bible.txt]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import gaps

ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = [ROOT / "out" / "wsc.json", ROOT / "out" / "wlc.json"]
DEFAULT_BIBLE = Path(
    "/Users/rocky/Desktop/HiddenWord-Android/app/src/main/assets/web_bible.txt"
)
VERSE_PREFIX = "b:"


def load_bible(path: Path) -> tuple[set[str], dict[tuple[str, int], int]]:
    """Returns the set of verse IDs and a {(book, chapter): verse count} map."""
    ids: set[str] = set()
    chapter_lengths: dict[tuple[str, int], int] = defaultdict(int)

    with path.open(encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("|", 3)
            if len(parts) != 4:
                continue
            book, chapter, verse = parts[0], parts[1], parts[2]
            if not (chapter.isdigit() and verse.isdigit()):
                continue
            ids.add(f"{VERSE_PREFIX}{book}.{int(chapter)}.{int(verse)}")
            key = (book, int(chapter))
            chapter_lengths[key] = max(chapter_lengths[key], int(verse))

    return ids, dict(chapter_lengths)


def check(document: dict, verse_ids: set[str], chapter_lengths: dict) -> dict:
    """Validates one catechism document; returns a report."""
    missing_verses: list[str] = []
    missing_chapters: list[str] = []
    bad_spans: list[str] = []
    known_gaps: list[str] = []
    resolved = 0
    whole_chapters = 0

    for question in document["questions"]:
        number = question["number"]
        answer = question["answer"]

        for index, clause in enumerate(question["clauses"], start=1):
            span = answer[clause["start"]:clause["end"]]
            if span != clause["text"]:
                bad_spans.append(
                    f"Q{number} clause {index}: span {span!r} != text {clause['text']!r}"
                )

            for key in ("proofs", "secondaryProofs"):
                for ref in clause[key]:
                    if ref.get("wholeChapter"):
                        whole_chapters += 1
                        if (ref["book"], ref["chapter"]) not in chapter_lengths:
                            missing_chapters.append(
                                f"Q{number} clause {index}: {ref['display']}"
                            )
                        continue
                    for verse_id in ref["verseIds"]:
                        if verse_id in verse_ids:
                            resolved += 1
                        elif gaps.is_known_gap(verse_id):
                            known_gaps.append(
                                f"Q{number} clause {index}: {ref['display']} -> {verse_id}"
                            )
                        else:
                            missing_verses.append(
                                f"Q{number} clause {index}: {ref['display']} -> {verse_id}"
                            )

    return {
        "problems": missing_verses + missing_chapters + bad_spans,
        "resolved": resolved,
        "whole_chapters": whole_chapters,
        "known_gaps": known_gaps,
    }


def main() -> int:
    bible_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_BIBLE
    if not bible_path.exists():
        print(f"Bible file not found: {bible_path}", file=sys.stderr)
        return 2

    verse_ids, chapter_lengths = load_bible(bible_path)
    status = 0

    for path in DOCUMENTS:
        if not path.exists():
            print(f"SKIP {path.name} (not built)")
            continue

        document = json.loads(path.read_text(encoding="utf-8"))
        report = check(document, verse_ids, chapter_lengths)
        name = document["catechism"]["name"]

        if report["problems"]:
            problems = report["problems"]
            print(f"FAILED {name}: {len(problems)} problem(s)", file=sys.stderr)
            for problem in problems[:40]:
                print(f"  {problem}", file=sys.stderr)
            if len(problems) > 40:
                print(f"  ... and {len(problems) - 40} more", file=sys.stderr)
            status = 1
            continue

        questions = len(document["questions"])
        clauses = sum(len(q["clauses"]) for q in document["questions"])
        print(f"OK  {name}")
        print(f"    {questions} questions, {clauses} clauses, all spans valid")
        print(f"    {report['resolved']} verse references resolve against {bible_path.name}")
        print(f"    {report['whole_chapters']} whole-chapter references, all present")

        for gap in report["known_gaps"]:
            print(f"    note: {gap}")
            print(f"          {gaps.reason(gap.split(' -> ')[-1])}")

    return status


if __name__ == "__main__":
    raise SystemExit(main())
