"""
adapters/_dictcc_terms.py — the ONE dict.cc term parser and candidate
builder, shared by the `dictcc_api` and `dictcc_static` **`/definitions`**
and **`/expressions`** providers (design ST1: "the same code, only the row source differs") and
reused by `/tts` for its headword filter. dict.cc left `/translations`
entirely with `definitions-split` DF1.

A dict.cc term field is `phrase {gender} [label] [label] <mark> …`:

    fyr {m} [uform.] [mann]     Typ {m} [ugs.] [Kerl {m}, Bursche {m}]
    gull {n} <Au>

Four kinds of bracket, and they are NOT interchangeable (T4):

- `{…}` is a **gender** mark; mapped to the article vocabulary at once
  (`{m}` → `en`, `{m/f}` → `en/ei`) because that is the only spelling the
  API reports (D2b).
- `[…]` holding one of dict.cc's **register/grammar abbreviations** is a
  register label.
- every other `[…]` is a **sense** bracket — on `/definitions` and
  `/expressions` either a GLOSS (a definition value) or CONTEXT (a label),
  see `is_gloss` (SE17). A `{…}` gender mark NESTED inside it
  (`[Kerl {m}, Bursche {m}]`) is removed before that test and never names
  the term's gender (`dictionary-adapter-fixes` DA5: no output carries a
  `{…}` mark).
- `<…>` is an abbreviation or symbol **mark** (`gull <Au>`) — an
  annotation group like the other two (`dictionary-adapter-fixes` DA4):
  removed from the phrase, kept as a label, never a gloss.

Since `senses-and-expressions` SE2 both land in the item's plain `labels`
list (source-side first), and the `{…}` is the candidate's `gender`; the
distinction only matters to `/tts`, which drops register labels.

The register list is dict.cc's own abbreviation list, as far as it has been
observed in real payloads — the builder's judgment the design left open
(tier-2). Anything in brackets that is not on it is a sense.
"""

from __future__ import annotations

import re

from gender import article_for
from pos import canonical_pos_list
from senses import OBJECT_SLOTS, make_item, merge_items

# dict.cc register / usage / grammar abbreviations, Norwegian, German and
# English sides. Not senses: they say how a word is used, not which sense
# it is. Extend freely — a wrong guess costs a label in the text, never a
# dropped candidate.
REGISTER_LABELS = frozenset(
    {
        # Norwegian
        "uform.", "ubøy.", "fig.", "også fig.", "formell", "sjelden",
        "uvanl.", "pej.", "vulg.", "idiom", "uttrykk", "best. f.",
        "ubest. f.", "spøk.", "overf.", "foreldet", "dial.", "slang",
        "muntlig", "skriftlig", "høytidelig", "nedsett.",
        # observed in the no_en dump while building `definitions-split`
        # (DF5 moved labels INTO `senses`, so the list is worth extending:
        # a wrong guess costs a label's position in the bracket, never a
        # candidate)
        "foreld.", "litt.", "best.", "ubest.", "gl.", "etterstilt",
        "attributivt", "kvinnelig", "mannlig",
        # German
        "ugs.", "fachspr.", "veraltet", "geh.", "österr.", "schweiz.",
        "südd.", "nordd.", "auch fig.", "pej.", "derb", "hum.", "regional",
        "selten", "übertr.", "scherzh.", "kurz für",
        # English
        "coll.", "fig.", "pej.", "dated", "formal", "informal", "slang",
        "archaic", "hum.", "vulg.", "Am.", "Br.", "esp. Am.", "esp. Br.",
        "sl.", "attr.", "also fig.", "postpos.", "treated as sg.", "spv.",
        "Aus.", "Can.", "NZ", "rare", "literary", "determiner",
    }
)

# dict.cc's subject ids (`subj_ids: ",47,"` on an app-API entry) -> the
# subject abbreviation the dump writes in its tags column (`[proverb]`).
# dict.cc publishes no list; this was DERIVED on 2026-12-09 by matching
# app-API entries for ~100 common words against the local dump rows with
# the same two terms and exactly one subject — every id below had a single,
# unanimous tag. An id not listed is dropped: a missing subject costs a
# label, never a candidate (the same judgment as REGISTER_LABELS).
DICTCC_SUBJECTS = {
    "1": "anat.",
    "2": "archi.",
    "3": "astron.",
    "5": "bot.",
    "6": "chem.",
    "7": "comp.",
    "8": "constr.",
    "9": "econ.",
    "10": "electr.",
    "11": "geogr.",
    "12": "law",
    "13": "math.",
    "14": "med.",
    "15": "mil.",
    "16": "mus.",
    "17": "naut.",
    "19": "pol.",
    "20": "relig.",
    "21": "lit.",
    "22": "sports",
    "23": "tech.",
    "25": "zool.",
    "28": "meteo.",
    "29": "aviat.",
    "31": "educ.",
    "32": "fin.",
    "34": "transp.",
    "35": "gastr.",
    "36": "automot.",
    "39": "bibl.",
    "42": "photo.",
    "43": "ling.",
    "47": "proverb",
    "50": "watches",
    "51": "idiom",
    "52": "weapons",
    "54": "cloth.",
    "62": "oenol.",
    "66": "MedTech.",
    "68": "admin.",
    "78": "games",
    "79": "material",
    "80": "rail",
    "99": "biochem.",
    "103": "dance",
    "110": "VetMed.",
    "113": "herald.",
    "117": "jobs",
    "122": "equest.",
    "124": "furn.",
    "125": "bike",
    "133": "Internet",
    "134": "traffic",
    "137": "esot.",
}


