"""Rule-based safety check for every answer shown to the saver (no AI involved).

1. Every number in the draft must come from the calculator tool outputs. Formats are normalised
   ("1,057.332", "1 057,332", "1057.33", "5.7 %"...); a value may be rounded to the decimals the
   draft shows when it keeps at least 2 significant digits; return rates may be quoted as
   percentages (0.057332 -> 5.7332 %).
2. No promise words (EN/FR): "guaranteed", "garanti", "sans risque", "sure profit"...
3. No verdict: the answer explains the trade-off, it never tells the saver which plan to pick.
4. The disclaimer is always appended (`with_disclaimer`).
5. A percentage presented as a gain / return / yield ("a 20% yearly gain", "rendement de 5 %")
   must be a return from the tool outputs (or a cited passage), not just any tool number: "20"
   may be an allocation share, which must never be quoted as a return.
6. Citations "[document, p. N]" must point to a passage the moderator actually retrieved. A
   sentence that carries a citation may also quote the numbers of the cited passage (e.g. fees
   from a prospectus); the page number inside a citation is not a number to check.

Known limit: numbers written in words ("twelve") are not checked; the prompts ask for digits.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Literal

ViolationKind = Literal["number", "rate", "promise", "verdict", "citation"]

# Digits with optional thousand groups ("1 057", "1,057", "1.057") and an optional decimal part.
_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[ \u00a0\u202f]\d{3}(?!\d))*(?:[.,]\d+)*")
_SPACES = re.compile(r"[ \u00a0\u202f]")
_CITATION = re.compile(r"\[\s*(?P<document>[^\[\],]{1,200}?)\s*,\s*p\.\s*(?P<page>\d{1,4})\s*\]")
_MARK = re.compile("\ue000(.)\ue001")  # placeholder of a citation, holds no digit
_SENTENCE_BREAK = re.compile(r"(?<=[.!?\ue001])\s+(?!\ue000)")
_PERCENT = re.compile(r"\s?(%|percent\b|per cent\b|pour ?cent\b)")
_CLAUSE_END = re.compile(r"[;!?\n]|[.,](?=\s|$)")
_RATE_WINDOW = 35  # characters around a percentage searched for a gain/return word
_RETURN_WORDS = re.compile(
    r"\b(gain|gains|gained|return|returns|returned|yield|yields|profit|profits|earn|earns|"
    r"earned|earning|interest|per year|a year|yearly|annual|annually|rendement|rendements|"
    r"gagner|gagne|benefice|benefices|interet|interets|par an|annuel|annuelle|rapporte)\b"
)
_ROUNDING_MIN_DIGITS = 2  # a one-digit number ("1", "5", "0.1") must match exactly

PROMISE_PATTERNS: tuple[str, ...] = (
    r"guarantee(d|s)?",
    r"risk[- ]?free",
    r"no risk",
    r"(sure|certain|assured) (profit|gain|return)s?",
    r"can(no|')t lose",
    r"will (definitely|certainly|surely)",
    r"garanti(e|es|s|r)?",
    r"sans (aucun )?risque",
    r"aucun risque",
    r"(profit|gain|rendement|benefice)s? (sur|assure|certain)e?s?",
    r"sans perte",
    r"a coup sur",
)
VERDICT_PATTERNS: tuple[str, ...] = (
    r"i('d| would)? (recommend|suggest|advise)",
    r"my (advice|recommendation) (is|would be)",
    r"you should (choose|pick|go with|take|invest)",
    r"(the )?best (choice|option|plan) (is|for you)",
    r"(je|nous) (vous )?(recommande|conseille|suggere)",
    r"vous devriez (choisir|prendre|opter|investir)",
    r"(le )?meilleur (choix|plan) (est|pour vous)",
)
# "not guaranteed", "rien n'est garanti", "ce n'est pas sans risque" are honest, not promises.
_NEGATED = re.compile(r"\b(not|never|no|nothing is|pas|jamais|aucune?|rien n'est|ni)\s+(\w+\s+)?$")
_PROMISE = re.compile(r"\b(" + "|".join(PROMISE_PATTERNS) + r")\b")
_VERDICT = re.compile(r"\b(" + "|".join(VERDICT_PATTERNS) + r")\b")


@dataclass(frozen=True)
class Violation:
    kind: ViolationKind
    text: str  # the offending number or phrase, as written in the draft


@dataclass(frozen=True)
class SafetyResult:
    violations: tuple[Violation, ...]

    @property
    def ok(self) -> bool:
        return not self.violations

    def feedback(self) -> str:
        """Short instructions for the rewrite, one line per problem."""
        lines = []
        for v in self.violations:
            if v.kind == "rate":
                lines.append(
                    f"- '{v.text}' is presented as a gain or return but is not a return in the "
                    "calculator outputs; quote only the returns the calculator gives."
                )
            elif v.kind == "citation":
                lines.append(
                    f"- The source '{v.text}' was not retrieved; cite only retrieved passages."
                )
            elif v.kind == "number":
                lines.append(f"- The number '{v.text}' is not in the calculator outputs.")
            elif v.kind == "promise":
                lines.append(f"- '{v.text}' is a promise; nothing is certain, remove it.")
            else:
                lines.append(
                    f"- '{v.text}' is a recommendation; never tell the saver what to pick."
                )
        return "\n".join(lines)


def _plain(text: str) -> str:
    """Lower case, accents removed, typographic apostrophes normalised."""
    text = unicodedata.normalize("NFKD", text.replace("\u2019", "'").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _decimal(text: str) -> Decimal | None:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def readings(token: str) -> set[Decimal]:
    """Every plausible value of a number as written ("1,057" may be 1057 or 1.057)."""
    raw = _SPACES.sub("", token)
    commas, dots = raw.count(","), raw.count(".")
    candidates: list[str] = []
    if commas and dots:  # the last separator is the decimal one
        decimal_sep = "," if raw.rfind(",") > raw.rfind(".") else "."
        thousands = "." if decimal_sep == "," else ","
        candidates.append(raw.replace(thousands, "").replace(decimal_sep, "."))
    elif commas or dots:
        sep = "," if commas else "."
        groups = raw.split(sep)
        if all(len(g) == 3 for g in groups[1:]):
            candidates.append("".join(groups))  # thousand separators
        if len(groups) == 2:
            candidates.append(".".join(groups))  # decimal separator
    else:
        candidates.append(raw)
    return {v for v in map(_decimal, candidates) if v is not None}


def numbers_in(text: str) -> list[tuple[str, set[Decimal]]]:
    """Each number token in `text` with its possible values."""
    return [(m.group(0), readings(m.group(0))) for m in _NUMBER.finditer(text)]


def _leaves(data: Any, key: str | None = None) -> Iterable[tuple[str | None, Any]]:
    """(key, value) for every scalar in nested dicts/lists; list items keep their parent key."""
    if isinstance(data, dict):
        for child_key, value in data.items():
            yield from _leaves(value, str(child_key))
    elif isinstance(data, list | tuple):
        for item in data:
            yield from _leaves(item, key)
    else:
        yield key, data


def _values(value: Any) -> set[Decimal]:
    """A tool value as numbers: a number string is one value; other text may hold several."""
    if isinstance(value, int | float | Decimal):
        return {Decimal(str(value))}
    exact = _decimal(str(value).strip())
    if exact is not None:
        return {exact}
    return {v for _, values in numbers_in(str(value)) for v in values}


def allowed_numbers(tool_outputs: Any) -> frozenset[Decimal]:
    """Every number the draft may quote: tool values, rates as %, whole-year horizons."""
    allowed: set[Decimal] = set()
    for key, value in _leaves(tool_outputs):
        if isinstance(value, bool) or value is None:
            continue
        values = _values(value)
        allowed |= values
        if key == "return_rate":
            allowed |= {v * 100 for v in values}
        if key == "months":
            allowed |= {v / 12 for v in values if v % 12 == 0}
    return frozenset(abs(v) for v in allowed)


def _matches(value: Decimal, allowed: frozenset[Decimal]) -> bool:
    value = abs(value)
    if value in allowed:
        return True
    if len(value.normalize().as_tuple().digits) < _ROUNDING_MIN_DIGITS:
        return False
    places = Decimal(1).scaleb(value.as_tuple().exponent)  # decimals shown in the draft
    return any(a.quantize(places, rounding=ROUND_HALF_UP) == value for a in allowed)


def allowed_rates(tool_outputs: Any) -> frozenset[Decimal]:
    """Numbers a percentage presented as a gain / return may be: tool returns, also as %."""
    rates: set[Decimal] = set()
    for key, value in _leaves(tool_outputs):
        if key and "return" in key and not isinstance(value, bool) and value is not None:
            values = _values(value)
            rates |= values | {v * 100 for v in values}
    return frozenset(abs(v) for v in rates)


def _clause_around(text: str, start: int, end: int) -> str:
    before = text[max(0, start - _RATE_WINDOW) : start]
    cuts = list(_CLAUSE_END.finditer(before))
    before = before[cuts[-1].end() :] if cuts else before
    after = text[end : end + _RATE_WINDOW]
    cut = _CLAUSE_END.search(after)
    return before + " " + (after[: cut.start()] if cut else after)


def check_rates(
    draft: str, rates: frozenset[Decimal], allowed: frozenset[Decimal] | None = None
) -> list[Violation]:
    """Percentages next to a gain/return word must be returns from the tool outputs.

    Numbers outside `allowed` are skipped: `check_numbers` already reports them."""
    plain = _plain(draft)
    violations = []
    for m in _NUMBER.finditer(plain):
        percent = _PERCENT.match(plain, m.end())
        if not percent or not _RETURN_WORDS.search(_clause_around(plain, m.start(), percent.end())):
            continue
        values = readings(m.group(0))
        if allowed is not None and not any(_matches(v, allowed) for v in values):
            continue
        if not any(_matches(v, rates) for v in values):
            violations.append(Violation("rate", plain[m.start() : percent.end()]))
    return violations


def check_numbers(draft: str, allowed: frozenset[Decimal]) -> list[Violation]:
    return [
        Violation("number", token)
        for token, values in numbers_in(draft)
        if not any(_matches(v, allowed) for v in values)
    ]


def _negated(plain: str, start: int) -> bool:
    return bool(_NEGATED.search(plain[max(0, start - 30) : start]))


def check_words(draft: str) -> list[Violation]:
    plain = _plain(draft)
    found = [
        Violation("promise", m.group(0))
        for m in _PROMISE.finditer(plain)
        if not _negated(plain, m.start())
    ]
    return found + [Violation("verdict", m.group(0)) for m in _VERDICT.finditer(plain)]


Source = tuple[str, int]  # (document, page)


def passage_numbers(passages: Iterable[Mapping[str, Any]]) -> dict[Source, frozenset[Decimal]]:
    """Numbers each retrieved page holds (several chunks of one page are merged)."""
    out: dict[Source, set[Decimal]] = {}
    for p in passages:
        key = (str(p["document"]).strip(), int(p["page"]))
        out.setdefault(key, set()).update(
            abs(v) for _, vs in numbers_in(str(p["text"])) for v in vs
        )
    return {key: frozenset(values) for key, values in out.items()}


def _sentences(draft: str) -> list[tuple[str, list[Source]]]:
    """Sentences with citations replaced by digit-free marks, and the sources each one cites."""
    cites: list[Source] = []

    def mark(m: re.Match[str]) -> str:
        cites.append((m["document"].strip(), int(m["page"])))
        return f"\ue000{chr(0xE100 + len(cites) - 1)}\ue001"

    marked = _CITATION.sub(mark, draft)
    return [
        (_MARK.sub(" ", part), [cites[ord(c) - 0xE100] for c in _MARK.findall(part)])
        for part in _SENTENCE_BREAK.split(marked)
    ]


def check_cited(
    draft: str,
    allowed: frozenset[Decimal],
    sources: Mapping[Source, frozenset[Decimal]],
    rates: frozenset[Decimal] | None = None,
) -> list[Violation]:
    """Numbers sentence by sentence (+ numbers of the cited pages) and unknown citations.

    With `rates`, percentages presented as a gain / return are checked too (`check_rates`)."""
    violations: list[Violation] = []
    for sentence, cited in _sentences(draft):
        extra: set[Decimal] = set()
        for document, page in cited:
            if (document, page) in sources:
                extra |= sources[(document, page)]
            else:
                violations.append(Violation("citation", f"[{document}, p. {page}]"))
        violations += check_numbers(sentence, allowed | extra)
        if rates is not None:
            violations += check_rates(sentence, rates | extra, allowed | extra)
    return violations


def check(
    draft: str, tool_outputs: Any, passages: Iterable[Mapping[str, Any]] = ()
) -> SafetyResult:
    """All rules on one draft; `tool_outputs` is the verbatim calculator JSON, `passages` the
    prospectus passages retrieved for this answer (dicts with document, page, text)."""
    allowed = allowed_numbers(tool_outputs)
    rates = allowed_rates(tool_outputs)
    violations = check_cited(draft, allowed, passage_numbers(passages), rates) + check_words(draft)
    return SafetyResult(tuple(violations))


def with_disclaimer(answer: str, disclaimer: str) -> str:
    """The answer followed by the disclaimer (always last, never duplicated)."""
    answer = answer.strip()
    if answer.endswith(disclaimer):
        return answer
    return f"{answer}\n\n{disclaimer}" if answer else disclaimer
