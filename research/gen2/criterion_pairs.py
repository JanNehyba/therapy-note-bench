# -*- coding: utf-8 -*-
"""Every claim the catalog makes that one criterion relates to another, as pairs.

The catalog has carried an `overlaps` string on all forty-eight candidates since
it was written, and nothing has ever read one. `render_catalog.py` prints it as a
row on a page and `catalog.py` checks that it is non-empty text; no code turns it
into the thing it is, which is forty-eight claims about which criteria go
together. The structured `tensions` field, added on 2026-11-02 when the first
rater asked how a note could satisfy every criterion at once, is in the same
state: nothing validates it and nothing draws it.

They are the development set for clustering the criteria, and the reason they are
worth having is the date. Both were written before any clustering existed and
before the panel answered anything, so agreement with them is a check that does
not depend on seeing the result first. They are **not** the criterion: that is
the raters' own answers on the Podobnost tab, which do not exist yet. This file
says so in its own payload rather than leaving it to be assumed.

**The prose is not a list of codes and reading it as one would record claims it
denies.** Four shapes have to be kept apart:

* A bare list: ``K02, K17.``
* A range: ``K02-K04``, which means three criteria.
* A lead verb: ``Runs through K01, K05, K06.``, ``Encompasses K05, K10, K12.``,
  ``A breakdown over K05, K08.`` -- the direction is in the verb.
* A remark after a semicolon, which can name further codes in order to say they
  are *something else*. K11's economy reads ``K05, K12; repetition is K31 and
  density K29.`` -- K31 and K29 are the criteria it is being distinguished from,
  and a parser that appends them to the overlap list has written down the
  opposite of what the sentence says.

So every pair records the segment it came from, the fragment it was read out of,
and the gloss in parentheses if there was one, and nothing here decides what a
relation means. A consumer that wants only the positive claims takes
``where == "list"``; the remark pairs are carried because they are real
adjacencies and dropping them would lose what the sentence was distinguishing.

**Direction is kept.** The source is not symmetric: K13 names K12 and K29, while
K24 names K13 and K14 and K13 names neither. A reciprocated pair is a stronger
claim than a one-sided one, so the undirected view carries which it is instead
of flattening them together.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / "criterion-pairs.json"

#: The investigator reading all forty-eight criteria aloud, before the panel had
#: a sheet. Its `merge_proposals` are the third source of the development set.
READ_ALOUD = HERE / "catalog" / "panel-read-aloud-2026-10-26.json"

#: Which of the seven `merge_proposals` are claims that two criteria are the same
#: thing. Decided by reading them, written here, and keyed on the codes the entry
#: names, because the alternative is a parser guessing from prose -- and guessing
#: got K23 wrong on the first attempt: the entry names two codes and reads like a
#: claim, while the record says *he chose nothing on the offered merge*. Counting
#: it would attribute to him a pair he declined.
#:
#: An entry that is not in this table stops the build rather than being skipped,
#: so a new one cannot be lost by silence.
CLASSIFIED: dict[tuple[str, ...], dict] = {
    ("K17", "K02"): {
        "is_a_pair_claim": False,
        "because": (
            "The record says of itself 'Not a merge proposal': he named K17, reached for the "
            "question of who said what, and corrected himself -- 'ale to je asi jine "
            "kriterium'. What it found is that the name sent him somewhere the statement did "
            "not, which is a finding about the name."
        ),
    },
    ("K44", "K45", "K47", "K41"): {
        "is_a_pair_claim": True,
        "because": (
            "One claim covering the grammar criteria of the language layer, asked three times "
            "over: he would group them into grammar being observed, and found the set too "
            "finely cut."
        ),
    },
    ("K42", "K48"): {
        "is_a_pair_claim": True,
        "because": (
            "The only pair he named that the catalog does not record directly, which makes it "
            "the one claim here that the overlaps cannot already answer."
        ),
    },
    ("K18", "unnamed"): {
        "is_a_pair_claim": False,
        "because": (
            "He felt a duplicate and did not say against what. The record notes the catalog's "
            "first candidate without asserting it, which is the right way round: filling the "
            "other half from the catalog would invent the claim this set exists to check."
        ),
    },
    ("K07", "unnamed"): {
        "is_a_pair_claim": False,
        "because": "Same shape as K18: a duplicate felt and not named.",
    },
    ("K05", "unnamed"): {
        "is_a_pair_claim": False,
        "because": (
            "Same shape again. K05 and K07 each point at the other without either being "
            "named, which is what the catalog records between them -- and an inference from "
            "two silences is still an inference."
        ),
    },
    ("K23", "K22"): {
        "is_a_pair_claim": False,
        "because": (
            "He chose nothing on the offered merge. His answer was an objection that the "
            "statement is double, which is about a wording and comes from the source: "
            "MentalCLOUDS' acceptability parameters mix one property of the text with five "
            "about what working with it costs. Reading this as his pair claim would credit "
            "him with a merge he declined."
        ),
    },
}

sys.path.insert(0, str(HERE / "catalog"))
import catalog as catalog_mod  # noqa: E402

#: The day this was derived. The point of the artefact is that it precedes any
#: clustering and any panel answer, so the date is the claim and not decoration.
BUILT_ON = "2026-11-05"

#: A code as the prose writes it, and a range of them.
CODE = re.compile(r"\bK(\d\d)\b")
RANGE = re.compile(r"\bK(\d\d)\s*-\s*K?(\d\d)\b")

#: Verbs that carry a direction, read off the forty-eight strings rather than
#: imagined. They are recorded, not interpreted: "encompasses" and "runs through"
#: are different relations and neither is "overlaps with".
LEADS = ("Runs through", "Encompasses", "A breakdown over")

#: Words that mark a gloss as distinguishing rather than joining. A supplement
#: to the structural rule, not the rule itself: K11's remark names two codes to
#: set them apart and contains none of these, which is why the segment a pair
#: came from is what decides whether it needs reading.
CUES = ("not ", "inverts", "flip", "rather than", "instead", "nor ")


def _glosses(fragment: str) -> dict[str, str]:
    """{code: the parenthesised gloss that follows it}, where there is one."""
    out: dict[str, str] = {}
    for match in re.finditer(r"\bK(\d\d)\b\s*\(([^)]*)\)", fragment):
        out[f"K{match.group(1)}"] = match.group(2).strip()
    return out


def _read(fragment: str) -> list[dict]:
    """Every code in one fragment, with how it was written there.

    A range is expanded and each member says which range it came from, because
    `K02-K04` is one piece of prose and three claims, and a reader checking the
    artefact against the catalog has to find the words that produced it.
    """
    gloss = _glosses(fragment)
    spans: list[tuple[int, int, str, str]] = []
    for match in RANGE.finditer(fragment):
        low, high = int(match.group(1)), int(match.group(2))
        if low > high:
            continue
        for number in range(low, high + 1):
            spans.append((match.start(), match.end(), f"K{number:02d}", match.group(0)))
    covered = [(m.start(), m.end()) for m in RANGE.finditer(fragment)]
    for match in CODE.finditer(fragment):
        if any(start <= match.start() < end for start, end in covered):
            continue
        spans.append((match.start(), match.end(), f"K{match.group(1)}", match.group(0)))
    spans.sort()
    return [
        {"code": code, "verbatim": verbatim, "gloss": gloss.get(code)}
        for _, _, code, verbatim in spans
    ]


def _lead(text: str) -> str | None:
    for lead in LEADS:
        if text.strip().startswith(lead):
            return lead
    return None


def from_overlaps(catalog: dict) -> tuple[list[dict], list[dict]]:
    """The pairs, and the entries whose prose has to be read by a person.

    The second list is not an error list. It is the entries where the sentence
    does something other than name companions -- a remark after a semicolon, or a
    gloss that distinguishes -- and a clustering that treats those as positive
    claims is asserting what the catalog denies.
    """
    pairs: list[dict] = []
    read_these: list[dict] = []
    for candidate in catalog["candidates"]:
        source = candidate["id"]
        text = candidate["overlaps"]
        listed, _, remark = text.partition(";")
        lead = _lead(listed)
        for segment, name in ((listed, "list"), (remark, "remark")):
            for found in _read(segment):
                if found["code"] == source:
                    continue
                pairs.append(
                    {
                        "from": source,
                        "to": found["code"],
                        "kind": "overlaps",
                        "where": name,
                        "verbatim": found["verbatim"],
                        "gloss": found["gloss"],
                        "lead": lead if name == "list" else None,
                    }
                )
        cues = sorted({cue.strip() for cue in CUES if cue in text.lower()})
        if remark.strip() or cues:
            read_these.append(
                {
                    "candidate": source,
                    "text": text,
                    "why": "a remark after a semicolon" if remark.strip() else "a gloss",
                    "cues": cues,
                    "codes_in_the_remark": [f["code"] for f in _read(remark)],
                }
            )
    return pairs, read_these


def from_tensions(catalog: dict) -> list[dict]:
    """The structured field, read as pairs and as nothing more.

    Its own policy says `Nothing here weighs a pair: which side gives way is for
    the panel and the meeting, and no score reads this field.` That holds here:
    a tension is carried as a relation with its resource, and the expectation it
    creates for clustering is the opposite of an overlap's.
    """
    pairs = []
    for candidate in catalog["candidates"]:
        for entry in candidate.get("tensions") or []:
            pairs.append(
                {
                    "from": candidate["id"],
                    "to": entry["with"],
                    "kind": "tension",
                    "competes_for": entry.get("competes_for"),
                    "already_recorded_at": entry.get("already_recorded_at"),
                }
            )
    return pairs


def from_read_aloud(payload: dict) -> tuple[list[dict], list[dict]]:
    """The investigator's own pairs, and the entries that are not pairs.

    Seven `merge_proposals` are not seven pairs and reading them as such would
    invent claims this set exists to check against. One says of itself that it
    is not a merge proposal: he named K17 and K02 and corrected himself. Three
    name one side only -- a duplicate felt at K18, K07 and K05 and not said
    against what -- and the record notes the catalog's first candidate without
    asserting it, which is the right way round. One is an objection that a
    statement is double, which is about a wording and not about a pair.

    Two are usable: the grammar group of four codes in one claim, and K42-K48,
    the only pair he named that the catalog does not record directly. The group
    becomes six pairs, each marked as coming from one claim, because six
    observations and one observation about six pairs are different evidence.
    """
    pairs: list[dict] = []
    not_claims: list[dict] = []
    for entry in payload["merge_proposals"]:
        key = tuple(entry["named"])
        if key not in CLASSIFIED:
            raise SystemExit(f"unclassified merge proposal {key}; read it and record which it is")
        verdict = CLASSIFIED[key]
        reading = entry["reading"]
        if not verdict["is_a_pair_claim"]:
            not_claims.append(
                {
                    "named": entry["named"],
                    "why_it_is_not_a_pair": verdict["because"],
                    "the_record_says": reading,
                    "his_words": entry["his_words"],
                }
            )
            continue
        group = sorted(code for code in entry["named"] if CODE.fullmatch(code))
        for i, one in enumerate(group):
            for other in group[i + 1 :]:
                pairs.append(
                    {
                        "from": one,
                        "to": other,
                        "kind": "merge_proposal",
                        "where": "named",
                        "group": group,
                        "from_one_claim": len(group) > 2,
                        "reading": reading,
                    }
                )
    return pairs, not_claims


def contradictions(pairs: list[dict], tensions: list[dict]) -> list[dict]:
    """Pairs one criterion claims as an overlap and the other sets apart.

    Found by the first test written against this artefact, which expected
    K11-K31 to be absent from the clean claims and found it there. It is not a
    fault in the reading: K11's economy says `repetition is K31`, setting it
    apart, while K31's redundancy lists K11 as an overlap. Both sentences are
    defensible on their own and as pair claims they disagree, and nobody could
    see it before because nothing read the prose.

    One of the two is worse than a disagreement. K11-K29 is *also* in the
    tensions list, so one pair carries three incompatible labels in one file:
    economy sets density apart, density claims economy as an overlap, and the
    tensions field says the two compete for the same resource. The panel's
    duplicate question is the right place for that and it is not asked yet.
    """
    listed: set[tuple[str, str]] = set()
    remarked: set[tuple[str, str]] = set()
    said: dict[tuple[str, str], dict[str, str]] = {}
    for pair in pairs:
        key = tuple(sorted((pair["from"], pair["to"])))
        (listed if pair["where"] == "list" else remarked).add(key)
        said.setdefault(key, {})[pair["from"]] = pair["where"]
    tense = {tuple(sorted((t["from"], t["to"]))) for t in tensions}
    out = []
    for key in sorted(listed & remarked):
        out.append(
            {
                "pair": list(key),
                "claimed_by": sorted(c for c, where in said[key].items() if where == "list"),
                "distinguished_by": sorted(
                    c for c, where in said[key].items() if where == "remark"
                ),
                "also_a_tension": key in tense,
                "why_it_matters": (
                    "One side names the other as measuring the same thing and the other "
                    "sets it apart. A clustering cannot satisfy both, so this pair is left "
                    "out of the clean claims and reported here instead."
                    + (
                        " And the tensions field says the two compete for one resource, so "
                        "the pair carries three incompatible labels in one file."
                        if key in tense
                        else ""
                    )
                ),
            }
        )
    return out


def undirected(pairs: list[dict], kind: str, *, directed: bool = True) -> list[dict]:
    """One row per unordered pair.

    `directed` says whether the source had a direction to report. The overlaps
    do: K24 names K13 and K13 does not name K24, so which side spoke is a fact
    about the claim and reciprocity makes it stronger. A merge proposal over a
    group of criteria has no direction at all -- it is one claim about the group
    -- so reporting a `named_by` for it would be publishing the order this code
    happened to sort them in as if the investigator had said it.
    """
    seen: dict[tuple[str, str], set[str]] = {}
    group: dict[tuple[str, str], list[str] | None] = {}
    for pair in pairs:
        if pair["kind"] != kind:
            continue
        key = tuple(sorted((pair["from"], pair["to"])))
        seen.setdefault(key, set()).add(pair["from"])
        group[key] = pair.get("group")
    if directed:
        return [
            {"pair": list(key), "named_by": sorted(by), "reciprocated": len(by) == 2}
            for key, by in sorted(seen.items())
        ]
    return [
        {
            "pair": list(key),
            "group": group[key],
            "from_one_claim": len(group[key] or []) > 2,
        }
        for key in sorted(seen)
    ]


def problems(
    catalog: dict,
    pairs: list[dict],
    tensions: list[dict],
    proposed: list[dict] | None = None,
) -> list[str]:
    """What would make this artefact a record of something it did not read."""
    out: list[str] = []
    known = set(catalog_mod.ids(catalog, "candidates"))
    for pair in pairs + tensions + list(proposed or []):
        for side in ("from", "to"):
            if pair[side] not in known:
                out.append(f"{pair['from']}: {pair[side]} is not a candidate")

    # Nothing silently dropped: every code the prose contains is a pair, or is
    # the candidate's own id. A parser that quietly loses one is worse than one
    # that fails, because the artefact still looks complete.
    for candidate in catalog["candidates"]:
        source = candidate["id"]
        text = candidate["overlaps"]
        want = {f["code"] for f in _read(text)} - {source}
        have = {p["to"] for p in pairs if p["from"] == source}
        missing = sorted(want - have)
        if missing:
            out.append(f"{source}: read from the prose but not paired: {' '.join(missing)}")
        if not want:
            out.append(f"{source}: overlaps names no criterion at all: {text!r}")

    # The tensions field is validated here because nothing else validates it.
    both = {(t["from"], t["to"]) for t in tensions}
    for one, other in sorted(both):
        if (other, one) not in both:
            out.append(f"tension {one}-{other} is recorded on one side only")
    for tension in tensions:
        if not tension.get("competes_for"):
            out.append(f"tension {tension['from']}-{tension['to']} names no resource")
    return out


def build(catalog: dict) -> dict:
    pairs, read_these = from_overlaps(catalog)
    tensions = from_tensions(catalog)
    aloud = json.loads(READ_ALOUD.read_text(encoding="utf-8"))
    proposed, not_claims = from_read_aloud(aloud)
    listed = [p for p in pairs if p["where"] == "list"]
    clashes = contradictions(pairs, tensions)
    return {
        "what_this_is": (
            "Every pair claim this project recorded before any clustering existed: the "
            "catalog's candidates[].overlaps and candidates[].tensions, and the "
            "investigator's own merge proposals from reading all forty-eight criteria "
            "aloud on 2026-10-26. Derived, not authored: regenerate it with "
            "research/gen2/criterion_pairs.py --write."
        ),
        "built_on": BUILT_ON,
        "why_the_date_matters": (
            "Both sources were written before any clustering existed and before the panel "
            "answered anything, so agreement with them is a check that does not depend on "
            "having seen the clusters. The panel has answered nothing as of this date."
        ),
        "what_it_is_not": (
            "Not the criterion for a clustering. That is the raters' own answers on the "
            "Podobnost tab, which the protocol designates and which do not exist yet: a "
            "pair any rater names is reported with their wording, a pair two or more name "
            "is published as a candidate duplicate and compared with what overlaps already "
            "records, and nothing is merged in this round. This is the development set."
        ),
        "how_to_read_a_pair": (
            "`where` is the segment of the sentence a pair came from. `list` is a positive "
            "claim that two criteria go together. `remark` is prose after a semicolon, "
            "which in this catalog names a criterion in order to distinguish it: K11 reads "
            "'K05, K12; repetition is K31 and density K29', so K31 and K29 are what economy "
            "is not. A consumer that wants only the positive claims takes `where == list`. "
            "`lead` carries the verb where the prose had one, because 'encompasses' and "
            "'runs through' are not 'overlaps with' and this file does not flatten them."
        ),
        "expectation_for_clustering": (
            "An overlap pair is expected to fall in one cluster and a tension pair is "
            "expected not to: two criteria that compete for the same resource behave in "
            "opposite directions in use. A tension pair inside one cluster is a finding to "
            "report, not an error to fix."
        ),
        "how_to_count_the_merge_proposals": (
            "Seven entries, two pair claims. One says of itself that it is not a merge "
            "proposal: he named K17 and K02 and corrected himself. Three name one side "
            "only -- a duplicate felt at K18, K07 and K05 and not said against what -- and "
            "filling the other half from the catalog would invent the claim this set "
            "exists to check against. One objects that a statement is double, which is "
            "about a wording. The grammar group is four codes in one claim and expands to "
            "six pairs, each marked `from_one_claim`, because six observations and one "
            "observation about six pairs are not the same evidence."
        ),
        "counts": {
            "candidates": len(catalog["candidates"]),
            "overlap_pairs": len(pairs),
            "overlap_pairs_from_the_list": len(listed),
            "overlap_pairs_from_a_remark": len(pairs) - len(listed),
            "overlap_pairs_undirected": len(undirected(pairs, "overlaps")),
            "overlap_pairs_reciprocated": sum(
                1 for row in undirected(pairs, "overlaps") if row["reciprocated"]
            ),
            "tension_pairs_undirected": len(undirected(tensions, "tension")),
            "entries_to_read": len(read_these),
            "claimed_one_way_and_distinguished_the_other": len(clashes),
            "merge_proposal_entries": len(aloud["merge_proposals"]),
            "merge_proposal_pairs_undirected": len(
                undirected(proposed, "merge_proposal", directed=False)
            ),
            "merge_proposal_entries_that_are_not_pairs": len(not_claims),
        },
        "overlaps": pairs,
        "tensions": tensions,
        "merge_proposals": proposed,
        "claimed_one_way_and_distinguished_the_other": clashes,
        "merge_proposal_entries_that_are_not_pairs": not_claims,
        "undirected": {
            "overlaps": undirected(pairs, "overlaps"),
            "tensions": undirected(tensions, "tension"),
            "merge_proposals": undirected(proposed, "merge_proposal", directed=False),
        },
        "entries_to_read": read_these,
    }


def main() -> int:
    catalog = catalog_mod.load()
    payload = build(catalog)
    found = problems(
        catalog, payload["overlaps"], payload["tensions"], payload["merge_proposals"]
    )
    for line in found:
        print(line)
    if "--write" in sys.argv:
        if found:
            print("nothing written; the pairs do not account for the prose")
            return 2
        # `newline="\n"` because `write_text` writes CRLF on this machine, and
        # every other artefact here is LF. `.gitattributes` normalises it on the
        # way into the index, so the committed file was never wrong -- but a
        # regeneration that changes nothing should not leave the file looking
        # modified, which is how a real change gets lost in the noise.
        OUT.write_text(
            json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"wrote {OUT.relative_to(REPO).as_posix()}")
    counts = payload["counts"]
    print(
        f"overlaps: {counts['overlap_pairs']} directed, "
        f"{counts['overlap_pairs_undirected']} undirected, "
        f"{counts['overlap_pairs_reciprocated']} reciprocated | "
        f"from a remark: {counts['overlap_pairs_from_a_remark']} | "
        f"tensions: {counts['tension_pairs_undirected']} | "
        f"merge proposals: {counts['merge_proposal_pairs_undirected']} pairs from "
        f"{counts['merge_proposal_entries']} entries, "
        f"{counts['merge_proposal_entries_that_are_not_pairs']} of which are not pairs | "
        f"to read: {counts['entries_to_read']} | "
        f"claimed one way and distinguished the other: "
        f"{counts['claimed_one_way_and_distinguished_the_other']}"
    )
    return 2 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