def subject_tags(subj_ids) -> str:
    """`",47,51,"` -> `"[proverb] [idiom]"`, the dump's tags-column form,
    so both adapters feed `Row.tags` the same way."""
    tags = [
        DICTCC_SUBJECTS[key]
        for key in (part.strip() for part in str(subj_ids or "").split(","))
        if key in DICTCC_SUBJECTS
    ]
    return " ".join(f"[{t}]" for t in tags)


_BRACKET_RE = re.compile(r"\[([^\]]*)\]")
_BRACE_RE = re.compile(r"\{([^}]*)\}")
_ANGLE_RE = re.compile(r"<([^>]*)>")


class Term:
    """One parsed dict.cc term field. `marks` are the `<…>` groups (DA4)."""

    __slots__ = ("phrase", "gender", "senses", "registers", "marks")

    def __init__(self, phrase: str, gender: str | None, senses: list[str], registers: list[str],
                 marks: list[str] | None = None):
        self.phrase = phrase
        self.gender = gender
        self.senses = senses
        self.registers = registers
        self.marks = marks or []

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"Term({self.phrase!r}, {self.gender!r}, {self.senses!r}, "
                f"{self.registers!r}, {self.marks!r})")


_BRACE_WITH_SPACE_RE = re.compile(r"\s*\{[^}]*\}")


def _no_braces(text: str) -> str:
    """A `{…}` gender mark removed with the space before it (`Kerl {m},`
    -> `Kerl,`), and any stray brace with it (DA5)."""
    text = _BRACE_WITH_SPACE_RE.sub(" ", text)
    text = text.replace("{", " ").replace("}", " ")
    return " ".join(text.split()).replace(" ,", ",")


# --- German case labels (`dictionary-adapter-afterfixes` AF1) ---------------
#
# `etw. [Akk.] aufnehmen`, `[+Dat.]`, `[Gen., ugs. auch Dat.]`: a bracket made
# ONLY of case markers and connecting words says which case the German object
# takes, which nobody learning Norwegian needs. Dropped at parse time, so every
# dict.cc kind (`/definitions`, `/expressions`, `/tts` senses) loses it alike.
# A bracket with any other word in it (`auf +Akk.`, `österr., schweiz.: +Dat.`)
# is kept whole. `seltener` and `und` are the builder's additions (tier 2).

_CASE_MARKERS = frozenset({"nom.", "akk.", "dat.", "gen."})
_CASE_CONNECTORS = frozenset({
    "auch", "oder", "od.", "meist", "selten", "ugs.", "veraltet", "pl.", "im",
    "mit", "+",
    # builder's additions
    "seltener", "und",
})
_CASE_SPLIT_RE = re.compile(r"[\s,;/]+")


def is_case_label(label: str) -> bool:
    """`Akk.`, `+Dat.`, `Gen., ugs. auch Dat.` -> True; `ugs.` (no case
    marker), `auf +Akk.`, `in einer Schlange` -> False."""
    tokens = [t for t in _CASE_SPLIT_RE.split((label or "").casefold()) if t]
    seen_case = False
    for token in tokens:
        bare = token.lstrip("+")
        if bare in _CASE_MARKERS:
            seen_case = True
        elif token not in _CASE_CONNECTORS:
            return False
    return seen_case


def parse_term(raw: str) -> Term:
    raw = raw or ""
    # `[…]` first, so a `{m}` NESTED inside a bracket (`[Kerl {m}, Bursche
    # {m}]`) is stripped from the bracket and never read as the term's own
    # gender (DA5).
    labels = [_no_braces(l) for l in _BRACKET_RE.findall(raw)]
    labels = [l for l in labels if not is_case_label(l)]  # AF1
    rest = _BRACKET_RE.sub(" ", raw)
    marks = [_no_braces(m) for m in _ANGLE_RE.findall(rest)]
    rest = _ANGLE_RE.sub(" ", rest)
    genders = [g.strip() for g in _BRACE_RE.findall(rest)]
    phrase = _no_braces(rest)

    gender = None
    for mark in genders:
        gender = article_for(mark) or gender

    senses, registers = [], []
    for label in labels:
        if not label:
            continue
        (registers if label in REGISTER_LABELS else senses).append(label)
    return Term(phrase, gender, senses, registers, [m for m in marks if m])


