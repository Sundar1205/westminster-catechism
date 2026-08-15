# Westminster catechism content

**Read it here: https://sundar1205.github.io/westminster-catechism/**

Turns the Westminster Shorter and Larger Catechisms into structured JSON for the
app, with every scripture proof resolved to a verse ID that HiddenWord's bundled
World English Bible can actually look up.

```bash
./build.sh          # parse + validate -> out/*.json
./build.sh --site   # and generate the website -> docs/
```

The build fails rather than emitting partial content.

| | Questions | Clauses | References | Median clause | Median answer |
| --- | --- | --- | --- | --- | --- |
| Shorter (1647) | 107 | 237 | 711 | 63 chars | 168 chars |
| Larger (1648) | 196 | 1,318 | 3,927 | 40 chars | 329 chars |

## Why clauses

The Assembly numbered each proof text to a specific clause of the answer:

```
Man's chief end is to glorify God,(1) and to enjoy him for ever.(2)

(1) I Cor. 10:31; Rom. 11:36.
(2) Ps. 73:25-28.
```

So the clause boundaries the app needs for cloze drilling and clause-level proof
texts are already authored in the 1647 text. The pipeline preserves them instead
of guessing with sentence splitting. Shorter Catechism 4 is the clearest case —
nine clauses, nine separate proofs:

| Clause | Proof |
| --- | --- |
| God is a Spirit | John 4:24 |
| infinite | Job 11:7-9 |
| eternal | Psalm 90:2 |
| and unchangeable | James 1:17 |
| … | … |

**This is what makes the Larger Catechism tractable.** Its answers are
paragraphs — Larger Catechism 145 runs 1,786 characters — so the plan had been to
check whether the clause model survived them at all. It does, and comfortably:
Q145 carries 46 marked clauses, and the median clause across the whole Larger
Catechism is *shorter* than the Shorter Catechism's (40 characters against 63).
The divines marked densely enough that even a paragraph answer decomposes into
phrase-length pieces. Drilling a clause at a time is viable for both books; only
whole-answer recitation is out of reach for the Larger.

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

Optional flags on a proof: `wholeChapter` (a chapter cited with no verse, 18
across both books), `comparison` (introduced by "Cf."), `psalmTitle` (a
superscription), `relocated` and `missingInTranslation` (see below).

## Where the two texts differ

The sources are unrelated editions and need separate parsers, though they share
everything below `clauses.py`.

| | Shorter | Larger |
| --- | --- | --- |
| Marker | `(1)` inline | superscript digit, `God,1` |
| Numbering | restarts each question | runs 1–1303 across the book |
| Proofs | a reference list per question | a numbered section with full KJV text |
| References | abbreviated, `II Tim. 1:13` | full names, `2 Timothy 1:13` |

Because the Larger Catechism's proofs are printed *inside* quoted scripture, its
references are found by scanning prose (`refs.scan`) rather than splitting a
list. The check that keeps that honest is the marker run: superscripts must form
the unbroken sequence 1..1303, so a missed marker or a mis-read enumeration
fails the build.

## Three things to know

**Both sources had errors.** Shorter Q93 marked two clauses `(2)`, which would
have shown the Lord's Supper's proof text against Baptism; Shorter Q99 had a
marker `(12)` with no matching proof; Larger Q127 had a superscript extracted
with a leading space, which broke the marker run. All three are fixed in the
source files and recorded in `sources/CORRECTIONS.md`, and all are worth
checking against a printed edition before release.

**Acts 8:37 is not in the World English Bible.** The Assembly cited the
Authorised Version, which follows the Textus Receptus; WEB follows a critical
text that omits the verse, so the numbering skips 8:36 to 8:38. It is cited
three times — Shorter Q95, Larger Q155 and Q166 — always on who may be baptised.
Flagged `missingInTranslation` rather than dropped, so the app can show a note
instead of a blank line.

**The Romans doxology is renumbered, not missing.** WEB places it at Romans
14:24-26 where the Authorised Version has 16:25-27. References to it carry
`relocated`, keeping `display` as the Assembly's citation while `verseIds` point
where WEB actually holds the text — so the reader sees "Romans 16:27" and gets
the right verse. `pipeline/gaps.py` holds both lists.

## Where the output goes

**The app.** `out/*.json` are copied into HiddenWord's `app/src/main/assets/`,
loaded by `data/Catechism.kt`, and browsed from the Catechism tab. An answer
joins the memory list under a `c:wsc.1` style ID, so the existing spaced
repetition drills it with the same four modes it uses for verses — nothing in
`MemoryStore` is catechism-specific.

**The website.** `pipeline/build_site.py` generates `docs/` from the same JSON.
The verses each catechism cites are embedded in its page (93 KB for the Shorter,
412 KB for the Larger, deduplicated), so the site makes no external requests and
works from a `file://` path with no server. `docs/` is what GitHub Pages serves, so publishing is: build, commit, push.

## Layout

```
sources/wsc-1647.txt     the 1647 text with the Assembly's proof texts
sources/wlc-1648.txt     the 1648 text, extracted from the FPC edition's PDF
sources/CORRECTIONS.md   every edit made to a source, and why
pipeline/parse_wsc.py    Shorter Catechism -> out/wsc.json
pipeline/parse_wlc.py    Larger Catechism  -> out/wlc.json
pipeline/clauses.py      splits an answer at its proof markers
pipeline/refs.py         scripture reference notation -> verse IDs
pipeline/books.py        book names and abbreviations -> web_bible.txt names
pipeline/gaps.py         verses WEB omits or renumbers
pipeline/validate.py     checks every reference against web_bible.txt
pipeline/build_site.py   out/*.json -> docs/
```

Neither source uses the Orthodox Presbyterian Church's 1978 proof-text
selection, which is a separate editorial work with its own copyright. Both carry
the Assembly's own proofs.

A machine-readable OPC-derived dataset exists and was rejected for this reason,
and for two others: it carries no inline clause markers at all, so proof-to-
clause attachment would have to be guessed; and it ships a modernised text
alongside the original in 180 of its 196 entries.

## Not done yet

Proofreading both texts against printed editions. The three errors found so far
were structural, so the build caught them — wording errors will not surface that
way.
