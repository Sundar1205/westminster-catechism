# Corrections to the source text

Every edit made to a source file after download, so provenance stays auditable.
The rule: fix the source, document it here, never work around it in the parser
-- a parser workaround hides the problem from the next reader.

**Shorter Catechism** — `wsc-1647.txt`, from
<https://gist.github.com/lojic/4ebec7df210093bf15f1>, "the original text of
1647, with the Assembly's proof texts".

**Larger Catechism** — `wlc-1648.txt`, extracted with `pdftotext -layout` from
the Free Presbyterian Church of Scotland's edition,
<https://www.freepresbyterian.org/uploads/Larger_Catechism.pdf>, "approved anno
1648 ... with the proofs from the Scripture".

---

## Q93 — duplicate proof marker

**Line 940.** Both clauses of the answer carried marker `(2)`:

```
The sacraments of the New Testament are, Baptism,(2) and the Lord's
supper.(2)

(1) Matt. 28:19.
(2) Matt. 26:26-28.
```

Proof `(1)` is Matthew 28:19, the baptismal formula of the Great Commission,
and proof `(2)` is Matthew 26:26-28, the institution of the Supper. The first
marker therefore belongs to "Baptism" and is a typo for `(1)`.

Changed the first `(2)` to `(1)`. Proof line `(1)` was otherwise orphaned and
the Baptism clause would have shown the Lord's Supper's proof text.

*Verify against a printed edition before release.*

---

## Q99 — malformed proof marker

**Line 1046.** The first clause carried marker `(12)`:

```
The whole word of God is of use to direct us in prayer;(12) but the
special rule of direction is that form of prayer which Christ taught
his disciples, commonly called The Lord's prayer.(2)

(1) I John 5:14.
(2) Matt. 6:9-13. Cf. Luke 11:2-4.
```

There is no proof `(12)`, and proof `(1)` — I John 5:14, on confidence that God
hears prayer made according to his will — belongs to the first clause. The
marker is a typo for `(1)`.

Changed `(12)` to `(1)`.

*Verify against a printed edition before release.*

---

## WLC Q127 — superscript extracted with a leading space

**Line 1068.** The PDF extraction separated one proof marker from the word it
belongs to:

```
A. The honour which inferiors owe to their superiors is, all due reverence in
heart,658 word, 659
and behaviour;660
```

Every other marker in the document is attached to the preceding character, which
is how the parser tells markers apart from the enumerations inside answers
("these rules are to be observed: 1. That the law is perfect"). With the space
present, `659` was read as `59` and the run 1..1303 broke.

Changed `word, 659` to `word,659`.

This is an extraction artefact rather than an error in the printed edition, and
it was the only one — the marker run is otherwise unbroken from 1 to 1303, which
is what the build asserts.