# Re-exported: the headword comparison form is shared by every `/tts`
# provider now (`tts-afterfixes` TA7), not dict.cc's alone, so it lives in
# `norwegian.py`. Imported here so existing callers keep working.
from norwegian import normalise_phrase  # noqa: E402,F401


def entry_pos_list(entry_type: object) -> list[str]:
    """dict.cc's `entry_type` → canonical PoS values. `adj adv` yields
    both (ST3), `''` (a sentence) yields none."""
    return canonical_pos_list(entry_type)


# --- the shared candidate builder (T1–T6, ST1–ST4) -------------------------


class Row:
    """One dict.cc row, from the live API or from the local dump, reduced
    to what the shared builder needs. `usage` is `vt_usage` for the API and
    `0` for the dump (ST2: the dump has no usage score, so dump order — the
    `order` field — carries the ranking alone)."""

    __slots__ = ("source", "target", "entry_type", "usage", "sort_num", "order", "tags")

    def __init__(self, source, target, entry_type, usage=0, sort_num=0, order=0, tags=""):
        self.source = source
        self.target = target
        self.entry_type = entry_type
        self.usage = usage or 0
        self.sort_num = sort_num or 0
        self.order = order
        self.tags = tags or ""


def _sense_labels(source: Term, target: Term, row: "Row") -> list[str]:
    """DF5: everything that goes INSIDE the one bracket, in order —
    source-side labels first, then the row's subject tags, then target-side
    ones, each set in its own order and deduplicated by the caller.

    `/tts` TA5 drops register labels; `/definitions` keeps them, because a
    register is how a caller tells `guy` from `fellow`. The subject-tag
    column (`[naut.]`, `[gastr.]`) qualifies the ROW rather than either
    side's wording, so it sits between the two sides."""
    tags = [tag.strip("[]") for tag in row.tags.split()]
    return [
        *source.senses, *source.registers, *source.marks,
        *(tag for tag in tags if tag),
        *target.senses, *target.registers, *target.marks,
    ]


# --- glosses vs context (operator, 2026-12-09) ------------------------------
#
# A dict.cc sense bracket is either a GLOSS — another word for the same thing
# (`fyr [brann]`, `Typ [Kerl, Bursche]`) — or CONTEXT (`[et spørsmål]`,
# `[for]`, `[Canis lupaster]`, `[+Dat.]`, `[veraltend]`). A gloss becomes a
# definition value in its side's language (`nb` on the Norwegian side); context
# stays a label. dict.cc does not mark which is which, so this is a HEURISTIC,
# tuned on the bracket survey of both dumps: a gloss is plain lower-case words
# (German may be capitalised — its nouns are), any number per comma part
# (three until DA3, five until `dictionary-adapter-afterfixes` AF3),
# no abbreviation dot, digit, `+`, `{`, `:` or parenthesis, not opened by an
# article/pronoun/preposition (that is an object or a complement, not a
# synonym), and not a known context word. A wrong guess moves a word between
# `labels` and `definition`; it never drops one.

_GLOSS_CHARS = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$", re.UNICODE)

_OPENERS = {
    "nb": {
        "en", "ei", "et", "noe", "noen", "noe/noen", "noen/noe", "seg", "sin",
        "sitt", "sine", "for", "av", "om", "på", "mot", "fram", "frem", "til",
        "med", "i", "fra", "over", "under", "ut", "inn", "opp", "ned", "alltid",
        "også", "ofte", "særlig", "spesielt", "som", "ikke", "bare",
    },
    "en": {
        "a", "an", "the", "sb", "sth", "one's", "oneself", "of", "to", "for",
        "on", "in", "with", "about", "at", "by", "from", "into", "up", "out",
        "also", "usually", "often", "esp", "not", "only", "as",
    },
    "de": {
        "ein", "eine", "einen", "einem", "einer", "der", "die", "das", "den",
        "dem", "des", "jdn", "jdm", "jds", "etw", "sich", "auf", "an", "in",
        "mit", "zu", "von", "für", "über", "um", "aus", "bei", "nach", "auch",
        "meist", "oft", "bes", "nicht", "nur", "als", "im", "am", "zum", "zur",
    },
}

