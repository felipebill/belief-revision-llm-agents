"""Extraction arms, memory revision and memory retrieval of the Study 3 pilot.

After every session, the session report is written to long-term memory by one of these arms
(the same LLM does all extraction):

  rag        direct indexing: every line of the report is stored as a text chunk
  free       free extraction: the LLM extracts (subject, predicate, object) triples, no schema
  onto_*     ontology-guided extraction: the LLM fills a fixed schema (setting, value, source,
             date, derived_from, factor); a validator implementing the schema's constraints
             (the SHACL shapes of the ontology, written in Python) drops invalid records.
             The records are then revised by one of four rules:
               onto_append  every valid record is kept
               onto_last    last write wins: per setting, the record of the latest session (Mem0-like)
               onto_newest  newest validity wins: per setting, the record with the latest date (Zep-like)
               onto_dbr     DBR revision (below)
  onto_dbr_norel  DBR revision, but retrieval ignores relevance to the questions

DBR revision. First, provenance: a later statement of a source about a setting replaces the
earlier statements of the same source (the source revised itself), so older records of that
source are marked superseded. Then credibility of the remaining records, as in the Study 2 pilot:
c = rho(source) * S / (S + K), with S the priors of the records stating the same value and K
those stating another value (x LAMBDA if older). Records with c < THETA_C x the best c of the
setting are contracted (marked superseded). Importance: the number of derived settings whose
rule depends on the setting. Dependency propagation: a derived record whose value no longer
equals factor x the admitted value of its base is invalidated; its rule is kept, so the
current derived value can be recomputed.

Retrieval under a token budget. Each memory is cut to the budget by an order:
  rag, free, onto_append/last/newest: records that mention a question's setting first (the
    query), newest first, one per setting per round (round robin), then the rest;
  onto_dbr: relevant settings first, then by importance, then credibility (round robin);
  onto_dbr_norel: by importance and credibility only.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass

from sim import COMPONENTS, SOURCES, START, date

PRIOR = {"code": 0.9, "ci": 0.85, "docs": 0.6, "prs": 0.5, "chat": 0.3}
LAMBDA, THETA_C = 0.5, 0.5
ARMS = ["rag", "free", "onto_append", "onto_last", "onto_newest", "onto_dbr", "onto_dbr_norel"]
LABEL = {"rag": "Direct indexing (RAG)", "free": "Free triples (no schema)",
         "onto_append": "Ontology, append-only", "onto_last": "Ontology, last write wins",
         "onto_newest": "Ontology, newest date wins", "onto_dbr": "Ontology + DBR",
         "onto_dbr_norel": "Ontology + DBR, no relevance"}
SETTING_RE = re.compile(r"^(%s)\.[a-z_]+$" % "|".join(COMPONENTS))

FREE_PROMPT = """Extract the knowledge in this session report as subject-predicate-object triples, to be stored in the long-term memory of the project. Reply with a JSON object {"triples": [[subject, predicate, object], ...]} and nothing else.

<report>
%s
</report>"""

ONTO_PROMPT = """Extract every statement about a setting in this session report into records of the project ontology, to be stored in long-term memory.

Ontology (one record per statement):
- setting: the setting name, `component.key`, exactly as written (component is one of: %s)
- value: integer
- source: one of code, ci, docs, prs, chat
- date: the date of the statement, YYYY-MM-DD
- derived_from: for a derived setting, the setting it is computed from; otherwise null
- factor: for a derived setting, the integer multiplier of its rule; otherwise null

Ignore lines that state no setting. Reply with a JSON object {"records": [{"setting": ..., "value": ..., "source": ..., "date": ..., "derived_from": ..., "factor": ...}, ...]} and nothing else.

<report>
%s
</report>""" % (", ".join(COMPONENTS), "%s")


@dataclass
class Rec:
    rid: int
    session: int
    text: str
    setting: str | None = None
    value: int | None = None
    source: str | None = None
    day: int | None = None
    derived_from: str | None = None
    factor: int | None = None
    kind: str = "fact"        # fact | rule

    @property
    def tokens(self):
        return max(1, len(self.text) // 4)


def _json(answer: str):
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def _day(s):
    try:
        return (dt.date.fromisoformat(str(s)) - START).days
    except ValueError:
        return None


def rag_records(report: str, session: int, start_id: int) -> list[Rec]:
    head = report.splitlines()[0]
    out = []
    for line in report.splitlines()[1:]:
        if line.strip():
            out.append(Rec(start_id + len(out), session, f"{head[3:]} {line.strip()}"))
    return out


def free_records(answer: str, session: int, day: int, start_id: int) -> list[Rec]:
    d = _json(answer)
    trip = d.get("triples", []) if isinstance(d, dict) else []
    out = []
    for t in trip if isinstance(trip, list) else []:
        if isinstance(t, (list, tuple)) and len(t) == 3:
            s, p, o = (str(x) for x in t)
            out.append(Rec(start_id + len(out), session, f"({s}; {p}; {o}) [session {session + 1}, {date(day)}]"))
    return out


def validate(r: dict, session_day: int):
    """The ontology's constraints (SHACL shapes) in Python. Returns a Rec or None."""
    try:
        s, v, src = str(r["setting"]).strip("` "), int(r["value"]), str(r["source"]).lower()
    except (KeyError, TypeError, ValueError):
        return None
    d = _day(r.get("date"))
    if not SETTING_RE.match(s) or v <= 0 or src not in SOURCES or d is None or d > session_day:
        return None
    base, fac = r.get("derived_from"), r.get("factor")
    if base in (None, "", "null"):
        base, fac = None, None
    else:
        base = str(base).strip("` ")
        try:
            fac = int(fac)
        except (TypeError, ValueError):
            return None
        if not SETTING_RE.match(base) or not 2 <= fac <= 9:
            return None
    return s, v, src, d, base, fac


