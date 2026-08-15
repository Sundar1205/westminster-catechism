"""Builds a static website from the same JSON the app ships.

One source of truth: the site is generated from out/*.json, so a correction to a
source text reaches the app and the website in the same build.

The verses each catechism cites are embedded in its page -- 93 KB for the
Shorter, 412 KB for the Larger, deduplicated -- which is small enough to be
worth avoiding a fetch for. The site therefore has no external requests at all
and works from a file:// path, off a USB stick, or on a phone with no signal.

Usage:  python3 pipeline/build_site.py
Writes: docs/

Named docs/ rather than site/ because GitHub Pages will serve a branch's root
or its docs/ folder and nothing else -- so this is the one output path that
needs no deploy step at all: build, commit, push.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
BIBLE = Path(
    "/Users/rocky/Desktop/HiddenWord-Android/app/src/main/assets/web_bible.txt"
)

PAGES = [
    ("wsc", "shorter.html", "Shorter Catechism"),
    ("wlc", "larger.html", "Larger Catechism"),
]


def load_bible() -> dict[str, str]:
    verses: dict[str, str] = {}
    with BIBLE.open(encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("|", 3)
            if len(parts) == 4 and parts[1].isdigit() and parts[2].isdigit():
                verses[f"b:{parts[0]}.{int(parts[1])}.{int(parts[2])}"] = parts[3]
    return verses


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def proof_html(proof: dict) -> str:
    """One proof reference as a <details> the reader can open for the text."""
    ids = proof.get("verseIds", [])
    classes = ["proof"]
    if proof.get("comparison"):
        classes.append("compare")

    label = esc(proof["display"])
    if proof.get("comparison"):
        label = f"cf. {label}"

    if proof.get("wholeChapter"):
        body = '<p class="note">The whole chapter is cited.</p>'
    elif proof.get("missingInTranslation"):
        body = (
            '<p class="note">Not in the World English Bible, which follows a '
            "different text here. The Assembly cited the Authorised Version.</p>"
        )
    else:
        body = ""

    note = ""
    if proof.get("relocated"):
        note = (
            '<p class="note">The World English Bible numbers this passage '
            "differently; the text shown is the passage cited.</p>"
        )

    return (
        f'<details class="{" ".join(classes)}" data-verses="{esc(",".join(ids))}">'
        f"<summary>{label}</summary>"
        f'<div class="verses">{body}{note}</div>'
        f"</details>"
    )


def question_html(question: dict, prefix: str = "") -> str:
    """One question. `prefix` keeps ids unique when both books share a page."""
    number = question["number"]
    anchor = f"{prefix}q{number}"
    parts = [
        f'<article class="qa" id="{anchor}" data-n="{number}">',
        f'<h3><span class="num">{number}</span> {esc(question["question"])}</h3>',
        f'<p class="answer">{esc(question["answer"])}</p>',
    ]

    clauses = [c for c in question["clauses"] if c["proofs"] or c.get("secondaryProofs")]
    # Where the whole answer is a single clause, naming it again above its
    # proofs just prints the answer twice.
    label_clauses = len(question["clauses"]) > 1

    if clauses:
        parts.append('<div class="proofs">')
        for clause in clauses:
            parts.append('<div class="clause">')
            if label_clauses:
                parts.append(f'<p class="clause-text">{esc(clause["text"])}</p>')
            parts.append('<div class="refs">')
            for proof in clause["proofs"]:
                parts.append(proof_html(proof))
            for proof in clause.get("secondaryProofs", []):
                parts.append(proof_html(proof))
            parts.append("</div></div>")
        parts.append("</div>")

    parts.append(f'<a class="permalink" href="#{anchor}">#{number}</a>')
    parts.append("</article>")
    return "".join(parts)


def page_html(document: dict, title: str, verses: dict[str, str]) -> str:
    meta = document["catechism"]
    questions = document["questions"]

    cited: dict[str, str] = {}
    for question in questions:
        for clause in question["clauses"]:
            for proof in clause["proofs"] + clause.get("secondaryProofs", []):
                for verse_id in proof.get("verseIds", []):
                    if verse_id in verses:
                        cited[verse_id] = verses[verse_id]

    divisions = {d["id"]: d for d in document["divisions"]}
    nav = "".join(
        f'<a href="#{d["id"]}">{esc(d["title"])} '
        f'<span class="range">{d["firstQuestion"]}–{d["lastQuestion"]}</span></a>'
        for d in document["divisions"]
    )

    body: list[str] = []
    current = None
    for question in questions:
        if question["divisionId"] != current:
            if current is not None:
                body.append("</section>")
            current = question["divisionId"]
            division = divisions[current]
            body.append(f'<section class="division" id="{current}">')
            body.append(
                f'<h2>{esc(division["title"])}'
                f'<span class="range">{division["firstQuestion"]}–'
                f'{division["lastQuestion"]}</span></h2>'
            )
        body.append(question_html(question))
    if current is not None:
        body.append("</section>")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(meta["name"])} ({meta["yearAdopted"]}), with the Assembly's scripture proofs in the World English Bible.">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="page-head">
  <a class="back" href="index.html">Westminster Standards</a>
  <h1>{esc(meta["name"])}</h1>
  <p class="sub">{meta["yearAdopted"]} &middot; {meta["questionCount"]} questions &middot;
     proofs shown in the World English Bible</p>
  <input id="search" type="search" placeholder="Search the questions, or type a number"
         autocomplete="off" aria-label="Search">
  <p id="count" class="count" hidden></p>
</header>

<nav class="divisions">{nav}</nav>

<main id="content">
{"".join(body)}
</main>

<footer>
  <p>{esc(meta["name"])}, {meta["yearAdopted"]}. Public domain.
     Scripture from the <a href="https://worldenglish.bible/">World English Bible</a>,
     also public domain.</p>
</footer>

<script id="verses" type="application/json">{json.dumps(cited, ensure_ascii=False)}</script>
<script src="app.js"></script>
</body>
</html>
"""