# Context words seen in the survey that look like glosses but are not:
# grammar, period, category of person.
_CONTEXT_WORDS = {
    "superlativ", "superlative", "litterært", "ungdomsspråk", "tidligere",
    "systematikk", "utdødd", "person", "kvinne", "female", "male", "alt",
    "definite", "indefinite", "plural", "possessive determiner",
    "veraltend", "nachgestellt", "zeitlich", "räumlich", "ausgestorben",
    "redewendung", "systematik", "meist plural", "in norwegen",
    "dialektalt", "mest dialektalt", "eufemistisk", "forsterkende", "salopp",
    "mindre brukt", "mest i flertall", "sonst veraltet", "idiom",
    "fig", "pl", "akk", "du", "one pair",
    # CATEGORIES: a bracket naming the field or the kind of thing (`løper
    # [sjakk]`, `Bjørnen [stjernebilde]`) is context, not another word for
    # the entry — as a definition it would read like a translation
    # (`Läufer/Schach`). The ones the 2026-12-09 survey of both dumps
    # repeats most; extend freely.
    "stjernebilde", "stjernetegn", "sternbild", "sternzeichen", "constellation",
    "sjakk", "schach", "chess", "moth", "nachtfalter", "nachtfalterspezies",
    "orgel", "klær", "kleidung", "krystallsystem", "tiltale", "anrede",
    "food", "blandemaskin", "satzzeichen", "fotball", "football", "fußball",
    "kjøkken", "region", "gremium", "machine", "fruit", "colour", "farbe",
    "card suit", "spillkort", "playing card", "vehicle", "aircraft", "bil",
    "auto", "schiff", "båt", "maskin", "dyr", "suffix", "relativpronomen",
    "etternavn", "nachname", "hundekommando", "musikk", "musik", "music",
    "sport", "spill", "game", "plante", "pflanze", "plant", "fugl", "vogel",
    "bird", "fisk", "fisch", "fish", "insekt", "insect", "sopp", "pilz",
    "fungus", "tre", "baum", "tree", "verktøy", "werkzeug", "tool",
}


# DA3: `[evne til å se]` is a gloss; `[for å bli henrettet]` is still context
# (opened by a preposition), and `[uvanlig]` left the context words above.
# `dictionary-adapter-afterfixes` AF3 removed the word cap altogether: the
# survey found every longer bracket to be an explanation (`[person som leder
# husholdningen ved et hoff …]`), and the other rules still keep objects and
# categories as labels.


def is_gloss(text: str, lang: str) -> bool:
    text = " ".join((text or "").split())
    if not text or text in REGISTER_LABELS or text.casefold() in _CONTEXT_WORDS:
        return False
    for part in (p.strip() for p in text.split(",")):
        if len(part) < 2 or not _GLOSS_CHARS.match(part) or part.casefold() in _CONTEXT_WORDS:
            return False
        words = part.split()
        if words[0].casefold() in _OPENERS.get(lang, ()):
            return False
        capital = [w[0] != w[0].casefold() for w in words]
        if lang != "de" and any(capital):
            return False  # names, Latin genera (`slekt Fagus`), `RM`
        if any(a and not b for a, b in zip(capital, capital[1:])):
            return False  # German side: a Latin binomial (`Canis lupaster`)
    return True


def split_brackets(term: Term, lang: str) -> tuple[list[str], list[str]]:
    """`(glosses, context)` of one side's sense brackets — glosses split on
    commas (`[Kerl, Bursche]` -> `Kerl`, `Bursche`); context keeps the
    bracket whole."""
    glosses, context = [], []
    for bracket in term.senses:
        if is_gloss(bracket, lang):
            glosses.extend(p.strip() for p in bracket.split(",") if p.strip())
        else:
            context.append(bracket)
    return glosses, context


def _context_labels(source: Term, target: Term, row: "Row", lang: str) -> list[str]:
    """`_sense_labels` minus the glosses: what stays in `labels` once the
    glosses moved into the definition. Same order — source side, subject
    tags, target side."""
    _g, source_context = split_brackets(source, "nb")
    _g, target_context = split_brackets(target, lang)
    tags = [tag.strip("[]") for tag in row.tags.split()]
    return [
        *source_context, *source.registers, *source.marks,
        *(tag for tag in tags if tag),
        *target_context, *target.registers, *target.marks,
    ]


def _rank(row: "Row") -> tuple:
    return (-row.usage, row.sort_num, row.order)


