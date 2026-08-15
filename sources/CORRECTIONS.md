# Corrections to the source text

Every edit made to `wsc-1647.txt` after download, so the file's provenance
stays auditable. The rule: fix the source, document it here, never work around
it in the parser -- a parser workaround hides the problem from the next reader.

Source: <https://gist.github.com/lojic/4ebec7df210093bf15f1>
"The original text of 1647, with the Assembly's proof texts."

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