def index_html(documents: list[tuple[dict, str, str]]) -> str:
    cards = []
    for document, filename, short in documents:
        meta = document["catechism"]
        clauses = sum(len(q["clauses"]) for q in document["questions"])
        cards.append(f"""
      <a class="card" href="{filename}">
        <h2>{esc(short)}</h2>
        <p class="year">{meta["yearAdopted"]}</p>
        <p>{meta["questionCount"]} questions, {clauses} clauses, each with the
           scripture the Assembly gave for it.</p>
        <span class="go">Read &rarr;</span>
      </a>""")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Westminster Catechisms</title>
<meta name="description" content="The Westminster Shorter and Larger Catechisms with the Assembly's own scripture proofs, readable in full.">
<link rel="stylesheet" href="style.css">
</head>
<body class="home">
<header class="page-head">
  <h1>The Westminster Catechisms</h1>
  <p class="sub">Agreed by the Assembly of Divines at Westminster, and approved by
     the General Assembly of the Church of Scotland in 1648. Set out here in full,
     with every scripture proof the divines attached to it.</p>
</header>

<main>
  <div class="cards">{"".join(cards)}</div>

  <section class="about">
    <h2>About the proofs</h2>
    <p>The Assembly keyed each proof text to a particular clause of an answer,
       not to the answer as a whole. That structure is kept here: the proofs sit
       beneath the words they were given for, and open to show the passage.</p>
    <p>Scripture is quoted from the World English Bible. Where it numbers a
       passage differently from the Authorised Version the divines used, the
       citation stays as they wrote it and the text shown is the passage they
       meant. Where a verse is absent from it altogether, the reference says so
       rather than showing nothing.</p>

    <h2>Copying</h2>
    <p>Both catechisms are public domain, and so is the World English Bible.
       Nothing on this site needs permission to reuse.</p>
  </section>
</main>

<footer>
  <p>Texts public domain. Scripture from the
     <a href="https://worldenglish.bible/">World English Bible</a>.</p>
</footer>
</body>
</html>
"""


STYLE = """/* Generated by pipeline/build_site.py */