# --- complement entries (`dictionary-adapter-fixes` DA1, amended by
# `dictionary-adapter-afterfixes` AF2/AF4) -----------------------------------
#
# dict.cc writes a verb's object slot into the term: `å banne over noen/noe`,
# `å stille noe`, `å ta opp noe (med noen)`. The COMPLEMENT TAIL of a term is
# `OBJ` or `P OBJ`, optionally followed by ONE parenthesised group (`noe (med
# noen)`), where `OBJ` is `noe|noen|noe/noen|noen/noe` and `P` is a word from
# the closed PREPOSITION list below (AF4: the prepositions are a closed class,
# the adverbs are not — anything else before the object is a particle and
# belongs to the expression).
#
# - When the term minus its tail IS the headword, the term is a sense of the
#   headword with that tail as its `complement` (`complement_of`).
# - When something else remains (`å ta opp noe` under `ta`), the term is an
#   expression `å ta opp` whose item carries `complement: "noe"` (AF2,
#   `build_expression_candidates`); and under `ta opp` it is a sense again.
#
# A word that can be a particle OR a preposition (`av`, `på`, `over`, `i`,
# `med`, `til`, `om`) counts as a preposition. `opp`, `ned`, `inn`, `ut`,
# `fram`, `frem`, `igjen`, `bort` are never on the list (`ta opp noe` stays an
# expression, as the operator ruled). A wrong call moves an entry between a
# sense and an expression; it never drops one.

PREPOSITIONS = frozenset({
    # AF4's floor
    "av", "bak", "blant", "etter", "for", "foran", "forbi", "fra", "før",
    "gjennom", "hos", "i", "ifølge", "imellom", "imot", "innen", "innenfor",
    "istedenfor", "langs", "med", "mellom", "mot", "nedenfor", "om",
    "ovenfor", "over", "overfor", "på", "rundt", "siden", "til", "under",
    "uten", "utenfor", "ved", "via", "bortover", "nedover", "oppover",
    "innover", "utover",
    # builder's additions (tier 2): further true prepositions
    "bakom", "hinsides", "innafor", "utafor", "nedafor", "ovafor", "oppå",
    "omkring", "angående", "vedrørende", "trass", "tross", "per", "pr.",
    "à", "inklusive", "eksklusive", "unntatt", "medregnet",
})


def _is_prep_slot(inner: str) -> bool:
    """`med noen/noe` -> True: exactly a preposition from the allowlist
    followed by an object slot (AF4's complement tail, QF2)."""
    words = inner.split()
    return (
        len(words) == 2
        and words[0].casefold() in PREPOSITIONS
        and words[1].casefold() in OBJECT_SLOTS
    )


def split_complement_tail(phrase: str) -> tuple[str, str] | None:
    """`(rest, tail)` when the cleaned dict.cc term `phrase` ends in a
    complement tail, else None. The tail is kept exactly as dict.cc writes
    it, parentheses included; `rest` is never empty.

    `"å ta opp noe (med noen)"` -> `("å ta opp", "noe (med noen)")`,
    `"å ta seg av noe"` -> `("å ta seg", "av noe")`,
    `"å ta farvel (med noen/noe)"` -> `("å ta farvel", "(med noen/noe)")`
    (QF2: an optional complement right after the headword),
    `"å anklage noen for noe"` -> `("å anklage", "noen for noe")`
    (a TWO-SLOT frame — see below),
    `"å stille noe til rådighet"` -> None (the object is not at the end)."""
    words = " ".join((phrase or "").split()).split(" ")
    end = len(words)
    if words and words[-1].endswith(")"):
        start = end - 1
        while start >= 0 and not words[start].startswith("("):
            start -= 1
        if start < 0:
            return None
        group = " ".join(words[start:end])
        if group.count("(") != 1 or group.count(")") != 1:
            return None
        if start >= 1 and _is_prep_slot(group[1:-1]) and (
            words[start - 1].casefold() not in OBJECT_SLOTS
        ):
            # QF2: an OPTIONAL complement written in parentheses straight
            # after the headword (`å ta farvel (med noen/noe)`) is the
            # tail, parentheses kept — they mark it optional and keep it
            # apart from the obligatory `med noen/noe` row.
            return " ".join(words[:start]), group
        end = start
    if end < 2 or words[end - 1].casefold() not in OBJECT_SLOTS:
        return None
    begin = end - 1
    if begin >= 2 and words[begin - 1].casefold() in PREPOSITIONS:
        begin -= 1
    # A TWO-SLOT frame: `å anklage noen for noe`, `å gi noen noe`. The verb
    # takes both objects, so the whole `noen for noe` is ONE complement of
    # the entry `å anklage` — not a complement `for noe` of an expression
    # `å anklage noen`, which is what stopping at the preposition produced
    # and what the operator reported: `anklage` had no complement sense at
    # all, and an expression appeared in its place.
    #
    # Only a real OBJECT SLOT extends the tail (`noe`, `noen`, `noen/noe`).
    # A reflexive does NOT — `seg` is not a slot, which is what keeps
    # `å ta seg av noe` splitting at `å ta seg` as it always has. And the
    # rest must keep at least one word of its own, so a bare `noen for noe`
    # cannot consume its whole phrase.
    if begin >= 2 and words[begin - 1].casefold() in OBJECT_SLOTS:
        begin -= 1
    return " ".join(words[:begin]), " ".join(words[begin:])


