# Westminster catechism content

Turns the Westminster Shorter Catechism into structured JSON for the app, with
every scripture proof resolved to a verse ID that HiddenWord's bundled World
English Bible can actually look up.

```bash
./build.sh
```

Writes `out/wsc.json`. The build fails rather than emitting partial content.

## Why clauses

The Assembly numbered each proof text to a specific clause of the answer:

```
Man's chief end is to glorify God,(1) and to enjoy him for ever.(2)

(1) I Cor. 10:31; Rom. 11:36.
(2) Ps. 73:25-28.
```

So the clause boundaries the app needs for cloze drilling and clause-level proof
texts are already authored in the 1647 text. The pipeline preserves them instead
of guessing with sentence splitting. Question 4 is the clearest case — nine
clauses, nine separate proofs:

| Clause | Proof |
| --- | --- |
| God is a Spirit | John 4:24 |
| infinite | Job 11:7-9 |
| eternal | Psalm 90:2 |
| and unchangeable | James 1:17 |
| … | … |

## Verse IDs match HiddenWord

References resolve to `b:Book.Chapter.Verse`, the scheme in
`FullBible.kt` (`AppLanguage.ENGLISH.versePrefix` + `BibleVerse.id`), using the
book names in `web_bible.txt` — `Psalm`, not `Psalms`; `1 Corinthians`, not
`I Cor.`. A verse ID from this pipeline can be passed straight to
`BibleText.find()`.

This is **not** OSIS. An earlier draft of the scope proposed OSIS; matching the
existing app is worth more than matching a standard nothing here uses.

Each clause carries `start`/`end` offsets into the clean answer, and
`answer[start:end] == text` holds for every clause — so the memoriser can
highlight a clause inside the full answer without re-deriving offsets.
`validate.py` re-checks that invariant on every build.

## Output shape

```jsonc
{
  "catechism": { "id": "wsc", "questionCount": 107, "versePrefix": "b:", ... },
  "divisions": [ { "id": "intro", "firstQuestion": 1, "lastQuestion": 3 }, ... ],
  "questions": [{
    "number": 1,
    "divisionId": "intro",
    "question": "What is the chief end of man?",
    "answer": "Man's chief end is to glorify God, and to enjoy him for ever.",
    "clauses": [{
      "start": 0, "end": 34,
      "text": "Man's chief end is to glorify God,",
      "proofs": [{
        "display": "1 Corinthians 10:31",
        "book": "1 Corinthians", "chapter": 10,
        "verseIds": ["b:1 Corinthians.10.31"]
      }],
      "secondaryProofs": [ /* the bracketed references in the source */ ]
    }]
  }]
}
```

Optional flags on a proof: `wholeChapter` (a chapter cited with no verse, six in
the corpus), `comparison` (introduced by "Cf."), `psalmTitle` (a superscription),
`missingInTranslation` (see below).

## Current state

107 questions · 237 clauses · 397 primary proofs · 9 secondary · 711 verse
references, all resolving.

## Two things to know

**The source had two typos.** Q93 marked both clauses `(2)`, which would have
shown the Lord's Supper's proof text against Baptism; Q99 had a marker `(12)`
with no matching proof. Both are fixed in `sources/wsc-1647.txt` and recorded in
`sources/CORRECTIONS.md`. Both are worth checking against a printed edition
before release.

**Acts 8:37 is not in the World English Bible.** The Assembly cited the
Authorised Version, which follows the Textus Receptus; WEB follows a critical
text that omits the verse, so the numbering skips from 8:36 to 8:38. It is cited
at Q95, on who may be baptised. The reference is flagged `missingInTranslation`
rather than dropped, so the app can show a note instead of a blank line.
`pipeline/gaps.py` holds the list and the reasoning. Shipping the KJV instead
would close the gap, at the cost of WEB's modern language.

## Layout

```
sources/wsc-1647.txt     the 1647 text with the Assembly's proof texts
sources/CORRECTIONS.md   every edit made to the source, and why
pipeline/parse_wsc.py    source -> out/wsc.json
pipeline/refs.py         scripture reference notation -> verse IDs
pipeline/books.py        1647 abbreviations -> web_bible.txt book names
pipeline/gaps.py         verses WEB does not contain
pipeline/validate.py     checks every reference against web_bible.txt
```

Source text: <https://gist.github.com/lojic/4ebec7df210093bf15f1> — the original
text of 1647 with the Assembly's own proof texts, not the Orthodox Presbyterian
Church's 1978 selection, which is a separate editorial work.

## Not done yet

The Larger Catechism. Its 196 questions need a separate source and its answers
run to paragraphs, so the clause model will need checking against a few long
answers before committing to it.