:root {
  --paper:      #EDEFF2;
  --surface:    #F7F8FA;
  --surface-2:  #E4E8ED;
  --ink:        #141C26;
  --ink-2:      #4A5765;
  --ink-3:      #6E7B89;
  --rule:       #C9D0D8;
  --rule-soft:  #DDE2E8;
  --accent:     #24487D;

  --serif: "Iowan Old Style", "Hoefler Text", "Palatino Linotype", Palatino, Georgia, serif;
  --sans: "Avenir Next", "Helvetica Neue", system-ui, -apple-system, sans-serif;
  --measure: 42rem;
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --paper: #0E141B; --surface: #161E27; --surface-2: #1E2833;
    --ink: #E2E8EE; --ink-2: #A3B0BD; --ink-3: #7C8996;
    --rule: #2A3641; --rule-soft: #212B35; --accent: #86AEE0;
  }
}

:root[data-theme="dark"] {
  --paper: #0E141B; --surface: #161E27; --surface-2: #1E2833;
  --ink: #E2E8EE; --ink-2: #A3B0BD; --ink-3: #7C8996;
  --rule: #2A3641; --rule-soft: #212B35; --accent: #86AEE0;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  padding: 0 1.25rem 5rem;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--serif);
  font-size: 1.0625rem;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}

a { color: var(--accent); text-underline-offset: 2px; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; border-radius: 2px; }

.page-head {
  max-width: var(--measure);
  margin: 0 auto;
  padding: 3rem 0 1.5rem;
  border-bottom: 1px solid var(--ink);
}

.back {
  font-family: var(--sans);
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ink-3);
  text-decoration: none;
  display: inline-block;
  margin-bottom: 1.25rem;
}
.back:hover { color: var(--accent); }

h1 {
  font-size: clamp(2rem, 5.5vw, 3rem);
  font-weight: 400;
  line-height: 1.08;
  letter-spacing: -0.02em;
  text-wrap: balance;
  margin: 0 0 0.75rem;
}

.sub { color: var(--ink-2); margin: 0; text-wrap: pretty; }

#search {
  width: 100%;
  margin-top: 1.75rem;
  padding: 0.7rem 0.9rem;
  font: inherit;
  font-family: var(--sans);
  font-size: 0.9375rem;
  color: var(--ink);
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 3px;
}
#search::placeholder { color: var(--ink-3); }

.count {
  font-family: var(--sans);
  font-size: 0.8125rem;
  color: var(--ink-3);
  margin: 0.6rem 0 0;
}

.divisions {
  max-width: var(--measure);
  margin: 1.5rem auto 0;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}
.divisions a {
  font-family: var(--sans);
  font-size: 0.8125rem;
  color: var(--ink-2);
  text-decoration: none;
  padding: 0.3rem 0;
  border-bottom: 1px solid var(--rule-soft);
  display: flex;
  justify-content: space-between;
  gap: 1rem;
}
.divisions a:hover { color: var(--accent); }
.range {
  font-family: var(--sans);
  font-size: 0.75rem;
  color: var(--ink-3);
  font-variant-numeric: tabular-nums;
  font-weight: 400;
}

main { max-width: var(--measure); margin: 0 auto; }

.division { padding-top: 2.5rem; }
.division h2 {
  font-family: var(--sans);
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--accent);
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: baseline;
  margin: 0 0 0.5rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid var(--rule);
}

.qa {
  position: relative;
  padding: 1.75rem 0;
  border-bottom: 1px solid var(--rule-soft);
}
.qa:target { background: var(--surface); box-shadow: 0 0 0 1rem var(--surface); border-radius: 2px; }

.qa h3 {
  font-size: 1.1875rem;
  font-weight: 600;
  line-height: 1.35;
  margin: 0 0 0.75rem;
  text-wrap: pretty;
}
.num {
  font-family: var(--sans);
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--accent);
  font-variant-numeric: tabular-nums;
  margin-right: 0.35rem;
}

.answer { margin: 0; font-size: 1.0625rem; line-height: 1.65; }