def complement_of(phrase: str, query_base: str) -> tuple[str, str] | None:
    """`(entry, complement)` when the dict.cc term `phrase` (annotation groups
    already removed) is a complement sense of `query_base` — the term minus
    its complement tail is the headword — else None.

    `("å banne over noen/noe", "banne")` -> `("å banne", "over noen/noe")`.
    The complement is the tail exactly as dict.cc writes it; the entry is
    the term without it, which is the headword's own entry (`å banne`)."""
    wanted = normalise_phrase(query_base)
    split = split_complement_tail(phrase)
    if not wanted or split is None or normalise_phrase(split[0]) != wanted:
        return None
    return split


def expression_split(phrase: str, query_base: str) -> tuple[str, str | None]:
    """AF2: `(expression, complement)` of an expression term. A term ending
    in a complement tail with something besides the headword before it drops
    the tail into the item's `complement` (`å ta opp noe` -> `("å ta opp",
    "noe")`); any other term is unchanged, with no complement.

    The stripped expression must still contain the headword (builder's rule,
    tier 2): `å ta seg av noe` looked up under `av` stays as it is rather
    than becoming `å ta seg`, which no longer mentions the word looked up."""
    split = split_complement_tail(phrase)
    if split is None:
        return phrase, None
    rest, tail = split
    if normalise_phrase(rest) == normalise_phrase(query_base):
        return phrase, None  # a complement sense; `is_expression_of` drops it
    if not _contains_whole_words(rest, query_base):
        return phrase, None
    return rest, tail


class _Senses:
    """The items of ONE dict.cc term (an expression, or a complement sense):
    its rows WITHOUT a Norwegian gloss form one item — targets per language
    a list, most-used first, then alphabetically, so the live API and the
    dump order the same values the same way (`umschalten`, `umstellen` as two
    list entries, never `/`-joined, `sense-synonym-lists` SY3) — and every
    row WITH a Norwegian gloss names a sense of its own (`å gå bort [dø]`).
    Items sharing a value merge afterwards (`merge_items`)."""

    def __init__(self, complement: str | None = None):
        self.complement = complement
        self.targets: dict[str, dict[str, int]] = {}
        # A complement sense lists dict.cc's target words before their
        # glosses (`jdn. aufnehmen/empfangen`); an expression keeps the
        # one sort it always had.
        self.glosses: dict[str, dict[str, int]] = {}
        self.labels: list[str] = []
        self.senses: list[dict] = []

    def add(self, lang: str, row: "Row", source: Term, target: Term) -> None:
        nb_glosses, _c = split_brackets(source, "nb")
        target_glosses, _c = split_brackets(target, lang)
        labels = _context_labels(source, target, row, lang)
        if nb_glosses:
            self.senses.append({
                "definition": {"nb": nb_glosses, lang: [target.phrase, *target_glosses]},
                "complement": self.complement,
                "labels": labels,
            })
            return
        targets = self.targets.setdefault(lang, {})
        glosses = self.glosses.setdefault(lang, {}) if self.complement else targets
        if target.phrase:
            targets[target.phrase] = max(targets.get(target.phrase, 0), row.usage)
            for word in target_glosses:
                glosses[word] = max(glosses.get(word, 0), row.usage)
        for label in labels:
            if label not in self.labels:
                self.labels.append(label)

    def raw_items(self) -> list[dict]:
        def ranked(words: dict) -> list[str]:
            return sorted(words, key=lambda w: (-words[w], w.casefold()))

        definition: dict[str, list[str]] = {}
        for lang in dict.fromkeys([*self.targets, *self.glosses]):
            values = ranked(self.targets.get(lang, {}))
            values += [g for g in ranked(self.glosses.get(lang, {})) if g not in values]
            if values:
                definition[lang] = values
        base = {
            "definition": definition,
            "complement": self.complement,
            "labels": self.labels,
        }
        return ([base] if base["definition"] else []) + self.senses


