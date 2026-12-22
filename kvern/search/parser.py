"""
search/parser.py — the query language (spec kvern-search, "Query operators").

ONE PARSE, TWO CONSUMERS. The result below is both (a) what `engine.py`
turns into Tantivy queries and (b) what the browser receives verbatim and
feeds to the mockup's own `matchLine` to decide which words go yellow. That
is deliberate: the server decides WHICH lines are hits and the browser
decides WHICH WORDS to mark, and if the two disagreed by one form the page
would show a hit with nothing marked in it. They cannot disagree, because
there is one resolved query and both read it.

THE GRAMMAR, from the mockup's `?` list, which is the operator's contract:

    gå på trynet      every form of every word, in this order (loose)
    "gå på trynet"    exactly these words, in this order
    *fisk*            the part inside a word; also `fisk*` and `*fisk`
    -naboen           without this word IN ANY FORM
    -"nord i landet"  without exactly this phrase
    a | b             either side

Quoted and unquoted parts mix freely; everything must match within one line
(design, "Non-Goals": a phrase never spans two lines, exactly as in the
mockup).

MALFORMED INPUT HAS TO MEAN SOMETHING. An unclosed quote is the normal state
of a query being typed, so `"gå på` parses as the phrase `gå på` rather than
as an error — the results page must keep answering while the operator is
still typing the closing quote.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from subs.vtt import TOKEN_CHARS, TOKEN_RE

#: The mockup's `/(-?)"([^"]*)"?|(-?)([^\s"]+)/g`, unchanged. The trailing
#: `"?` is what makes an unclosed quote a phrase instead of an error.
_PART = re.compile(r'(-?)"([^"]*)"?|(-?)([^\s"]+)')

#: The mockup's `/[\p{L}\d*]+/gu`, built from THE token class rather than
#: from a second guess at it. An earlier version of this line spelled the
#: class `[^\W_]` with a comment claiming that is what `\p{L}\d` means; a
#: review proved the two differ on 1821 code points — `½ ¼ ² ³` among them,
#: which are ordinary in Norwegian subtitles — so `20 m²` tokenised one way
#: in the browser and another here, and a mark would have landed on the
#: wrong characters. The three tokenisers now agree by construction.
_WORD = re.compile("(?:" + TOKEN_CHARS + r"|\*)+", re.UNICODE)

TOKEN = TOKEN_RE

MAX_TERMS = 24
"""A typed query is a sentence, not a program. Past this the parse stops and
the rest is ignored: every term costs a phrase position and a form lookup,
and a pasted paragraph must not become a query that takes a second."""


@dataclass
class Term:
    """One word of the query, already resolved against the word-form table.

    Exactly one of `re` and `fs` is set:
      `re`  a wildcard — an anchored pattern over one token. A wildcard match
            counts as EXACT (K7), so it never has forms.
      `fs`  the forms this word matches, the typed one first. For a quoted
            word that is the typed form alone.
    """

    w: str
    exact: bool
    re: str | None = None
    fs: list[str] | None = None
    #: For a wildcard, the terms in the index it actually matches — filled in
    #: by `engine.resolve_wildcards` once per request. NOT sent to the
    #: browser: it paints from `re`, and a few thousand terms in every
    #: keystroke's answer would cost more than the search.
    terms: list[str] | None = None

    def as_json(self) -> dict:
        return {"w": self.w, "exact": self.exact, "re": self.re, "fs": self.fs}


@dataclass
class Part:
    """A run of words that must appear together, in order. `ex` marks a part
    the operator quoted, which may never fall back to the any-order tier."""

    ex: bool
    w: list[Term]

    def as_json(self) -> dict:
        return {"ex": self.ex, "w": [t.as_json() for t in self.w]}


@dataclass
class Group:
    """One side of a `|`. A line takes its best tier across all groups."""

    must: list[Part] = field(default_factory=list)
    not_: list[Part] = field(default_factory=list)

    def as_json(self) -> dict:
        return {"must": [p.as_json() for p in self.must], "not": [p.as_json() for p in self.not_]}


@dataclass
class ParsedQuery:
    groups: list[Group]
    #: The bare words that had more than one form, and the forms offered for
    #: each — the chips under the search box. Order is the server's: the
    #: typed form first, then by how often each occurs in the subtitles,
    #: which `engine.py` fills in (K8: "Only forms that occur in the
    #: subtitles are shown and searched, most frequent first").
    words: list[str]
    text: str

    def is_empty(self) -> bool:
        return not self.groups


def wildcard_regex(word: str) -> str:
    """The mockup's `'^'+w.replace(/\\*/g,'[\\p{L}\\d]*')+'$'`.

    Returned anchored and whole, so the browser can `new RegExp(re, 'u')`
    without knowing the convention, and Tantivy — whose regexes are already
    whole-term — can use the same string with the anchors stripped.
    """
    return "^" + "[\\p{L}\\d]*".join(re.escape(p) for p in word.split("*")) + "$"


def tantivy_regex(pattern: str) -> str:
    """Tantivy matches a regex against a WHOLE term, so the anchors that the
    browser needs are a syntax error there."""
    return pattern[1:-1] if pattern.startswith("^") and pattern.endswith("$") else pattern


def parse(text: str, forms, off: set[str] | None = None) -> ParsedQuery:
    """`forms(word) -> list[str]` is the dictionary, injected rather than
    imported: `engine.py` passes one that has already filtered to the forms
    that actually occur in the corpus, and the tests pass a dict."""
    off = off or set()
    groups: list[Group] = []
    words: list[str] = []
    seen_words: set[str] = set()
    budget = MAX_TERMS

    for side in re.split(r"\s*\|\s*", text or ""):
        group = Group()
        loose: list[Term] = []

        def flush():
            nonlocal loose
            if loose:
                group.must.append(Part(ex=False, w=loose))
                loose = []

        for m in _PART.finditer(side):
            negated = bool(m.group(1) or m.group(3))
            quoted = m.group(2) is not None
            raw = (m.group(2) if quoted else m.group(4) or "").lower()

            terms: list[Term] = []
            for word in _WORD.findall(raw):
                if word.strip("*") == "":
                    continue  # a bare `*` is not a word
                if budget <= 0:
                    break
                budget -= 1
                if "*" in word:
                    terms.append(Term(w=word, exact=True, re=wildcard_regex(word)))
                    continue
                if quoted:
                    terms.append(Term(w=word, exact=True, fs=[word]))
                    continue
                #: `-word` is unquoted, so it still expands to every form —
                #: "without this word in any form" (spec). Only `-"phrase"`
                #: is literal.
                every = forms(word) or [word]
                kept = [f for f in every if f == word or f not in off]
                terms.append(Term(w=word, exact=False, fs=kept))
                if not negated and word not in seen_words:
                    seen_words.add(word)
                    words.append(word)

            if not terms:
                continue
            if negated:
                group.not_.append(Part(ex=True, w=terms))
            elif quoted:
                flush()
                group.must.append(Part(ex=True, w=terms))
            else:
                loose.extend(terms)

        flush()
        if group.must:
            groups.append(group)

    return ParsedQuery(groups=groups, words=words, text=text or "")