.proofs {
  margin-top: 1.1rem;
  padding-left: 0.9rem;
  border-left: 2px solid var(--rule);
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.clause-text {
  font-size: 0.9375rem;
  color: var(--ink-2);
  margin: 0 0 0.3rem;
  font-style: italic;
}

.refs { display: flex; flex-wrap: wrap; gap: 0.3rem 0.6rem; }

details.proof { font-family: var(--sans); font-size: 0.8125rem; }
details.proof summary {
  cursor: pointer;
  color: var(--accent);
  list-style: none;
  padding: 0.15rem 0;
  white-space: nowrap;
}
details.proof summary::-webkit-details-marker { display: none; }
details.proof summary:hover { text-decoration: underline; }
details.compare summary { color: var(--ink-3); }

details.proof[open] { width: 100%; }
details.proof[open] summary { font-weight: 600; white-space: normal; }

.verses {
  font-family: var(--serif);
  font-size: 0.9375rem;
  line-height: 1.55;
  color: var(--ink-2);
  background: var(--surface);
  border-radius: 3px;
  padding: 0.7rem 0.85rem;
  margin: 0.35rem 0 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.verses p { margin: 0; }
.verses .ref {
  font-family: var(--sans);
  font-size: 0.6875rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-3);
  display: block;
  margin-bottom: 0.1rem;
}
.note { font-family: var(--sans); font-size: 0.8125rem; color: var(--ink-3); }

.permalink {
  position: absolute;
  top: 1.75rem;
  right: 0;
  font-family: var(--sans);
  font-size: 0.75rem;
  color: var(--ink-3);
  text-decoration: none;
  opacity: 0;
  transition: opacity 0.15s;
}
.qa:hover .permalink, .permalink:focus { opacity: 1; }

footer {
  max-width: var(--measure);
  margin: 3rem auto 0;
  padding-top: 1.5rem;
  border-top: 1px solid var(--rule);
  font-family: var(--sans);
  font-size: 0.8125rem;
  color: var(--ink-3);
}

/* Home */
.home .page-head { border-bottom: none; }
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr));
  gap: 1rem;
  margin: 1rem 0 3rem;
}
.card {
  display: block;
  padding: 1.5rem;
  background: var(--surface);
  border: 1px solid var(--rule-soft);
  border-radius: 3px;
  text-decoration: none;
  color: var(--ink);
}
.card:hover { border-color: var(--accent); }
.card h2 { font-size: 1.375rem; font-weight: 400; margin: 0 0 0.15rem; }
.card .year {
  font-family: var(--sans); font-size: 0.75rem; letter-spacing: 0.1em;
  color: var(--ink-3); margin: 0 0 0.85rem;
}
.card p { font-size: 0.9375rem; color: var(--ink-2); margin: 0 0 1rem; }
.card .go { font-family: var(--sans); font-size: 0.8125rem; color: var(--accent); }

.about { border-top: 1px solid var(--rule); padding-top: 2rem; }
.about h2 {
  font-family: var(--sans); font-size: 0.75rem; font-weight: 700;
  letter-spacing: 0.12em; text-transform: uppercase; color: var(--accent);
  margin: 2rem 0 0.6rem;
}
.about h2:first-child { margin-top: 0; }
.about p { color: var(--ink-2); margin: 0 0 1rem; }

.hidden { display: none !important; }

@media (prefers-reduced-motion: reduce) {
  * { transition: none !important; }
}
"""

APP_JS = """// Generated by pipeline/build_site.py

// Verse text for every passage this page cites, keyed by the same
// b:Book.Chapter.Verse id the app uses. Filled in on first open so the page
// does not build three thousand paragraphs it will probably never show.
const VERSES = JSON.parse(document.getElementById('verses').textContent);

function reference(id) {
  const body = id.slice(2);
  const dot = body.lastIndexOf('.');
  const chapterDot = body.lastIndexOf('.', dot - 1);
  return body.slice(0, chapterDot) + ' ' +
         body.slice(chapterDot + 1, dot) + ':' + body.slice(dot + 1);
}

document.addEventListener('toggle', (event) => {
  const details = event.target;
  if (!details.matches('details.proof[open]') || details.dataset.filled) return;
  details.dataset.filled = '1';

  const box = details.querySelector('.verses');
  const ids = (details.dataset.verses || '').split(',').filter(Boolean);
  for (const id of ids) {
    if (!(id in VERSES)) continue;
    const p = document.createElement('p');
    const label = document.createElement('span');
    label.className = 'ref';
    label.textContent = reference(id);
    p.appendChild(label);
    p.appendChild(document.createTextNode(VERSES[id]));
    box.appendChild(p);
  }
}, true);