def build_definition_candidates(rows, query_base: str) -> list[dict]:
    """SE2 on dict.cc: keep only EXACT headword rows (DF6, unchanged), group
    them into `(entry, pos, gender)` candidates, and give each candidate its
    items (SE15, amended 2026-12-09):

    - each entry is first one item: its target word plus target-side
      glosses in its language, Norwegian-side glosses in `nb` (SE17);
    - exactly one English AND exactly one German target word -> ONE item
      `{en, de}` (`å stille` -> `to ask` / `fragen`, `et fyr` ->
      lighthouse / Leuchtturm);
    - then items sharing any value merge, transitively (`merge_items`):
      `en fyr` guy/Typ/Kerl share `mann`, Bursche shares `Bursche`;
    - items sharing nothing stay separate (`quiet`/`silent`/`still` vs
      `leise`/`still`): no pairing is invented.

    The one exception to "exact rows only" is a COMPLEMENT entry
    (`dictionary-adapter-fixes` DA1, `complement_of`): `å banne over
    noen/noe` joins `å banne`'s candidate as an item carrying `complement:
    "over noen/noe"`. A complement's rows form its items the way an
    expression's do (`_Senses`: one item, targets a list, glossed rows
    apart), so `jdn./etw. verfluchen` and `über jdn./etw. fluchen` are one
    sense. Complement items follow the plain ones, in their best row's order.

    `rows` is `[(lang, Row)]`, `lang` being the TARGET language of the pair
    the row came from (`en` for NO-EN, `de` for NO-DE).

    `[…] {article}` is gone (SE2): the `{…}` mark is the candidate's
    `gender`, and every other bracket — source labels, the row's subject
    tags, target labels — is a plain string in the item's `labels`, the
    union over the rows that read for that target word, first-appearance
    order.

    No `best` and no `pick` field is ever set — the order *is* the pick,
    and the caller's `pos`/article hints are applied afterwards, in
    `ordering.py`, outside the cached payload.
    """
    wanted = normalise_phrase(query_base)

    groups: dict[tuple, dict] = {}
    for lang, row in rows:
        source = parse_term(row.source)
        complement = None
        entry = source.phrase
        if normalise_phrase(source.phrase) != wanted:
            split = complement_of(source.phrase, query_base)
            if split is None:
                continue  # DF6: supersets, sentences and compounds are dropped
            entry, complement = split
        target = parse_term(row.target)
        if not target.phrase:
            continue
        for pos in entry_pos_list(row.entry_type) or [None]:
            key = (entry, pos, source.gender)
            group = groups.get(key)
            if group is None:
                group = groups[key] = {"items": {}, "complements": {}, "rank": _rank(row)}
            if complement is not None:
                # A complement sense never ranks its candidate: the
                # headword's own rows do (or, alone, its first row did).
                senses = group["complements"].get(complement)
                if senses is None:
                    senses = group["complements"][complement] = (_Senses(complement), _rank(row))
                senses[0].add(lang, row, source, target)
                continue
            nb_glosses, _c = split_brackets(source, "nb")
            target_glosses, _c = split_brackets(target, lang)
            labels = _context_labels(source, target, row, lang)
            group["rank"] = min(group["rank"], _rank(row))
            item_key = (lang, target.phrase)
            item = group["items"].get(item_key)
            if item is None:
                item = group["items"][item_key] = {
                    "nb": [], "target": [target.phrase], "labels": [], "rank": _rank(row),
                }
            item["rank"] = min(item["rank"], _rank(row))
            for value, bucket in (
                *((g, item["nb"]) for g in nb_glosses),
                *((g, item["target"]) for g in target_glosses),
                *((l, item["labels"]) for l in labels),
            ):
                if value not in bucket:
                    bucket.append(value)

    lang_order = {"en": 0, "de": 1}
    candidates = []
    for (entry, pos, gender), group in groups.items():
        ordered = sorted(
            group["items"].items(),
            key=lambda kv: (lang_order.get(kv[0][0], 9), kv[1]["rank"]),
        )
        raw = [
            {
                "definition": {"nb": item["nb"], lang: item["target"]},
                "labels": item["labels"],
            }
            for (lang, _word), item in ordered
        ]
        langs = [lang for (lang, _word), _item in ordered]
        if len(langs) == 2 and sorted(langs) == ["de", "en"]:
            # Exactly one word on each side: the same thing, merge even
            # without a shared gloss (`et fyr` lighthouse / Leuchtturm).
            raw = [{
                "definition": {
                    "nb": raw[0]["definition"]["nb"] + raw[1]["definition"]["nb"],
                    "en": raw[langs.index("en")]["definition"]["en"],
                    "de": raw[langs.index("de")]["definition"]["de"],
                },
                "labels": raw[0]["labels"] + raw[1]["labels"],
            }]
        for senses, _rank_ in sorted(group["complements"].values(), key=lambda s: s[1]):
            raw.extend(senses.raw_items())
        # Items sharing any value (a gloss, a target word) are one sense.
        items = merge_items(raw)
        if not items:
            continue
        candidate: dict = {"entry": entry}
        if pos:
            candidate["pos"] = pos
        if gender:
            candidate["gender"] = gender
        candidate["definitions"] = items
        candidates.append((pos, group["rank"], candidate))

    # DF9: `pos` blocks CONTIGUOUS, blocks ranked by their best row, the
    # candidates inside a block by their own best row.
    blocks: dict = {}
    for pos, rank, candidate in candidates:
        blocks.setdefault(pos, []).append((rank, candidate))
    ranked_blocks = sorted(blocks.items(), key=lambda item: min(r for r, _c in item[1]))
    return [
        candidate
        for _pos, members in ranked_blocks
        for _rank_, candidate in sorted(members, key=lambda m: m[0])
    ]