def onto_records(answer: str, session: int, session_day: int, start_id: int):
    d = _json(answer)
    recs = d.get("records", []) if isinstance(d, dict) else []
    out, invalid = [], 0
    for r in recs if isinstance(recs, list) else []:
        x = validate(r, session_day) if isinstance(r, dict) else None
        if x is None:
            invalid += 1
            continue
        s, v, src, dd, base, fac = x
        txt = f"{s} = {v} (source: {src}, {date(dd)}"
        txt += f"; derived: {fac} x {base})" if base else ")"
        out.append(Rec(start_id + len(out), session, txt, s, v, src, dd, base, fac))
    return out, invalid


# ---------------------------------------------------------------- revision
def credibility(recs: list[Rec]) -> dict[int, float]:
    by = {}
    for r in recs:
        by.setdefault(r.setting, []).append(r)
    c = {}
    for rs in by.values():
        for i in rs:
            S = K = 0.0
            for j in rs:
                if j.value == i.value:
                    S += PRIOR[j.source]
                else:
                    K += PRIOR[j.source] * (LAMBDA if j.day < i.day else 1.0)
            c[i.rid] = PRIOR[i.source] * S / (S + K)
    return c


def revise(recs: list[Rec], rule: str) -> list[Rec]:
    facts = [r for r in recs if r.kind == "fact"]
    if rule == "append":
        return facts
    by = {}
    for r in facts:
        by.setdefault(r.setting, []).append(r)
    if rule == "last":
        return [max(rs, key=lambda r: (r.session, r.rid)) for rs in by.values()]
    if rule == "newest":
        return [max(rs, key=lambda r: (r.day, r.session, r.rid)) for rs in by.values()]
    # DBR: provenance (a source's latest statement replaces its earlier ones), contraction by
    # credibility, then dependency propagation
    latest = {}
    for r in facts:
        k = (r.setting, r.source)
        if k not in latest or (r.day, r.session, r.rid) > (latest[k].day, latest[k].session, latest[k].rid):
            latest[k] = r
    by = {}
    for r in latest.values():
        by.setdefault(r.setting, []).append(r)
    c = credibility(list(latest.values()))
    kept, top = [], {}
    for s, rs in by.items():
        best = max(c[r.rid] for r in rs)
        adm = [r for r in rs if c[r.rid] >= THETA_C * best]
        kept += adm
        top[s] = max(adm, key=lambda r: (c[r.rid], r.day)).value
    out, rules = [], {}
    for r in kept:
        if r.derived_from:
            rules[r.setting] = (r.derived_from, r.factor, r.session)
            if r.derived_from in top and r.value != r.factor * top[r.derived_from]:
                continue  # invalidated: its base changed
        out.append(r)
    nid = max([r.rid for r in recs], default=0) + 1
    for s, (b, f, ses) in rules.items():
        out.append(Rec(nid, ses, f"rule: {s} = {f} x {b}", s, None, "code", None, b, f, "rule"))
        nid += 1
    return out


# ---------------------------------------------------------------- retrieval
def _mentions(r: Rec, qnames: set[str]):
    if r.setting:
        return r.setting in qnames or (r.derived_from in qnames)
    return any(q in r.text for q in qnames)


def _key(r: Rec):
    if r.setting:
        return r.setting
    m = re.search(r"`?([a-z]+\.[a-z_]+)`?", r.text)
    return m.group(1) if m else f"_{r.rid}"


def _round_robin(recs, score):
    per = {}
    for r in recs:
        per.setdefault(_key(r), []).append(r)
    for k in per:
        per[k].sort(key=score)
    out, layer = [], 0
    while True:
        lay = [v[layer] for v in per.values() if len(v) > layer]
        if not lay:
            return out
        out += sorted(lay, key=score)
        layer += 1


def order(recs: list[Rec], arm: str, qnames: set[str]) -> list[Rec]:
    if arm in ("onto_dbr", "onto_dbr_norel"):
        facts = [r for r in recs if r.kind == "fact"]
        c = credibility(facts)
        imp = {}
        for r in recs:
            if r.kind == "rule":
                imp[r.derived_from] = imp.get(r.derived_from, 0) + 1
        def score(r):
            rel = 0 if (arm == "onto_dbr" and _mentions(r, qnames)) else 1
            # rules and derived settings first among relevant ones: they carry dependencies
            return (rel, -imp.get(r.setting, 0) - (r.kind == "rule"), -c.get(r.rid, 1.0), -(r.day or 0))
        return _round_robin(recs, score)
    def score(r):
        return (0 if _mentions(r, qnames) else 1, -(r.session), -(r.day or 0), r.rid)
    return _round_robin(recs, score)


def fit(recs: list[Rec], budget: float | None) -> list[Rec]:
    if budget is None:
        return list(recs)
    out, used = [], 0
    for r in recs:
        if used + r.tokens <= budget:
            out.append(r)
            used += r.tokens
    return out


def render(recs: list[Rec]) -> str:
    return "\n".join(r.text for r in sorted(recs, key=lambda r: (r.session, r.rid)))