// Search: filter questions live, and treat a bare number as "go to question N".
const search = document.getElementById('search');
const count = document.getElementById('count');
const questions = Array.from(document.querySelectorAll('.qa'));
const sections = Array.from(document.querySelectorAll('.division'));
const nav = document.querySelector('.divisions');

const haystack = new Map(
  questions.map((q) => [q, q.textContent.toLowerCase()])
);

function apply(query) {
  const q = query.trim().toLowerCase();

  if (!q) {
    questions.forEach((el) => el.classList.remove('hidden'));
    sections.forEach((el) => el.classList.remove('hidden'));
    if (nav) nav.classList.remove('hidden');
    count.hidden = true;
    return;
  }

  if (nav) nav.classList.add('hidden');
  const number = /^\\d+$/.test(q) ? q : null;
  let shown = 0;

  // On the combined page only the catechism on screen is being searched, so
  // the count has to ignore the one that is switched off.
  const active = document.querySelector('.book:not(.hidden)');
  const inScope = (el) => !active || active.contains(el);

  for (const el of questions) {
    const match = (number
      ? el.dataset.n === number
      : haystack.get(el).includes(q));
    el.classList.toggle('hidden', !match);
    if (match && inScope(el)) shown++;
  }

  for (const section of sections) {
    const any = section.querySelector('.qa:not(.hidden)');
    section.classList.toggle('hidden', !any);
  }

  count.hidden = false;
  count.textContent = shown === 0
    ? 'No questions match.'
    : shown + (shown === 1 ? ' question' : ' questions');
}