_WORD_RE = re.compile(r"\w+", re.UNICODE)


def _words(text: str) -> list[str]:
    return _WORD_RE.findall((text or "").casefold())


def is_expression_of(phrase: str, query_base: str) -> bool:
    """SE15's candidate test: a cleaned Norwegian term of two or more words
    that contains `headword` as whole words, and is not the headword itself
    (after a leading `å`/article is removed) — that one is `/definitions`'.
    Punctuation never splits a match (`Sitt stille!`, `stille,`).

    Nor is a COMPLEMENT entry of the headword (`å banne over noen/noe` for
    `banne`, DA1.4): that is a sense on `/definitions`, never in both
    places. A particle verb (`å stille opp noe` for `stille`) still is one
    (as `å stille opp` with `complement: "noe"`, AF2)."""
    if normalise_phrase(phrase) == normalise_phrase(query_base):
        return False
    if complement_of(phrase, query_base) is not None:
        return False
    return _contains_whole_words(phrase, query_base)


def _contains_whole_words(phrase: str, query_base: str) -> bool:
    hay = _words(phrase)
    needle = _words(query_base)
    if len(hay) < 2 or not needle or len(needle) > len(hay):
        return False
    return any(hay[i:i + len(needle)] == needle for i in range(len(hay) - len(needle) + 1))


def build_expression_candidates(rows, query_base: str, recorded: set | None = None) -> list[dict]:
    """SE15: dict.cc's multi-word entries containing the headword, one
    candidate per expression AS DICT.CC WRITES IT (casing, `!`, `.`, ` / `
    kept; only `{…}`/`[…]`/`<…>` removed — "leave expressions as they are").

    `rows` is `[(lang, Row)]` as for `/definitions`. ONE item per
    expression: the NO-EN and NO-DE targets merge into one `definition`
    (the operator: the pair "is always the same for the same expression"),
    several targets of one language as a list (never `/`-joined,
    `sense-synonym-lists` SY3), labels from both sides merged and
    deduplicated (`_Senses`).

    `pos` is dict.cc's word class, the first one seen; the "others" entries
    (sentences, proverbs) carry none. `recorded` is the set of `(lang, row
    order)` keys whose entry has a human Norwegian recording — only the API
    can know it, so `dictcc_static` passes nothing and never sets `audio`.

    AF2: a term ending in a complement tail (`å ta opp noe`, `å ta seg av
    noe`) is grouped under the term WITHOUT it (`å ta opp`, `å ta seg`), and
    its item carries the tail as `complement` — one item per distinct
    complement, beside the uncomplemented entries' item.
    """
    recorded = recorded or set()
    groups: dict[str, dict] = {}
    for lang, row in rows:
        source = parse_term(row.source)
        if not source.phrase or not is_expression_of(source.phrase, query_base):
            continue
        # AF2: a trailing complement tail leaves the expression for the item.
        phrase, complement = expression_split(source.phrase, query_base)
        target = parse_term(row.target)
        group = groups.get(phrase)
        if group is None:
            group = groups[phrase] = {"pos": None, "senses": {}, "audio": False}
        if group["pos"] is None:
            values = entry_pos_list(row.entry_type)
            group["pos"] = values[0] if values else None
        senses = group["senses"].get(complement)
        if senses is None:
            senses = group["senses"][complement] = _Senses(complement)
        senses.add(lang, row, source, target)
        if (lang, row.order) in recorded:
            group["audio"] = True

    candidates = []
    for phrase, group in groups.items():
        candidate: dict = {"expression": phrase}
        if group["pos"]:
            candidate["pos"] = group["pos"]
        if group["audio"]:
            candidate["audio"] = True
        # The uncomplemented entries' item first, then one per distinct
        # complement in first-appearance order (AF2); `merge_items` then
        # joins `noe`/`noen` slots (DA1.5).
        ordered = sorted(group["senses"].items(), key=lambda kv: kv[0] is not None)
        raw = [item for _c, senses in ordered for item in senses.raw_items()]
        items = merge_items(raw)
        if items:
            candidate["definitions"] = items
        candidates.append(candidate)
    return candidates
