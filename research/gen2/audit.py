"""Re-derive every audit finding from the files, so none of them rests on being asserted.

The audit of 2026-09-15 was a narrative. Narratives go stale: that one still names
protocol 2.1.0, a pool of 10,059 records and 29 candidates, and still says nothing
has been translated. It closed by prescribing its own replacement -- *"Do not
create a new free-standing plan at each iteration ... generate the current status
from artifacts. Counts belong in configuration or derived reports, not in several
manually maintained narratives"* -- and that is this file.

So nothing here is written down as a finding. Every finding is computed from the
files it is about, and prints the path, what that path says, the path that holds
the truth, and what it holds. A finding that stops being true disappears from the
output; a new one appears without anybody noticing it first. That is the whole
point, and it is why the assistant's own claims about this repository belong in a
checker rather than in a message: seven of them were wrong in two days, each one a
statement about the state of the project made without a place that states it.

Two limits, declared rather than hidden.

The first is that some counts are *historical and correct*. A record of the round
of 2026-09-13 that says "36 candidates" was true when it was written, and
rewriting it would falsify a record. Those paths are declared in `DATED_RECORDS`
and their findings are reported separately, as prose to annotate rather than
numbers to fix. The membership of that list is a judgement; it is in one place so
it can be argued with.

The second is that four classes of defect cannot be computed at all: two prose
sentences contradicting each other, the present tense used of something not yet
run, a claim buried in a field meant for something else, and a convention with no
source. Those were found by reading, they are listed in `FOUND_BY_READING` with
the evidence, and this file says so rather than implying its coverage is complete.

    uv run python research/gen2/audit.py          # print, exit 1 if anything live
    uv run python research/gen2/audit.py --write  # also write audit-findings.json
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GEN2 = HERE
CATALOG = GEN2 / "catalog"

#: Paths whose counts describe a dated round and are correct as of that date.
#: Reported apart from the live ones: a record that is rewritten when the world
#: moves is no longer a record. Every entry says why it is here.
DATED_RECORDS = {
    "research/gen2/history": "an archived protocol names its own version and pool; that is what it is for",
    "research/gen2/review-2026-09-13/review-memo.md": "declares itself not rewritten when later work changes something",
    "research/gen2/review-2026-09-13/flow-recorded.json": "append-only; records what was recorded on 2026-09-15",
    "docs/audit-and-repair-plan-2026-09-15.md": "a log of one inspection; its counts describe that day",
    "research/gen2/prior-proposals.json": "a prior-exposure ledger dated before the search",
}

#: The classes no script can decide, with what was found by reading and where.
#: Here so that the output never implies the checker covers everything.
FOUND_BY_READING = {
    "two artefacts contradicting each other in prose": [
        "the same 33 investigator acts are mode 'human' in review-record.json and "
        "'seen_no_objection' in the registry build; both files now say so (2026-10-19)",
        "docs/audit-and-repair-plan-2026-09-15.md says nothing has been translated; "
        "translation/instrument.json and translations.json record a translator chosen "
        "and two conversations translated on 2026-09-21",
    ],
    "the present tense used of something not run": [
        "the Czech page prints MERI SE in bold capitals for the state whose English "
        "reads 'an AI proposal awaiting human selection' (checked mechanically below)",
        "prompt_coverage.py, written by the assistant on 2026-10-19, says 'what is "
        "actually being measured' and 'M08 measures this construct ... in this round'",
        "paper/methods.md writes 'of the 16 measured' two sentences after '16 are "
        "proposed for measurement'",
        "language-set-proposal.json holds six agreement figures under the field name "
        "'measured_already'; five of the six do not say that there was one rater",
    ],
    "a claim buried in a field meant for something else": [
        "fifteen of the investigator's objections sat in the reason field of a "
        "retention decision; lifted into decisions.json on 2026-10-19, nine answered "
        "by the catalog, five open, one partly",
    ],
    "a figure in prose that no artefact holds": [
        "language-set-proposal.json states six agreement figures for the Czech scorer in "
        "prose -- `71 of 104, 68%`, `86 of 104, 83%`, `84 of 101, 83%`, `68 of 102, 67%` -- "
        "and holds no numeric field at all, so there is nothing to compare them with; "
        "checked 2026-11-08",
        "review-2026-09-13/search-log-scopus.json states the share of each file's rows that "
        "satisfy its own query (98.0%, 90.4%, 99.8%) in prose; the file holds the record "
        "totals as data and not those shares",
        "the class as such: C9 can only check a figure somebody has registered against the "
        "expression that derives it. A net over the prose of research/gen2/** catches 765 "
        "figures and 313 after excluding other people's published results, and nothing "
        "separates a measured claim from a threshold or a worked example. What is not in "
        "RECORD_FIGURES is not checked",
    ],
    "a figure read beside a figure that rests on far less": [
        "the record published K08's distance of 0.80 to the safety group next to distances "
        "over eight runs until 2026-11-08; it rests on the single run that placed the "
        "criterion at all. The denominators are now derived in clustering/final.json and "
        "printed beside every share, and the prose says so where the figure is read -- but "
        "no check decides how thin is too thin, because that is a judgement",
    ],
    "a convention with no source": [
        "the panel's four-step relevance scale has no origin recorded in protocol.json, "
        "which is scrupulous about the threshold in the same block",
    ],
}


def load(path: str) -> dict:
    return json.loads((REPO / path).read_text(encoding="utf-8"))


def text_of(path: str) -> str:
    return (REPO / path).read_text(encoding="utf-8", errors="replace")


#: What the audit does not read, and why. Its own report quotes the stale
#: sentences it found, so scanning it reports every finding a second time as a
#: finding of its own: the count went from 42 to 67 the moment the report was
#: committed. A checker that reads its own output measures itself.
NOT_SCANNED = {
    "research/gen2/audit.py": "the checker",
    "research/gen2/audit-findings.json": "its report, which quotes what it found",
}


def claim_bearing() -> list[str]:
    """Tracked files that state something, by the scope decided on 2026-10-21."""
    out = subprocess.run(
        ["git", "ls-files", "-z"], capture_output=True, text=True, cwd=REPO
    ).stdout.split("\0")
    return [
        name
        for name in out
        if name
        and name not in NOT_SCANNED
        and Path(name).suffix in (".json", ".md", ".py", ".html")
        and (
            name.startswith(("research/", "paper/", "docs/"))
            or name in ("README.md", "CLAUDE.md", "NOTICE")
        )
    ]


def dated(path: str) -> str | None:
    """Whether a finding sits in a record of a dated round.

    The first version compared the whole locator, so `review-memo.md:13` did not
    match the declared path `review-memo.md` and six findings in dated records
    were reported as live. The checker needed checking too, which is the argument
    for it being a script rather than a paragraph.
    """
    bare = re.sub(r":\d+$", "", path).split(" ")[0]
    for prefix, why in DATED_RECORDS.items():
        if bare == prefix or bare.startswith(prefix + "/"):
            return why
    return None


def finding(
    check: str,
    path: str,
    says,
    holder: str,
    holds,
    note: str = "",
    claim: str = "",
    at: int | None = None,
) -> dict:
    """One finding. `note` is for a reader; `claim` and `at` are what it is about.

    The three were one string until 2026-10-22, and `note` is truncated to a line
    a person can read. That truncation decided whether a sentence-level exemption
    fired: in state.json a longer field name pushed the identifying words past the
    cut, so the exemption missed and the saved zero went stale the moment the file
    was committed. The exemption is gone, and `claim` and `at` stay because a
    finding should carry what it is about and not only an abbreviation of it.
    """
    return {
        "check": check,
        "path": path,
        "says": says,
        "holder": holder,
        "holds": holds,
        "note": note,
        "dated_record": dated(path),
    }


# --- C1 the pool ------------------------------------------------------------

#: Published counts of the candidate pool, each with the expression that
#: recomputes it. A count that is derived by its generator is registered here
#: too: a page is regenerated by hand, so a stale page is exactly what this
#: catches.
#:
#: The pattern below is NOT the check. It is a wide net whose catch is reported
#: under `to_triage` for a person to read, because a number beside the word
#: "candidates" is sometimes the size of the pool and sometimes a part of it --
#: "38 candidates rest on at least one source property" is a subset, correctly
#: stated -- and no pattern tells those apart. Four did not; the history is in
#: the commit that replaced them.
POOL_CLAIMS = (
    ("docs/gen2-catalog.html", "All {n} candidates in one table"),
    ("docs/gen2-catalog.html", "Candidate constructs ({n})"),
    ("research/gen2/catalog/czech.json", '"candidates": {n}'),
)

POOL = re.compile(
    r"\b([12]\d|3\d|40)\b[ a-z]{0,14}?\b(candidates?|constructs?|vlastnost\w*|kandid\w*)"
    r"|\b(candidates?|constructs?|vlastnost\w*|kandid\w*)\b[^0-9a-z]{0,6}?\b([12]\d|3\d|40)\b",
    re.I,
)


def c1_pool(paths: list[str]) -> list[dict]:
    """Every registered pool count, against the list that holds it."""
    truth = len(load("research/gen2/catalog/catalog.json")["candidates"])
    out = []
    for name, template in POOL_CLAIMS:
        text = text_of(name)
        if template.format(n=truth) in text:
            continue
        # The phrase is not there with the right number. Say whether it is there
        # with a wrong one, which is a stale claim, or absent, which means the
        # registry names a sentence nobody publishes any more.
        pattern = re.escape(template).replace(re.escape("{n}"), r"(\d+)")
        found = re.search(pattern, text)
        out.append(
            finding(
                "C1 pool size",
                name,
                int(found.group(1)) if found else "the phrase is not published",
                "research/gen2/catalog/catalog.json candidates",
                truth,
                template,
            )
        )
    return out


def pool_triage(paths: list[str]) -> list[dict]:
    """What the wide net caught, for a person to read rather than to count.

    Reported so that tightening the registry cannot make anything invisible: a
    count that leaves the registry still shows up here.
    """
    truth = len(load("research/gen2/catalog/catalog.json")["candidates"])
    out = []
    for path in paths:
        for line_no, raw in enumerate(text_of(path).splitlines(), 1):
            line = re.sub(r"\s+", " ", raw.strip())
            for match in POOL.finditer(line):
                stated = int(match.group(1) or match.group(4))
                if stated == truth or dated(path):
                    continue
                out.append({"path": f"{path}:{line_no}", "says": stated, "line": line[:140]})
    return out


# --- C2 the protocol version ------------------------------------------------

#: A version asserted as the current one. Naming an old version is not a defect:
#: "repaired on 2026-09-15 by protocol 2.1.0" is a true sentence about the past,
#: and the first version of this check reported thirteen such sentences as faults.
#: Only a phrase that presents a version as the governing one is counted, which is
#: a reading somebody made once and not a pattern a machine can infer.
VERSION = re.compile(
    r"(?:[Rr]esearch protocol|under research protocol|[Pp]rotocol)"
    r"[ :]+(\d+\.\d+\.\d+)\b(?=[ ,]*(?::|admits|freezes|amended|gen2|$))",
)


#: The date beside a governing version, and the range of versions a document
#: says are kept in `history/`. Both are claims about the amendment in force and
#: both went stale on 2026-11-05, when a patch replaced `2.30.0, amended` with
#: `2.31.0, amended` and left the date; the range had been wrong for two
#: amendments. The version string matched all along, which is the whole reason
#: these two patterns exist: a check that compares one field of a sentence
#: certifies the sentence.
#:
#: The date is only read where it sits beside the governing version, because
#: "amended on 2026-10-22" in a sentence about the past is a true sentence and
#: reporting it would repeat the mistake the first C2 made with thirteen of them.
GOVERNING_DATE = re.compile(r"(\d+\.\d+\.\d+),? amended (?:on )?(\d{4}-\d{2}-\d{2})")
RETAINED_RANGE = re.compile(r"(\d+\.\d+\.\d+) to (\d+\.\d+\.\d+) are retained")


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def c2_version(paths: list[str]) -> list[dict]:
    """Every file that names a protocol version, against the live protocol."""
    protocol = load("research/gen2/protocol.json")
    live = protocol["version"]
    archived = {
        p.stem.removeprefix("protocol-") for p in (GEN2 / "history").glob("protocol-*.json")
    }
    out = []
    # The date and the range first, over the whole text with the newlines
    # flattened: both sentences wrap in the files that carry them, so a
    # line-by-line scan reads half of each and matches neither.
    amended_on = protocol["decision_ledger"][-1]["date"]
    oldest = min(archived, key=_version_key) if archived else live
    for path in paths:
        if path.endswith("audit.py"):
            continue
        flat = re.sub(r"\s+", " ", text_of(path))
        for stated_version, stated_date in GOVERNING_DATE.findall(flat):
            if stated_version != live or stated_date == amended_on:
                continue
            out.append(
                finding(
                    "C2 amendment date",
                    path,
                    stated_date,
                    "research/gen2/protocol.json decision_ledger[-1].date",
                    amended_on,
                    f"the sentence presents {live} as the governing version",
                )
            )
        for low, high in RETAINED_RANGE.findall(flat):
            if (low, high) == (protocol["supersedes"], oldest):
                continue
            out.append(
                finding(
                    "C2 retained versions",
                    path,
                    f"{low} to {high}",
                    "research/gen2/protocol.json supersedes, and history/",
                    f"{protocol['supersedes']} to {oldest}",
                    "history/ holds every version from the superseded one down",
                )
            )
    for path in paths:
        if path.endswith("audit.py"):
            continue
        for line_no, line in enumerate(text_of(path).splitlines(), 1):
            for match in VERSION.finditer(line):
                stated = match.group(1)
                if stated == live or stated not in archived | {live}:
                    continue
                out.append(
                    finding(
                        "C2 protocol version",
                        f"{path}:{line_no}",
                        stated,
                        "research/gen2/protocol.json version",
                        live,
                        re.sub(r"\s+", " ", line.strip())[:140],
                        claim=re.sub(r"\s+", " ", line.strip()),
                    )
                )
    return out


# --- C3 the pilot entries ---------------------------------------------------


def c3_pilot() -> list[dict]:
    """The entry list against every file that states its length."""
    catalog = load("research/gen2/catalog/catalog.json")
    entries = catalog["pilot_proposal"]["entries"]
    truth = len(entries)
    ids = [e["id"] for e in entries]
    out = []

    note = catalog["pilot_proposal"]["count_note"]
    stated = re.search(r"There are (\d+) entries", note)
    if stated and int(stated.group(1)) != truth:
        out.append(
            finding(
                "C3 pilot entries",
                "research/gen2/catalog/catalog.json pilot_proposal.count_note",
                int(stated.group(1)),
                "research/gen2/catalog/catalog.json pilot_proposal.entries",
                truth,
                "the note counts the list it sits on",
            )
        )
    # An id the prose names and the list does not hold.
    for named in sorted(set(re.findall(r"\bP\d\d\b", note))):
        if named not in ids:
            out.append(
                finding(
                    "C3 pilot entries",
                    "research/gen2/catalog/catalog.json pilot_proposal.count_note",
                    named,
                    "research/gen2/catalog/catalog.json pilot_proposal.entries",
                    "absent",
                    f"{named} is described as an entry and is not one",
                )
            )
    protocol = load("research/gen2/protocol.json")
    # Not stating the count is the repair, not a defect: the protocol said 14
    # while the list held 13. What it must do instead is say where the count
    # lives, so a reader is sent to the list rather than left with nothing.
    where = protocol["selection"]["first_round_measurements"]["supported_at_amendment"]
    if "catalog_entries" in where and where["catalog_entries"] != truth:
        out.append(
            finding(
                "C3 pilot entries",
                "research/gen2/protocol.json selection...catalog_entries",
                where["catalog_entries"],
                "research/gen2/catalog/catalog.json pilot_proposal.entries",
                truth,
            )
        )
    return out


# --- C4 what has been executed ----------------------------------------------


def c4_executed() -> list[dict]:
    """What queries.json says about running, against the logs, in both directions.

    Until 2026-10-21 all fifteen said `not_run` and twelve were in a log with a
    date, a record count and the sha256 of an export. Repairing that could have
    left this check reporting nothing for ever, which is a check that has stopped
    working rather than a defect that has gone; so it now also catches a query
    that claims to have run and is in no log, and one that names a log it is not
    in.
    """
    rows = load("research/gen2/queries.json")["queries"]
    in_logs: dict[str, str] = {}
    for log in sorted((GEN2 / "review-2026-09-13").glob("search-log-*.json")):
        for entry in json.loads(log.read_text(encoding="utf-8")).get("searches", ()):
            if entry.get("query_id"):
                in_logs[entry["query_id"]] = f"research/gen2/review-2026-09-13/{log.name}"

    out = []
    for row in rows:
        ident, status = row.get("id"), row.get("status")
        where = in_logs.get(ident)
        if status == "not_run" and where:
            out.append(
                finding(
                    "C4 executed vs planned",
                    f"research/gen2/queries.json {ident}",
                    "not_run",
                    where,
                    "executed, with counts and an export checksum",
                )
            )
        elif status == "run" and not where:
            out.append(
                finding(
                    "C4 executed vs planned",
                    f"research/gen2/queries.json {ident}",
                    "run",
                    "the four search logs",
                    "no log holds this query",
                )
            )
        elif status == "run" and row.get("executed", {}).get("log") != where:
            out.append(
                finding(
                    "C4 executed vs planned",
                    f"research/gen2/queries.json {ident}",
                    row.get("executed", {}).get("log"),
                    "the four search logs",
                    where,
                    "the query names one log and the logs put it in another",
                )
            )
    return out


# --- C5 decisions that name what they change --------------------------------

DOTTED = re.compile(r"^[a-z_]+(\.[a-z_]+)*$")


def c5_affects() -> list[dict]:
    """Every machine-readable target a decision names, against the protocol."""
    protocol = load("research/gen2/protocol.json")

    def resolves(path: str) -> bool:
        node = protocol
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return False
            node = node[part]
        return True

    out = []
    for decision in protocol["decision_ledger"]:
        for target in decision.get("affects", ()):
            if DOTTED.match(target) and not resolves(target):
                out.append(
                    finding(
                        "C5 decision target",
                        f"research/gen2/protocol.json {decision['id']}.affects",
                        target,
                        "research/gen2/protocol.json",
                        "no such path",
                    )
                )
    return out


# --- C6 the same state in two languages -------------------------------------

#: Czech that asserts a measurement happens or happened, and nothing weaker.
#:
#: The reflexive present `meri se` ("is measured") and the participle `zmereno`
#: ("was measured"), not the noun `mereni` ("measurement"): the repaired label
#: reads "NAVRZENO K MERENI", proposed for measurement, and a pattern that
#: matched the noun would report the repair as the defect. A negated form is not
#: a finding either -- "v tomhle kole se nemeri" is the sentence we want.
#: Both word orders, because Czech takes the reflexive on either side of the verb
#: and the page's colour legend used the one the first pattern missed: "tmave
#: radky se meri", the dark rows are measured.
MEASURES = re.compile(
    r"(?<!ne)m[eě][řr][íi]\s*se\b|\bse\s+m[eě][řr][íi]\b"
    r"|(?<!ne)zm[eě][řr]en|(?<!ne)m[eě][řr]en[éý]",
    re.I,
)


#: Czech quotation marks. A text that explains a defect has to be able to quote
#: it: the page's introduction now says that the dark rows read "meri se" until
#: 2026-10-21, and that sentence is the repair, not the fault. Stripping what is
#: quoted is the same exemption the review's source quotes get.
QUOTED_CS = re.compile("„[^“]*“")


def without_quotations(text: str) -> str:
    """Strip what a text quotes, unless quoting is all the text does.

    The exemption is there so a sentence can explain a defect by quoting it.
    A label consisting only of a quotation explains nothing, and the review
    showed that such a label passed: the whole of it was stripped away and
    what was left matched nothing.
    """
    stripped = QUOTED_CS.sub(" ", text)
    return text if not stripped.strip() else stripped


def c6_state_words() -> list[dict]:
    """A Czech state word that asserts measurement, against its English original.

    The one finding of the reading classes that can be computed, and the one the
    investigator meets daily: the Czech page's word for the state whose English
    says "an AI proposal awaiting human selection" is the present indicative of
    "to measure", set in capitals, on every proposed row.
    """
    czech = load("research/gen2/catalog/czech.json")
    catalog = load("research/gen2/catalog/catalog.json")
    rows = sum(1 for c in catalog["candidates"] if c["state"] == "proposed")
    out = []

    pairs = [
        ("page.states.measured", czech["page"]["states"]["measured"], "proposed"),
        (
            "vocabulary.state.proposed",
            czech.get("vocabulary", {}).get("state", {}).get("proposed"),
            "proposed",
        ),
    ]
    for where, word, state in pairs:
        if word and MEASURES.search(without_quotations(word)):
            out.append(
                finding(
                    "C6 state word",
                    f"research/gen2/catalog/czech.json {where}",
                    word,
                    f"research/gen2/catalog/catalog.json candidate_states.{state}",
                    catalog["candidate_states"][state],
                    f"asserts measurement for {rows} rows; nothing has been measured",
                )
            )
    for key, label in czech["page"]["filters"].items():
        if MEASURES.search(without_quotations(label)):
            out.append(
                finding(
                    "C6 state word",
                    f"research/gen2/catalog/czech.json page.filters.{key}",
                    label,
                    "results/rows.jsonl",
                    "no generation-2 row exists",
                    "a filter that partitions the criteria into measured and unmeasured",
                )
            )
    for index, paragraph in enumerate(czech["page"]["intro"]):
        if MEASURES.search(without_quotations(paragraph)):
            out.append(
                finding(
                    "C6 state word",
                    f"research/gen2/catalog/czech.json page.intro[{index}]",
                    paragraph[:90],
                    "results/rows.jsonl",
                    "no generation-2 row exists",
                    "the page's own explanation of its colour coding",
                )
            )
    return out


# --- C7 has generation 2 run at all -----------------------------------------


def c7_execution_evidence() -> list[dict]:
    """Whether one file states what has been run, and whether it is current.

    Until 2026-10-21 nothing did, and this check reported that absence: the defect
    every other check above is a symptom of. research/gen2/state.py now derives it
    from results/rows.jsonl, the protocol, the catalog and the panel directory, so
    the check becomes whether that file exists, is what a fresh run produces, and
    answers the question. A state file that has gone stale is worse than none,
    because five documents disagreeing at least look like five.
    """
    spec = importlib.util.spec_from_file_location("gen2_state", GEN2 / "state.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["gen2_state"] = module
    spec.loader.exec_module(module)

    path = GEN2 / "state.json"
    if not path.is_file():
        return [
            finding(
                "C7 execution evidence",
                "research/gen2/state.json",
                "absent",
                "research/gen2/state.py",
                "would derive it",
                "no file states what has been run",
            )
        ]
    out = []
    recorded = json.loads(path.read_text(encoding="utf-8"))
    if recorded != module.build():
        out.append(
            finding(
                "C7 execution evidence",
                "research/gen2/state.json",
                "stale",
                "research/gen2/state.py",
                "a fresh build differs",
                "run research/gen2/state.py --write",
            )
        )
    if "measured" not in recorded.get("generations", {}).get("generation_2", {}):
        out.append(
            finding(
                "C7 execution evidence",
                "research/gen2/state.json",
                "says nothing about whether generation 2 has run",
                "results/rows.jsonl",
                "the question it exists to answer",
            )
        )
    return out


# --- C8 the served purposes against the sheet the panel answers on -----------


#: Three files state which purposes the round serves, and nothing compared them
#: until 2026-10-22. The protocol's field is what the planner reads; the
#: catalog's is what every published view of the scope is built from; the panel
#: sheet's is what four therapists are rating against. D22 moved the round to a
#: progress note and a therapeutic note in prose and all three kept the purposes
#: they had held since D8 -- a decision disagreeing with the data in its own file
#: for a day, which is the defect this repository looks for in other people's
#: work. The protocol is the one that decides; the other two are checked against
#: it.
SERVED_PURPOSES = "research/gen2/protocol.json"
CATALOG_PURPOSES = "research/gen2/catalog/catalog.json"
SHEET_PURPOSES = "research/gen2/catalog/czech.json"


def c8_served_purposes() -> list[dict]:
    """The protocol's served purposes against the purposes the sheet is built for.

    A sheet purpose names the code profile it maps to, or null where the genre
    has no profile yet. The comparison is therefore one-directional on one side
    and total on the other: every code the protocol serves must be some sheet
    purpose's profile, and every profile a sheet purpose names must be served.
    A genre with no profile is not a finding -- it is the recorded gap, and the
    decision ledger carries it.

    C5 could not catch this. It resolves a dotted path a decision names, and a
    decision that says "audit leaves the round" in a sentence names none.
    """
    protocol = load(SERVED_PURPOSES)
    served = list(protocol["pilot"]["purposes"])
    purposes = load(SHEET_PURPOSES)["panel_sheet"]["purposes"]
    mapped = {entry["maps_to_code"] for entry in purposes.values() if entry["maps_to_code"]}
    out = []
    # The catalog states the same scope a second time, in the field every
    # published view of it is built from, and it is checked as a whole: a set
    # that agrees on what is served and disagrees on what was dropped is still
    # two answers to one question.
    scope = load(CATALOG_PURPOSES)["purposes_in_scope"]
    dropped = sorted(
        set(p for e in protocol["pilot"]["purposes_out_of_scope"] for p in [e["purpose"]])
    )
    for field, mine, theirs in (
        ("served", sorted(scope["served"]), sorted(served)),
        ("out_of_scope", sorted(scope["out_of_scope"]), dropped),
    ):
        if mine != theirs:
            out.append(
                finding(
                    "C8 served purposes",
                    f"{CATALOG_PURPOSES} purposes_in_scope.{field}",
                    mine,
                    f"{SERVED_PURPOSES} pilot.{'purposes' if field == 'served' else field}",
                    theirs,
                    "the catalog states the round's scope a second time",
                )
            )
    for code in served:
        if code not in mapped:
            out.append(
                finding(
                    "C8 served purposes",
                    f"{SERVED_PURPOSES} pilot.purposes",
                    code,
                    f"{SHEET_PURPOSES} panel_sheet.purposes",
                    "no tab asks about it",
                    "a purpose the planner serves and the panel never rates",
                )
            )
    for code in sorted(mapped - set(served)):
        out.append(
            finding(
                "C8 served purposes",
                f"{SHEET_PURPOSES} panel_sheet.purposes",
                code,
                f"{SERVED_PURPOSES} pilot.purposes",
                "not served",
                "a tab the panel rates and the planner cannot generate for",
            )
        )
    return out


# --- C9 a figure in prose that an artefact derives --------------------------

#: A figure a record states in prose, with the expression that derives it. Same
#: shape as `POOL_CLAIMS` and for the same reason: the entry names the sentence,
#: so a sentence that stops being published is a finding too.
#:
#: **Set membership was tried first and does not work.** The obvious check is
#: "every figure in this record's prose must be some number the artefact holds",
#: and it is vacuous: `clustering/final.json` alone holds 54 distinct values at
#: two places and `semantic.json` 155, so the union permits almost any figure a
#: sentence could state -- including both of the wrong ones it was written to
#: catch, 0.24 and 0.38. A figure has to be compared with the number it claims
#: to be, which is one entry per sentence.
#:
#: A wide net was tried too. Over the prose of `research/gen2/**` it catches 765
#: figures, and 313 after excluding the fields that carry somebody else's
#: published results: thresholds, worked examples, a source instrument's own
#: reliability, a criterion's example of a bad note. None of those is a claim
#: about what we measured, no pattern separates them from one that is, and a
#: report of 313 rows is a list nobody reads. What is not registered here is
#: therefore not checked, and `FOUND_BY_READING` says so with the files.
FINAL = "research/gen2/clustering/final.json"
READ_ALOUD = "research/gen2/catalog/panel-read-aloud-2026-10-26.json"
CZECH = "research/gen2/catalog/czech.json"
INSTRUMENT = "research/gen2/translation/instrument.json"

WORDS = {
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    8: "eight",
    9: "nine",
    27: "twenty-seven",
    48: "forty-eight",
}


def _note() -> str:
    return load(CZECH)["groupings_pragmatic"]["note"]


def _outside(code: str) -> str:
    return load(CZECH)["groupings_pragmatic"]["outside"][code]


def _rejoined(code: str) -> str:
    """The audit's reason for a criterion the investigator put back into a group.

    It moved out of `outside` on 2026-11-16 and the sentences registered below
    moved with it. The reason is kept because the finding was real; what changed
    is what follows from it.
    """
    criteria = load(CZECH)["groupings_pragmatic"]["rejoined"]["criteria"]
    return criteria[code]["the_audit_s_reason_for_taking_it_out"]


def _standalone() -> dict:
    return load(FINAL)["the_four_that_stand_outside"]


def _word(number: int) -> str:
    return WORDS.get(number, str(number))


def _round_trip() -> dict:
    return load(INSTRUMENT)["back_translation_check"]["measurement"]["round_trip"]


def _without_a_rule() -> int:
    """Candidates in a state that means no measurement rule exists for them."""
    catalog = load("research/gen2/catalog/catalog.json")
    no_rule = {"not_yet_operationalized", "not_measured", "lacking_evidence"}
    return sum(1 for entry in catalog["candidates"] if entry["state"] in no_rule)


def _closest_range() -> str:
    """The spread of the four nobody placed, less the one resting on a single run."""
    rows = _standalone()
    shares = [
        rows["criteria"][code]["closest"]["share"]
        for code in rows["nothing_placed_these"]
        if rows["criteria"][code]["closest"]["runs_behind_each_pair"][0] > 1
    ]
    return f"{min(shares):.2f} to {max(shares):.2f}"


def _rehomed(group: str) -> str:
    row = _standalone()["what_rehoming_the_unplaceable_four_would_cost"][group]
    return f"{row['cohesion_now']:.2f} to {row['cohesion_after']:.2f}"


def _pair_percent(pair: str) -> str:
    return f"{round(_standalone()['the_pairs_the_audit_acted_on'][pair]['share'] * 100)}%"


def _pair_runs(pair: str) -> str:
    return _word(_standalone()["the_pairs_the_audit_acted_on"][pair]["runs_that_placed_both"])


def _gaining_group(code: str) -> str:
    """The group a criterion sits closest to, named as the artefact names it.

    Read rather than written because the names are Czech and no tracked file
    outside the declared list may carry Czech text. The test that enforces that
    is `test_only_named_files_contain_czech`, and a group name typed in here
    would fail it -- correctly: a name typed in a second place is a name that
    goes stale in one of them.
    """
    return _standalone()["criteria"][code]["closest"]["group"]


#: (what holds the sentence, how to read it, the sentence with {n}, what derives
#: n). The sentence may be a callable, for the one that has to name a group in
#: the investigator's own Czech.
RECORD_FIGURES = (
    (
        CZECH,
        _note,
        "{n} independent clusterings",
        lambda: _word(len(load(FINAL)["runs_used"])).capitalize(),
    ),
    (
        CZECH,
        _note,
        "{n} of the eight hold when the question is changed",
        lambda: _word(load(FINAL)["shipped"]["above_the_stable_threshold"]).capitalize(),
    ),
    (CZECH, _note, "their closest group is at {n}", _closest_range),
    (
        CZECH,
        _note,
        lambda: "`" + _gaining_group("K23") + "` would fall from {n}",
        lambda: _rehomed(_gaining_group("K23")),
    ),
    (
        CZECH,
        lambda: _rejoined("K36"),
        "grouped with K28 in {n} of runs",
        lambda: _pair_percent("K28-K36"),
    ),
    (
        CZECH,
        lambda: _rejoined("K29"),
        "grouped with K11 in {n} of runs",
        lambda: _pair_percent("K11-K29"),
    ),
    (
        CZECH,
        lambda: _rejoined("K37"),
        "grouped with K01 in every one of the {n} runs",
        lambda: _pair_runs("K01-K37"),
    ),
    (
        READ_ALOUD,
        lambda: load(READ_ALOUD)["what_this_is"],
        "all {n} criteria",
        lambda: _word(len(load(READ_ALOUD)["verbatim_answers"])),
    ),
    # The translator's own round trip. The prose and the number are in the same
    # file, one block apart, which is the easiest kind of figure to leave behind
    # when the measurement is redone -- and this one was redone twice.
    (
        INSTRUMENT,
        lambda: load(INSTRUMENT)["reason"],
        "mean chrF {n},",
        lambda: str(_round_trip()["mean_chrf"]),
    ),
    (
        INSTRUMENT,
        lambda: load(INSTRUMENT)["reason"],
        "{n} of forty turns under the 0.50 floor",
        lambda: _word(_round_trip()["below_floor"]),
    ),
    # The count of candidates with no rule, in the record of the read-aloud. It
    # is right today and it is the kind that moves the next time a rule is
    # written for one of them, in a file nobody will reopen.
    (
        READ_ALOUD,
        lambda: load(READ_ALOUD)["what_was_not_checked"],
        "the {n} candidates that carry no measurement rule",
        lambda: _word(_without_a_rule()),
    ),
)


def c9_record_figures() -> list[dict]:
    """Every registered figure in a record, against the artefact that derives it."""
    out = []
    for path, reader, sentence, deriver in RECORD_FIGURES:
        text = re.sub(r"\s+", " ", reader())
        template = sentence() if callable(sentence) else sentence
        holds = deriver()
        if template.format(n=holds) in text:
            continue
        # What the sentence says instead. With text after the figure the lazy
        # capture stops at it; with the figure at the end of the template there
        # is nothing to stop at, so it takes a bounded run and is cut at the
        # first clause break -- the first version read one character and
        # reported that a range of `0.24 to 0.28` said `0`.
        prefix, _, suffix = template.partition("{n}")
        pattern = re.escape(prefix) + (
            r"(.{1,30}?)" + re.escape(suffix) if suffix else r"(.{1,30})"
        )
        found = re.search(pattern, text)
        says = found.group(1) if found else None
        if says and not suffix:
            # `\. ` and not `\.`: a period inside a decimal is not a clause end.
            says = re.split(r"[,;]|\. | and | -- ", says)[0].strip().rstrip(".")
        out.append(
            finding(
                "C9 a figure in a record",
                path,
                says or "the sentence is not published",
                FINAL if path == CZECH else path,
                holds,
                template,
            )
        )
    return out


# --- C10 the first rater's notes against the catalog that answered them -----

RATER_COMMENTS = "research/gen2/catalog/rater-comments-2026-11-02.json"
CATALOG = "research/gen2/catalog/catalog.json"


def _reader_is_named() -> bool:
    return any(
        "The reader was named" in candidate.get("definition", "")
        for candidate in load(CATALOG)["candidates"]
        if candidate["id"] == "K13"
    )


#: What the record may call open, and the expression that decides whether it
#: still is. A disposition is prose and cannot be re-derived in general; these
#: are the two the catalog settles. They are declared one by one, and matched
#: against `open_items` by equality rather than against the prose beside it,
#: because the corrected prose names both items in a clause about their own
#: history -- a substring test would fire on the sentence that records the fix.
OPEN_ITEMS_THE_CATALOG_SETTLES = (
    (
        "K13",
        _reader_is_named,
        f"{CATALOG} K13.definition records that the reader was named on 2026-11-02",
    ),
    (
        "the tension field",
        lambda: "tensions_policy" in load(CATALOG),
        f"{CATALOG} carries tensions_policy, and nine candidates carry `tensions`",
    ),
)


def c10_rater_comments() -> list[dict]:
    """His notes, their count, and what the record still calls open.

    Written on 2026-11-02 and overtaken the same day: two of the items it calls
    open were closed hours later, and the sentence saying so stood for thirteen
    days because no check read a disposition against the instrument. Most of a
    disposition is an argument and stays unchecked; what is checkable is the
    count, the candidates it names, and the open list.
    """
    record = load(RATER_COMMENTS)
    ids = {candidate["id"] for candidate in load(CATALOG)["candidates"]}
    out = []

    stated = record["counts"]["comments"]
    if stated != len(record["comments"]):
        out.append(
            finding(
                "C10 the rater's notes",
                f"{RATER_COMMENTS} counts.comments",
                stated,
                f"{RATER_COMMENTS} comments",
                len(record["comments"]),
                "the count counts the list it sits on",
            )
        )

    for comment in record["comments"]:
        if comment["candidate"] not in ids:
            out.append(
                finding(
                    "C10 the rater's notes",
                    f"{RATER_COMMENTS} comments",
                    comment["candidate"],
                    f"{CATALOG} candidates",
                    "absent",
                    "a note is recorded against a candidate the catalog does not hold",
                )
            )

    for name, settled, where in OPEN_ITEMS_THE_CATALOG_SETTLES:
        if name in record["open_items"] and settled():
            out.append(
                finding(
                    "C10 the rater's notes",
                    f"{RATER_COMMENTS} open_items",
                    f"{name} is open",
                    where,
                    "it is decided",
                    "the record calls an item open that the instrument has settled",
                )
            )
    return out


CHECKS = (
    ("C1", c1_pool, True),
    ("C2", c2_version, True),
    ("C3", c3_pilot, False),
    ("C4", c4_executed, False),
    ("C5", c5_affects, False),
    ("C6", c6_state_words, False),
    ("C7", c7_execution_evidence, False),
    ("C8", c8_served_purposes, False),
    ("C9", c9_record_figures, False),
    ("C10", c10_rater_comments, False),
)


def would_be_scanned_but_untracked() -> list[str]:
    """Files this report will start counting the moment somebody adds them.

    `claim_bearing()` reads `git ls-files`, so the count is a fact about the
    index and not about the working tree. Write the report, then `git add` a new
    claim-bearing file, and the report is stale before the commit that carries
    it: the file becomes tracked, the count rises by one, and the suite fails on
    a repository nobody has edited since. A protocol snapshot does this every
    time the protocol is amended.
    """
    out = subprocess.run(
        ["git", "ls-files", "-z", "--others", "--exclude-standard"],
        capture_output=True,
        text=True,
        cwd=REPO,
    ).stdout.split("\0")
    return sorted(
        name
        for name in out
        if name
        and name not in NOT_SCANNED
        and Path(name).suffix in (".json", ".md", ".py", ".html")
        and (
            name.startswith(("research/", "paper/", "docs/"))
            or name in ("README.md", "CLAUDE.md", "NOTICE")
        )
    )


def run() -> dict:
    paths = claim_bearing()
    found: list[dict] = []
    for _, check, needs_paths in CHECKS:
        found.extend(check(paths) if needs_paths else check())
    live = [f for f in found if not f["dated_record"]]
    historical = [f for f in found if f["dated_record"]]
    triage = pool_triage(paths)
    by_check: dict[str, int] = {}
    for item in live:
        by_check[item["check"]] = by_check.get(item["check"], 0) + 1
    return {
        "version": "audit-v1",
        "marker": "AUTHORED-INVESTIGATOR-TEXT",
        "what_this_is": (
            "Every finding re-derived from the files it is about. Nothing here is written "
            "down as a finding: a finding that stops being true disappears from this file, "
            "and a new one appears without anybody noticing it first."
        ),
        "what_it_cannot_do": (
            "Four classes cannot be computed: two prose sentences contradicting each other, "
            "the present tense used of something not run, a claim buried in a field meant "
            "for something else, and a convention with no source. They are listed under "
            "found_by_reading with their evidence, and reading is not exhaustive."
        ),
        "claim_bearing_files_scanned": len(paths),
        "not_scanned": NOT_SCANNED,
        "counts": {
            "live": len(live),
            "in_dated_records": len(historical),
            "to_triage": len(triage),
            "by_check": by_check,
        },
        "live": live,
        "in_dated_records": historical,
        "to_triage_note": (
            "A number standing beside a word that means a candidate, which is not the "
            "pool's size. These are not findings: the sentence is as often a correct "
            "statement about a part of the pool as a stale statement about its size, and "
            "no pattern tells those apart. They are printed so that narrowing the "
            "registry above cannot make anything invisible."
        ),
        "to_triage": triage,
        "found_by_reading": FOUND_BY_READING,
        "dated_records": DATED_RECORDS,
    }


def main() -> int:
    report = run()
    if "--write" in sys.argv:
        out = HERE / "audit-findings.json"
        out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"wrote {out.relative_to(REPO).as_posix()}")
        # This report counts the files `git ls-files` returns, so writing it
        # before `git add` and committing after is how it goes stale between
        # one command and the next: the new file becomes tracked, the count
        # goes up by one, and the suite fails on a repository nobody touched.
        # It happened twice, and the second time it reached CI on main.
        for name in would_be_scanned_but_untracked():
            print(f"NOT YET IN GIT, run again after adding it: {name}")
    counts = report["counts"]
    print(f"scanned {report['claim_bearing_files_scanned']} claim-bearing files")
    print(f"live findings: {counts['live']}   in dated records: {counts['in_dated_records']}")
    for check, number in sorted(counts["by_check"].items()):
        print(f"   {check}: {number}")
    print()
    for item in report["live"]:
        print(f"{item['check']}  {item['path']}")
        print(f"      says   {item['says']!r}")
        print(f"      holder {item['holder']} holds {item['holds']!r}")
        if item["note"]:
            print(f"      {item['note']}")
    return 1 if counts["live"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