if (search) {
  search.addEventListener('input', () => apply(search.value));
  apply(search.value);
}
"""


def single_page_html(
    documents: list[tuple[dict, str, str]],
    verses: dict[str, str],
    standalone: bool = False,
) -> str:
    """Both catechisms as one self-contained page, for publishing as an artifact.

    Same content and styling as the multi-page site; the difference is that
    everything is inlined, so the file can be handed round on its own.

    With standalone=False the page has no <head> of its own, because whatever
    publishes it supplies one. With standalone=True it is a complete document --
    which is what hosting a single file needs, since a fragment inherits no
    charset and, more visibly, no viewport, leaving phones to render it at
    desktop width.

    Either way it is emitted as pure ASCII rather than trusting the server to
    declare UTF-8: the prose is escaped to HTML entities, and the verse JSON to
    \\uXXXX escapes -- entities are *not* decoded inside a <script> block, so
    the two halves cannot share one escaping pass.
    """
    cited: dict[str, str] = {}
    sections: list[str] = []
    buttons: list[str] = []

    for index, (document, _filename, short) in enumerate(documents):
        meta = document["catechism"]
        divisions = {d["id"]: d for d in document["divisions"]}

        for question in document["questions"]:
            for clause in question["clauses"]:
                for proof in clause["proofs"] + clause.get("secondaryProofs", []):
                    for verse_id in proof.get("verseIds", []):
                        if verse_id in verses:
                            cited[verse_id] = verses[verse_id]

        buttons.append(
            f'<button class="switch{" on" if index == 0 else ""}" data-book="{meta["id"]}">'
            f'{esc(short)}<span class="yr">{meta["yearAdopted"]}</span></button>'
        )

        body: list[str] = []
        current = None
        for question in document["questions"]:
            if question["divisionId"] != current:
                if current is not None:
                    body.append("</section>")
                current = question["divisionId"]
                division = divisions[current]
                body.append(f'<section class="division">')
                body.append(
                    f'<h2>{esc(division["title"])}'
                    f'<span class="range">{division["firstQuestion"]}–'
                    f'{division["lastQuestion"]}</span></h2>'
                )
            body.append(question_html(question, prefix=f'{meta["id"]}-'))
        if current is not None:
            body.append("</section>")

        sections.append(
            f'<div class="book{"" if index == 0 else " hidden"}" data-book="{meta["id"]}">'
            f'{"".join(body)}</div>'
        )

    head = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="The Westminster Shorter and Larger Catechisms with the Assembly's own scripture proofs, readable in full.">
""" if standalone else ""

    page = f"""{head}<title>The Westminster Catechisms</title>
<style>
{STYLE}
.switcher {{ display: flex; gap: 0.5rem; margin-top: 1.75rem; }}
.switch {{
  flex: 1; font-family: var(--sans); font-size: 0.875rem; font-weight: 600;
  color: var(--ink-2); background: var(--surface); cursor: pointer;
  border: 1px solid var(--rule); border-radius: 3px; padding: 0.6rem 0.5rem;
  display: flex; flex-direction: column; gap: 0.1rem; line-height: 1.2;
}}
.switch:hover {{ border-color: var(--accent); }}
.switch.on {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
.switch .yr {{ font-size: 0.6875rem; font-weight: 400; opacity: 0.7; }}
</style>

<header class="page-head">
  <h1>The Westminster Catechisms</h1>
  <p class="sub">Agreed by the Assembly of Divines at Westminster, approved by the
     General Assembly of the Church of Scotland in 1648. In full, with every
     scripture proof the divines attached to it — tap a reference to read it.</p>
  <div class="switcher">{"".join(buttons)}</div>
  <input id="search" type="search" placeholder="Search the questions, or type a number"
         autocomplete="off" aria-label="Search">
  <p id="count" class="count" hidden></p>
</header>

<main id="content">{"".join(sections)}</main>

<footer>
  <p>Both catechisms are public domain, as is the
     <a href="https://worldenglish.bible/">World English Bible</a> quoted here.
     Nothing on this page needs permission to reuse.</p>
</footer>

<script id="verses" type="application/json">{json.dumps(cited, ensure_ascii=True)}</script>
<script>
{APP_JS}

// Switching between the two catechisms; search applies within the active one.
const books = Array.from(document.querySelectorAll('.book'));
document.querySelectorAll('.switch').forEach((button) => {{
  button.addEventListener('click', () => {{
    document.querySelectorAll('.switch').forEach((b) => b.classList.remove('on'));
    button.classList.add('on');
    books.forEach((b) => b.classList.toggle('hidden', b.dataset.book !== button.dataset.book));
    if (search) {{ search.value = ''; apply(''); }}
    window.scrollTo({{ top: 0 }});
  }});
}});
</script>
{"</body></html>" if standalone else ""}
"""
    if standalone:
        # The <style>/<body> boundary: everything above stays in head.
        page = page.replace("</style>\n\n<header", "</style>\n</head>\n<body>\n<header", 1)
    return page.encode("ascii", "xmlcharrefreplace").decode("ascii")


def main() -> int:
    verses = load_bible()
    OUT.mkdir(exist_ok=True)

    documents = []
    for doc_id, filename, short in PAGES:
        path = ROOT / "out" / f"{doc_id}.json"
        if not path.exists():
            print(f"missing {path}; run the parsers first", file=sys.stderr)
            return 1
        document = json.loads(path.read_text(encoding="utf-8"))
        (OUT / filename).write_text(
            page_html(document, f"{short} ({document['catechism']['yearAdopted']})", verses),
            encoding="utf-8",
        )
        documents.append((document, filename, short))

    (OUT / "index.html").write_text(index_html(documents), encoding="utf-8")
    (OUT / "style.css").write_text(STYLE, encoding="utf-8")
    (OUT / "app.js").write_text(APP_JS, encoding="utf-8")
    # Both books in one file. The "single" build has no <head> of its own, for
    # publishing somewhere that supplies one; the standalone build is a complete
    # document, for hosting or emailing on its own.
    (OUT / "catechisms-single.html").write_text(
        single_page_html(documents, verses), encoding="utf-8"
    )
    (OUT / "catechisms-standalone.html").write_text(
        single_page_html(documents, verses, standalone=True), encoding="utf-8"
    )

    print("OK  docs/")
    for path in sorted(OUT.iterdir()):
        print(f"    {path.stat().st_size / 1024:>7.0f} KB  {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
