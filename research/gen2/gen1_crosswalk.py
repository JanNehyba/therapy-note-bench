# -*- coding: utf-8 -*-
"""What generation 1 already measured, against what generation 2 proposes to.

The investigator asked whether generation 2 is worse than generation 1, and
whether it works with what generation 1 found. The honest answer needed a
comparison that nobody had made: `prior-proposals.json` carries a rule from
2026-09-11 that the legacy registry must not be fed into literature extraction,
and *compare only after a literature-pool snapshot is frozen*. The snapshot was
frozen long ago and the comparison was never run. One of forty-eight candidates
mentions generation 1 at all.

This builds it from the two sides that exist: `results/rows.jsonl`, which is
what generation 1 measured, and `catalog/catalog.json`, which is what generation
2 proposes. It produces three lists.

**Shared.** A generation-2 candidate whose construct a generation-1 column
already scores. For each one it carries how far that column spread the systems,
because a candidate the old instrument could not separate is a candidate the new
one has to operationalise differently or not at all.

**Only in generation 1.** Columns with no candidate behind them, which is how a
measure gets dropped by being forgotten rather than by being decided against.

**Only in generation 2.** Candidates with no generation-1 column, which is the
part that is genuinely new and therefore has no prior evidence that it works.

The spread is computed inside one comparability group, because columns from
different judges or harness versions are different instruments and a range
across them would be a range over the instrument rather than over the systems.
The group chosen per track is the one covering the most systems; which one it
was is recorded in the output so the figures can be re-derived.

**What this does not do.** It does not claim a candidate is bad because its
generation-1 cousin saturated. AnnoMI is motivational-interviewing demos, so a
floor on `assessment-goals` may be the corpus and not the measure, and a ceiling
on `organized` may be a judge that gives fives. It says where the new instrument
is about to spend effort on something the old one could not separate, which is a
question to answer before the pilot and not after it.

The mapping itself is a judgement. Each pair carries the reason it was made, so
a reader who disagrees can see what was claimed rather than guess.
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROWS = REPO / "results" / "rows.jsonl"
CATALOG = HERE / "catalog" / "catalog.json"
OUT = HERE / "gen1-crosswalk.json"

#: The leaderboard's own rule for what may be compared, minus `track`, which
#: this groups by separately. A range taken across two judges would measure the
#: judges.
GROUP_FIELDS = ("harness_version", "prompt_version", "judge_model", "judge_prompt_version")

#: A column is called saturated when the systems sit within this much of each
#: other on it, as a share of the column's own scale. It is a reading aid and
#: not a threshold anything depends on: the number is printed beside every
#: column so a reader can draw the line somewhere else.
SATURATION = 0.05

#: Each column's scale, so ranges on a 1-to-5 rubric and on a 0-to-1 share can
#: be compared at all. Taken from the instruments, not from the observed values.
SCALES = {
    "faithfulness": 5.0,
    "accurate": 5.0,
    "comprehensible": 5.0,
    "organized": 5.0,
    "succinct": 5.0,
    "synthesized": 5.0,
    "thorough": 5.0,
    "useful": 5.0,
    "accuracy": 5.0,
    "comprehensiveness": 5.0,
    "expression": 5.0,
    "relevance": 5.0,
    "trustworthiness": 5.0,
    "trace": 5.0,
}

#: candidate -> (generation-1 columns, why the two are the same construct)
MAPPING = {
    "K01": (
        ["faithfulness", "accurate", "accuracy", "trustworthiness"],
        "Whether a statement in the note is supported by the source. TN-Eval's "
        "faithfulness, PDSQI-9's Accurate and two of the five TRACE aspects all score it.",
    ),
    "K03": (
        ["temporal_past", "temporal_next"],
        "Time and change of state. The two temporal columns are this project's own and "
        "were added for exactly this construct.",
    ),
    "K05": (
        ["completeness", "thorough", "comprehensiveness"],
        "How much of what mattered in the session the note carries. The twenty-three "
        "TN-Eval section items are the per-item form of the same thing.",
    ),
    "K07": (
        ["relevance"],
        "Whether what the note selects suits its reader and purpose.",
    ),
    "K09": (
        ["synthesized"],
        "PDSQI-9's Synthesized is whether the note draws the material together into a "
        "reading rather than listing it, which is what justification of created relations asks.",
    ),
    "K11": (
        ["conciseness", "succinct"],
        "Whether every sentence carries something. Both instruments score it directly.",
    ),
    "K12": (
        ["organized"],
        "PDSQI-9's Organized is structure that helps a reader follow the case.",
    ),
    "K13": (
        ["comprehensible"],
        "PDSQI-9's Comprehensible is whether the intended reader can read it.",
    ),
    "K14": (
        ["stigmatizing"],
        "PDSQI-9 carries one attribute for stigmatising language and K14 is built on it.",
    ),
    "K23": (
        ["useful"],
        "PDSQI-9's Useful is whether a clinician would use the note, which is the half of "
        "K23 that is a property of the text; the five acceptability parameters about what "
        "working with it costs have no generation-1 column.",
    ),
    "K30": (
        ["expression"],
        "TRACE's Expression is whether the language reads as a clinician's.",
    ),
    "K36": (
        ["objective-behavior", "subjective-symptoms"],
        "Weak and partial: the TN-Eval items cover whether behaviour and symptoms are "
        "described, while K36 asks whether the client's experience is there and not only "
        "their behaviour. Recorded because the items are the nearest thing that exists.",
    ),
}

#: Generation-1 columns deliberately left unmapped, with the reason. Listing
#: them is the point: a column nobody mapped is indistinguishable from a column
#: nobody noticed unless the difference is written down.
UNMAPPED = {
    "rouge_l": "Similarity to a reference note, not a property of the note. The catalog "
    "has no candidate for it because a criterion a therapist can judge is the unit it is "
    "built from, and no therapist can judge an n-gram overlap.",
    "bertscore": "Same: an embedding similarity to a reference.",
    "trace": "An aggregate of the five TRACE aspects, which are mapped individually. An "
    "aggregate is not a construct.",
}


def groups() -> dict:
    """Every comparability group in the ledger, with the values it carries."""
    found: dict = defaultdict(lambda: defaultdict(dict))
    for line in ROWS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = (row["track"],) + tuple(str(row.get(f)) for f in GROUP_FIELDS)
        measures = row.get("metrics") or {}
        for kind in ("headline", "detail"):
            for name, value in (measures.get(kind) or {}).items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    found[key][name][row["system_id"]] = float(value)
    return found


def widest_per_judge(found: dict) -> dict:
    """The largest group for each track and judge, which is one instrument each.

    Taking only the single largest group per track was the first version of this
    and it was wrong in a way that inverted the finding. The largest group
    happened to belong to `gemini-3.1-pro-preview`, which gives nearly every
    system a five on the PDSQI-9 attributes, so four columns looked saturated
    when what was saturated was that judge: `comprehensible` spans 0.5% of the
    scale under it and 14.3% under `gpt-5.6-terra`. A range computed under one
    judge is a fact about the judge until a second judge agrees with it.
    """
    per: dict = defaultdict(list)
    for key in found:
        per[(key[0], key[3])].append(key)
    out = {}
    for pair, keys in per.items():
        out[pair] = max(keys, key=lambda k: len({s for c in found[k].values() for s in c}))
    return out


def spread(values: dict) -> dict:
    """How far one column separated the systems, on its own scale."""
    v = list(values.values())
    low, high = min(v), max(v)
    return {
        "systems": len(v),
        "low": round(low, 4),
        "high": round(high, 4),
        "range": round(high - low, 4),
        "sd": round(statistics.pstdev(v), 4),
        "share_at_the_top": round(sum(1 for x in v if x == high) / len(v), 3),
        "share_at_the_bottom": round(sum(1 for x in v if x == low) / len(v), 3),
    }


def run() -> dict:
    found = groups()
    chosen = widest_per_judge(found)
    per_judge: dict = defaultdict(dict)
    for (track, judge), key in chosen.items():
        for name, per_system in found[key].items():
            if len(per_system) < 5:
                continue
            stats = spread(per_system)
            scale = SCALES.get(name, 1.0)
            stats["scale"] = scale
            stats["range_on_scale"] = round(stats["range"] / scale, 4)
            stats["separates"] = stats["range_on_scale"] >= SATURATION
            stats["track"] = track
            per_judge[name][judge] = stats
    # A column counts as separating the systems if any judge separated them on
    # it, and as saturated only when every judge failed to. The alternative
    # reports one judge's generosity as a property of the measure.
    columns: dict = {}
    for name, by_judge in per_judge.items():
        columns[name] = {
            "track": next(iter(by_judge.values()))["track"],
            "scale": next(iter(by_judge.values()))["scale"],
            "per_judge": by_judge,
            "separates": any(s["separates"] for s in by_judge.values()),
            "separates_under_every_judge": all(s["separates"] for s in by_judge.values()),
            "judges": sorted(by_judge),
            "widest_range_on_scale": max(s["range_on_scale"] for s in by_judge.values()),
            "narrowest_range_on_scale": min(s["range_on_scale"] for s in by_judge.values()),
        }

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    labels = {c["id"]: c["label"] for c in catalog["candidates"]}
    ids = sorted(labels)

    shared, unmeasurable = [], []
    for code in ids:
        if code not in MAPPING:
            continue
        names, why = MAPPING[code]
        present = [n for n in names if n in columns]
        if not present:
            continue
        entry = {
            "candidate": code,
            "label": labels[code],
            "gen1_columns": {n: columns[n] for n in present},
            "why_the_same_construct": why,
            "any_column_separates": any(columns[n]["separates"] for n in present),
            "separates_under_every_judge": all(
                columns[n]["separates_under_every_judge"] for n in present
            ),
        }
        shared.append(entry)
        if not entry["any_column_separates"]:
            unmeasurable.append(entry)

    mapped = {n for names, _ in MAPPING.values() for n in names}
    # The twenty-three TN-Eval section items are the per-item form of coverage,
    # whose aggregate is `completeness` and whose candidate is K05. Listing them
    # as unmapped would read as twenty-one forgotten measures.
    section_items = sorted(
        n
        for n in columns
        if n not in mapped and n not in UNMAPPED and columns[n]["track"] == "tneval-soap"
    )
    only_gen1 = sorted(
        n for n in columns if n not in mapped and n not in UNMAPPED and n not in section_items
    )
    only_gen2 = [c for c in ids if c not in MAPPING]

    return {
        "version": "gen1-crosswalk-v1",
        "marker": "AUTHORED-INVESTIGATOR-TEXT",
        "what_this_is": (
            "Generation 1's measured columns set against generation 2's proposed "
            "candidates, built from results/rows.jsonl and catalog/catalog.json."
        ),
        "why_it_exists": (
            "prior-proposals.json forbade feeding the legacy registry into literature "
            "extraction and allowed the comparison once the literature pool was frozen. It "
            "was frozen and the comparison was never made; one candidate of forty-eight "
            "mentions generation 1."
        ),
        "what_it_does_not_say": (
            "That a candidate is bad because the generation-1 column nearest to it "
            "saturated. A floor can be the corpus, AnnoMI being counselling demonstrations "
            "with no medication and no formal diagnosis, and a ceiling can be a judge that "
            "gives fives. It says where generation 2 is about to operationalise something "
            "generation 1 could not separate, which is worth knowing before the pilot runs."
        ),
        "how_a_column_is_read": (
            f"Saturated means the systems sat within {SATURATION:.0%} of the column's own "
            "scale. Every figure is printed, so the line can be drawn elsewhere."
        ),
        "groups_used": [
            dict(zip(("track",) + GROUP_FIELDS, key)) for key in sorted(chosen.values())
        ],
        "counts": {
            "gen1_columns": len(columns),
            "gen1_columns_that_separate": sum(1 for c in columns.values() if c["separates"]),
            "candidates": len(ids),
            "shared": len(shared),
            "shared_where_no_judge_separated_the_systems": len(unmeasurable),
            "only_in_gen1": len(only_gen1),
            "only_in_gen2": len(only_gen2),
        },
        "shared": shared,
        "shared_where_no_judge_separated_the_systems": [e["candidate"] for e in unmeasurable],
        "shared_where_at_least_one_judge_did_not_separate": [
            e["candidate"]
            for e in shared
            if e["any_column_separates"] and not e["separates_under_every_judge"]
        ],
        "only_in_generation_1": {
            "with_a_reason_not_to_map": UNMAPPED,
            "tneval_section_items_covered_by_K05": {
                "items": section_items,
                "note": (
                    "The per-item form of coverage. Their aggregate is `completeness`, "
                    "which is mapped to K05, so they are covered as a construct and not "
                    "as twenty-three separate ones. Generation 2 loses the per-item view "
                    "unless K05's bank is built to keep it, and that view is where "
                    "generation 1's sharpest finding lives: models beat the therapist by "
                    "filling boxes she leaves empty."
                ),
                "on_the_floor_under_every_judge": [
                    n
                    for n in section_items
                    if all(s["high"] <= 0.2 for s in columns[n]["per_judge"].values())
                ],
                "at_the_ceiling_under_every_judge": [
                    n
                    for n in section_items
                    if all(s["share_at_the_top"] >= 0.8 for s in columns[n]["per_judge"].values())
                ],
            },
            "unmapped_and_unexplained": only_gen1,
        },
        "only_in_generation_2": {
            "candidates": only_gen2,
            "note": (
                "No generation-1 column measures these, so nothing in this project's own "
                "results says whether they separate systems. That is what a feasibility "
                "pilot is for; it is also why the pilot is not a ranking."
            ),
        },
    }


def main() -> int:
    report = run()
    if "--write" in sys.argv:
        OUT.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"wrote {OUT.relative_to(REPO).as_posix()}")
    counts = report["counts"]
    for name, value in counts.items():
        print(f"{name}: {value}")
    print("\nsaturated under every judge:")
    for code in report["shared_where_no_judge_separated_the_systems"]:
        entry = next(e for e in report["shared"] if e["candidate"] == code)
        worst = ", ".join(
            f"{n} {c['narrowest_range_on_scale']:.1%}..{c['widest_range_on_scale']:.1%}"
            for n, c in entry["gen1_columns"].items()
        )
        print(f"  {code} {entry['label'][:42]:<42} {worst}")
    print(f"\nat least one judge saw no difference (under {SATURATION:.0%} of the scale):")
    for code in report["shared_where_at_least_one_judge_did_not_separate"]:
        entry = next(e for e in report["shared"] if e["candidate"] == code)
        for name, column in entry["gen1_columns"].items():
            spans = ", ".join(
                f"{j} {s['range_on_scale']:.1%}"
                for j, s in sorted(column["per_judge"].items())
            )
            print(f"  {code} {name:<16} {spans}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
