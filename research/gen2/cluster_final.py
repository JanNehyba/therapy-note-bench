# -*- coding: utf-8 -*-
"""The numbers behind the grouping that is in the sheet, recomputed rather than typed.

`czech.groupings.pragmatic_clusters` holds the eight groups and
`czech.groupings_pragmatic` says why eight criteria stand outside them. Neither
carries a figure, on purpose: this recomputes them from the runs, so a figure
quoted anywhere can be checked and none of them is somebody's memory.

**The stability figure is compared against the criteria the grouping covers, and
that was wrong here once.** The shipped grouping leaves eight criteria out, so a
resampled cut over all forty-five puts them back into groups the shipped ones
exclude, and the Jaccard match is penalised for exactly the removals the repair
was for. Measured on 2026-11-05 that way, the weakest group -- K13, K41, K43 --
scored 0.35 against a **ceiling of 0.30**: it could not have scored higher
however stable it was, and the whole grouping came out at mean 0.60 with nothing above the
threshold. The investigator asked how it could be unstable when the figure had
been recomputed so many times, which is what found it: recomputation was never
the question, and the comparison set was.

Against a cut of the criteria it covers, the shipped grouping scores mean 0.7655
with five of eight above the threshold and one below the line `fpc::clusterboot`
calls untrustworthy. The ceiling of each group is published beside its score so
the same mistake cannot be made silently again: a group whose ceiling is below
1.0 is being measured against the wrong thing.

**The two groupings are compared only where they can be.** Each one's stability
is measured against the criteria it covers, so the shipped 0.7655 over
thirty-seven and the nine-group cut's 0.6975 over forty-five are not a
comparison. Cutting the nine-group version down to the same thirty-seven and
scoring it against the same resamples gives 0.7729 against the shipped 0.7655,
with four groups above the threshold against five. That is the same figure
twice: the repair neither cost stability nor bought any.

**Two bootstraps, because there are two questions.** Resampling the runs asks
whether the grouping depends on which models were asked (mean 0.7655, five of
eight above the threshold). Resampling the criteria asks whether it depends on
which criteria are in the catalog (mean 0.9049, seven of eight), and the gap
between the two says where the uncertainty is: in the models, not in the pool.
The verdicts in `final.json` are read off the run bootstrap, because that is the
unit the method chose, and the sentence in the co-authors' document now has this
measurement behind it rather than a recollection.

**What was withdrawn with it.** A claim that the apparent stability of the
nine-group cut had been built out of nesting -- K01 with K37 and K38, which
travel together in every run while both their definitions read `Distinct from
K01` -- and that separating them left a weaker structure. The nesting is real
and the catalog does say it. What is not true is that removing it cost
stability: that was the mismatched comparison, and the repair improved both
cohesion and stability.
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUNS = HERE / "clustering" / "pragmatic-runs.json"
CZECH = HERE / "catalog" / "czech.json"
CATALOG = HERE / "catalog" / "catalog.json"
OUT = HERE / "clustering" / "final.json"

#: The ninth clustering, by a Claude agent, kept beside the eight model runs
#: because it is one more independent voice and the consensus used it.
AGENT = HERE / "clustering" / "claude-agent-clustering.json"

#: Resamples. Hennig's method compares each original cluster with the most
#: similar cluster of a resample and averages the Jaccard similarity.
BOOTSTRAP = 200
SEED = 20261105

#: `fpc::clusterboot`'s reading of that average, quoted rather than invented.
THRESHOLDS = {
    "stable": 0.75,
    "pattern_but_membership_doubtful": 0.60,
}


def _consensus():
    spec = importlib.util.spec_from_file_location(
        "gen2_cluster_consensus", HERE / "cluster_consensus.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_cluster_consensus", module)
    spec.loader.exec_module(module)
    return module


def runs() -> list[dict]:
    stored = json.loads(RUNS.read_text(encoding="utf-8"))
    found = [r for r in stored["runs"] if r.get("of")]
    if AGENT.is_file():
        agent = json.loads(AGENT.read_text(encoding="utf-8"))
        found.append(
            {
                "model": "claude-agent",
                "order_seed": 0,
                "of": {
                    code: value
                    for code, value in agent["of"].items()
                    if isinstance(value, str) and value.lower() != "none"
                },
            }
        )
    return found


def shares(cc, rs: list[dict], pool: list[str]) -> dict:
    found = cc.co_clustering(rs)
    out = {}
    for one, other in combinations(pool, 2):
        got, total = found.get((one, other), found.get((other, one), (0, 0)))
        out[(one, other)] = out[(other, one)] = got / total if total else 0.0
    return out


def cohesion(table: dict, members: list[str]) -> float | None:
    pairs = [table[(a, b)] for a, b in combinations(sorted(members), 2)]
    return round(sum(pairs) / len(pairs), 4) if pairs else None


def chain(table: dict, members: list[str]) -> list[str]:
    """The members ordered so the closest pair opens and each next one is nearest.

    The investigator asked for the sheet to print the groups together with the
    closest criteria side by side, and a reading order that came from a reading
    of the names would be a second grouping standing beside the measured one.
    So the distance here is the pair table `cohesion` averages -- the share of
    runs that put two criteria in one group over the runs that placed both --
    and the order and the figure beside it are the same measurement.

    Greedy, not optimal: the closest pair opens, then whichever member is
    closest on average to those already placed. `max` returns the first maximal
    element and the candidates are walked in code order, so a tie goes to the
    lower code and the order is deterministic. Two members have one order.
    """
    members = sorted(members)
    if len(members) < 3:
        return members
    placed = list(max(combinations(members, 2), key=lambda pair: table[pair]))
    while len(placed) < len(members):
        rest = [code for code in members if code not in placed]
        placed.append(
            max(rest, key=lambda code: sum(table[(code, p)] for p in placed) / len(placed))
        )
    return placed


def cut(table: dict, pool: list[str], k: int) -> list[set[str]]:
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

    size = len(pool)
    matrix = [
        [0.0 if i == j else 1 - table[(pool[i], pool[j])] for j in range(size)] for i in range(size)
    ]
    labels = fcluster(linkage(squareform(matrix), method="average"), k, criterion="maxclust")
    out: dict[int, set[str]] = {}
    for code, label in zip(pool, labels, strict=True):
        out.setdefault(int(label), set()).add(code)
    return list(out.values())


def jaccard(one: set, other: set) -> float:
    return len(one & other) / len(one | other) if (one | other) else 0.0


def ceiling(group: set[str], against: list[str]) -> float:
    """The best Jaccard this group could score against any cut of `against`.

    A cut of `against` can at most draw `group & against` as one of its clusters,
    so anything the group holds and the comparison set does not is a point the
    group cannot win back however stable it is. Published beside every score:
    below 1.0 it means the comparison set is the wrong one, which is the mistake
    the module docstring records.
    """
    held = set(against)
    return round(len(group & held) / len(group), 4) if group else 0.0


def stability(
    cc, rs: list[dict], groups: list[set[str]], k: int, against: list[str]
) -> list[float]:
    """Hennig (2007): resample the runs, match each group to its nearest, average.

    `against` is the criteria the resampled cut is taken over, and it has to be
    the criteria the groups cover. Hand it a larger pool and the cut puts the
    criteria the grouping deliberately excluded back into groups the originals
    cannot match, so the Jaccard is penalised for the removals rather than for
    instability.
    """
    rng = random.Random(SEED)
    scores: list[list[float]] = [[] for _ in groups]
    for _ in range(BOOTSTRAP):
        sample = [rs[rng.randrange(len(rs))] for _ in rs]
        drawn = cut(shares(cc, sample, against), against, k)
        for index, group in enumerate(groups):
            scores[index].append(max(jaccard(group, other) for other in drawn))
    return [round(sum(s) / len(s), 4) for s in scores]


def stability_over_criteria(
    cc, rs: list[dict], groups: list[set[str]], k: int, against: list[str]
) -> list[float]:
    """The same measure with the other unit: which criteria were in the pool.

    `clusterboot`'s object bootstrap. Criteria are drawn with replacement and
    the duplicates collapse, so each resample cuts a smaller pool -- which is
    why every group is compared with its own members that survived the draw and
    not with all of them. It answers a different question from the run bootstrap:
    whether the grouping depends on which criteria are in the catalog, rather
    than on which models were asked.
    """
    rng = random.Random(SEED)
    scores: list[list[float]] = [[] for _ in groups]
    for _ in range(BOOTSTRAP):
        sample = sorted({against[rng.randrange(len(against))] for _ in against})
        if len(sample) <= k:
            continue
        drawn = cut(shares(cc, rs, sample), sample, k)
        for index, group in enumerate(groups):
            held = group & set(sample)
            if held:
                scores[index].append(max(jaccard(held, other) for other in drawn))
    return [round(sum(s) / len(s), 4) if s else None for s in scores]


def nearest(found: dict, code: str, groups: dict) -> list[dict]:
    """How close one criterion sits to each group, and on how many runs that rests.

    The share of a pair is the runs that put the two together over the runs that
    placed **both**, so a criterion most clusterings left unplaced has a small
    denominator and its distance is not comparable with one computed over nine
    runs. `runs_behind_each_pair` publishes that denominator, because the record
    has quoted these distances since 2026-11-05 as though they all rested on the
    same evidence, and for the criteria that went unplaced they do not.
    """
    rows = []
    for name, members in groups.items():
        vals = [found.get((code, m), found.get((m, code), (0, 0))) for m in members]
        share = sum(got / total if total else 0.0 for got, total in vals) / len(vals)
        rows.append(
            {
                "group": name,
                "share": round(share, 2),
                "runs_behind_each_pair": [
                    min(total for _, total in vals),
                    max(total for _, total in vals),
                ],
            }
        )
    rows.sort(key=lambda row: -row["share"])
    return rows


#: The four criteria that stand outside because **nothing placed them**. Written
#: here and checked against the record rather than read out of the record's
#: prose: a reason gets reworded, and a set inferred from wording then changes
#: without anybody deciding it. That mistake has been made in this directory
#: before, which is why the other classifier in it is a table too.
NOT_PLACED = ("K07", "K08", "K16", "K23")

#: The four the audit had taken out of groups, which the investigator put back
#: on 2026-11-16 with both counterfactuals measured in front of him. They are
#: inside groups now, so they are not in `outside` any more; the audit's reason
#: for each one is kept in `czech.groupings_pragmatic.rejoined`, because the
#: finding was real and what changed is what follows from it.
REJOINED = ("K29", "K36", "K37", "K38")


def went_back(table: dict, shipped: dict, found: dict, record: dict) -> dict:
    """What the four the audit had removed cost the groups that took them back.

    The evidence for the investigator's decision of 2026-11-16, derived so the
    record's prose can be checked against it: how close each one sits to the
    group it rejoined, how many runs that share rests on, and what the group's
    cohesion was without it and is with it. Two of the three receiving groups
    come out tighter, which is the measure that does not reward nesting, and the
    third comes out looser -- both are published rather than the mean alone.
    """
    out = {}
    for code in REJOINED:
        group = record["rejoined"]["criteria"][code]["rejoined"]
        members = shipped[group]
        without = sorted(set(members) - {code})
        row = next(r for r in nearest(found, code, {group: without}) if r["group"] == group)
        out[code] = {
            "rejoined": group,
            "share": row["share"],
            "runs_behind_each_pair": row["runs_behind_each_pair"],
            "cohesion_without_it": cohesion(table, without),
            "cohesion_with_it": cohesion(table, members),
        }
    return out


def rehoming(table: dict, shipped: dict, found: dict) -> dict:
    """What forcing the unplaceable four into their closest group would cost.

    This is the evidence for leaving them outside, and until 2026-11-08 the only
    place it existed was a sentence in the record saying one group's cohesion
    would drop "from 0.71 to 0.38" -- a figure measured in a session and typed
    into prose, which no file could check and nobody could reproduce. The
    counterfactual is: each of the four joins the group it sits closest to, and
    every group that gains one is measured again.

    It is a counterfactual and not a proposal. A share that rests on one run
    (K08's) is a bad reason to move a criterion either way, and the number of
    runs behind each figure is published beside it in `the_four_that_stand_outside`.
    """
    joined = {name: sorted(members) for name, members in shipped.items()}
    for code in NOT_PLACED:
        joined[nearest(found, code, shipped)[0]["group"]].append(code)
    out = {}
    for name, members in joined.items():
        gained = sorted(set(members) - set(shipped[name]))
        if gained:
            out[name] = {
                "would_gain": gained,
                "cohesion_now": cohesion(table, shipped[name]),
                "cohesion_after": cohesion(table, sorted(members)),
            }
    return out


#: The pairs the audit acted on, each with the catalog's own reason for keeping
#: them apart. The record states their shares as percentages -- "grouped with
#: K28 in 75% of runs" -- and until 2026-11-08 no artefact published a pair
#: share at all, so those sentences could not be checked against anything.
PAIRS_THE_AUDIT_ACTED_ON = (
    ("K01", "K37"),
    ("K01", "K38"),
    ("K05", "K36"),
    ("K28", "K36"),
    ("K11", "K29"),
)


def pairs(found: dict) -> dict:
    """Each acted-on pair as the runs that grouped it over the runs that placed both."""
    out = {}
    for one, other in PAIRS_THE_AUDIT_ACTED_ON:
        got, total = found.get((one, other), found.get((other, one), (0, 0)))
        out[f"{one}-{other}"] = {
            "runs_that_grouped_them": got,
            "runs_that_placed_both": total,
            "share": round(got / total, 2) if total else None,
        }
    return out


def verdict(mean: float) -> str:
    if mean >= THRESHOLDS["stable"]:
        return "stable"
    if mean >= THRESHOLDS["pattern_but_membership_doubtful"]:
        return "pattern, membership doubtful"
    return "not to be trusted"


#: The three the grouping cannot settle. Which three are on the list is a
#: judgement and is declared here rather than computed; every figure beside them
#: is derived, so a drift in the runs or the catalog changes a number instead of
#: leaving a sentence nobody re-read. They stood in a document written for the
#: authors until 2026-11-15, when D41 took this project's judgements of
#: individual criteria out of it before it went to the panel -- and then the
#: questions had nowhere left to be read.
FOR_THE_AUTHORS = ("K08", "K23", "K34")


def agenda(standalone: dict, czech: dict, shipped: dict) -> dict:
    """What each of the three rests on, read from the artefacts that hold it."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    k34 = next(c for c in catalog["candidates"] if c["id"] == "K34")
    block_of = czech["panel_sheet"]["blocks"]["of"]
    group_of = {code: name for name, members in shipped.items() for code in members}

    out: dict[str, dict] = {}
    for code in ("K08", "K23"):
        row = standalone[code]
        out[code] = {
            # Half of this was settled by D46, which left the four nothing placed
            # outside the groups. What the meeting still has is the other half:
            # whether a criterion nothing places is an item in the list at all,
            # or a layer that weights the others and is reported as one. For K08
            # the record already calls it cross-cutting on three grounds, and
            # `operational.json` already counts risk as its own layer, which is
            # a rule that no decision has yet matched.
            "question": (
                "not where it sits -- D46 left it outside the groups -- but whether a "
                "criterion nothing places is an item in the list or a layer that weights "
                "the others, and is reported as one"
            ),
            "what_d46_settled": "that it is rated outside a group and the sheet says so",
            "placed_by_model_runs": row["model_runs_that_placed_it"],
            "of_model_runs": row["model_runs"],
            "runs_answering_that_no_property_settles_it": row[
                "model_runs_answering_no_property_settles_it"
            ],
            "the_claude_agent": row["the_claude_agent"],
            "closest_share": row["closest"]["share"],
            "closest_share_rests_on_runs": row["closest"]["runs_behind_each_pair"],
        }
    out["K34"] = {
        "question": "which block it belongs in, and which of the two procedures measures it",
        "block_on_the_sheet": block_of["K34"],
        "group_in_the_measured_grouping": group_of["K34"],
        "mode_the_catalog_states": k34["mode"],
        "inputs_the_catalog_states": k34["inputs"],
    }
    return out


def main() -> int:
    cc = _consensus()
    rs = runs()
    czech = json.loads(CZECH.read_text(encoding="utf-8"))
    record = czech["groupings_pragmatic"]
    shipped = czech["groupings"][record["grouping"]]
    pool = sorted(json.loads(RUNS.read_text(encoding="utf-8"))["criteria"])
    table = shares(cc, rs, pool)

    groups = [set(members) for members in shipped.values()]
    covered = sorted(set().union(*groups))
    shipped_stability = stability(cc, rs, groups, len(groups), covered)
    over_criteria = stability_over_criteria(cc, rs, groups, len(groups), covered)
    rows = [
        {
            "group": name,
            "criteria": sorted(members),
            # Sorted above, chained here. The sheet prints this one; a test
            # holds `criteria` to sorted order, because the join to czech.json
            # is by membership and must not depend on how a sheet reads.
            "reading_order": chain(table, members),
            "size": len(members),
            "cohesion": cohesion(table, members),
            "stability_over_runs": score,
            "stability_over_criteria": other,
            "ceiling": ceiling(set(members), covered),
            "verdict": verdict(score),
        }
        for (name, members), score, other in zip(
            shipped.items(), shipped_stability, over_criteria, strict=True
        )
    ]

    # The nine-group cut this one was derived from, for the comparison the
    # module docstring explains. Same runs, same distances, one fewer repair.
    # It covers all forty-five criteria, so its own stability is measured over
    # all forty-five -- and that is why the two means do not compare: each is
    # measured against the criteria its own grouping covers. The comparable
    # figure is below, where the nine-group cut is cut down to the same
    # thirty-seven and scored against the same resamples as the shipped one.
    nine = cut(table, pool, 9)
    nine_stability = stability(cc, rs, nine, 9, pool)
    before = [
        {
            "criteria": sorted(group),
            "size": len(group),
            "cohesion": cohesion(table, sorted(group)),
            "stability_over_runs": score,
            "ceiling": ceiling(group, pool),
            "verdict": verdict(score),
        }
        for group, score in zip(nine, nine_stability, strict=True)
    ]
    restricted = [group & set(covered) for group in nine if group & set(covered)]
    restricted_stability = stability(cc, rs, restricted, len(restricted), covered)
    like_for_like = [
        {
            "criteria": sorted(group),
            "size": len(group),
            "stability_over_runs": score,
            "ceiling": ceiling(group, covered),
            "verdict": verdict(score),
        }
        for group, score in zip(restricted, restricted_stability, strict=True)
    ]

    # The eight that stand in no group. The record gives a reason for each and
    # quotes a distance for four of them; those figures were measured against
    # the nine-group version, before the audit changed what the groups hold, and
    # two of them no longer reproduce. Derived here so the record can be checked.
    found = cc.co_clustering(rs)
    model_runs = [r for r in json.loads(RUNS.read_text(encoding="utf-8"))["runs"] if r.get("of")]
    agent_of = json.loads(AGENT.read_text(encoding="utf-8"))["of"] if AGENT.is_file() else {}
    # Checked against the record rather than taken on trust: the four outside
    # are the four nothing placed, and the four that went back are in groups
    # with the audit's own reason kept beside each one.
    assert set(NOT_PLACED) == set(record["outside"]), sorted(record["outside"])
    for code in NOT_PLACED:
        assert not record["outside"][code].startswith("Taken out by the audit"), code
    rejoined = record["rejoined"]["criteria"]
    assert set(REJOINED) == set(rejoined), sorted(rejoined)
    for code in REJOINED:
        reason = rejoined[code]["the_audit_s_reason_for_taking_it_out"]
        assert reason.startswith(("Taken out by the audit", "The same, verbatim")), code
        assert code in shipped[rejoined[code]["rejoined"]], code

    standalone = {}
    for code in sorted(record["outside"]):
        ranked = nearest(found, code, shipped)
        answered = agent_of.get(code)
        standalone[code] = {
            "model_runs_that_placed_it": sum(1 for r in model_runs if r["of"].get(code)),
            "model_runs": len(model_runs),
            "model_runs_answering_no_property_settles_it": sum(
                1 for r in model_runs if code in (r.get("no_property_settles_it") or [])
            ),
            "the_claude_agent": (
                "two groups at once"
                if isinstance(answered, list)
                else "no group"
                if not answered or str(answered).lower() == "none"
                else answered
            ),
            "closest": ranked[0],
            "second_closest": ranked[1],
        }

    def mean(values):
        clean = [v for v in values if v is not None]
        return round(sum(clean) / len(clean), 4) if clean else None

    payload = {
        # The Czech group names are quoted from czech.json, where the
        # investigator's own naming lives, so this file holds Czech and says
        # which kind: authored, not a model's draft.
        "marker": "AUTHORED-INSTRUMENT-TEXT",
        "what_this_is": (
            "The figures behind czech.groupings.pragmatic_clusters, recomputed from the runs. "
            "Regenerate with research/gen2/cluster_final.py."
        ),
        "built_on": "2026-11-05",
        "runs_used": [f"{r['model']}:{r['order_seed']}" for r in rs],
        "criteria": len(pool),
        "bootstrap": {
            "resamples": BOOTSTRAP,
            "seed": SEED,
            "unit": "the runs",
            "the_other_unit": "the criteria",
            "why_both": (
                "The run bootstrap asks whether the grouping depends on which models were "
                "asked; the criterion bootstrap asks whether it depends on which criteria are "
                "in the catalog. They are different questions and the verdicts in this file "
                "are read off the run bootstrap, because that is the one our method chose."
            ),
        },
        "thresholds": {
            **THRESHOLDS,
            "source": "fpc::clusterboot, after Hennig (2007)",
            "caveat": "Stability is not validity: an inflexible method can be stable and wrong.",
        },
        "compared_against": {
            "the_shipped_grouping": len(covered),
            "the_nine_group_cut": len(pool),
            "why": (
                "Each grouping's stability is measured against a cut of the criteria that "
                "grouping covers. The shipped one leaves eight criteria out, so a cut over all "
                f"{len(pool)} would put them back into groups the shipped ones exclude and the "
                "Jaccard would be charged for the removals rather than for instability. The "
                "`ceiling` beside every score is the highest it could reach against the set it "
                "was compared with; anything below 1.0 means the wrong set was used."
            ),
        },
        "shipped": {
            "groups": rows,
            "mean_cohesion": mean([r["cohesion"] for r in rows]),
            "mean_stability": mean([r["stability_over_runs"] for r in rows]),
            "mean_stability_over_criteria": mean([r["stability_over_criteria"] for r in rows]),
            "above_the_stable_threshold": sum(1 for r in rows if r["verdict"] == "stable"),
            "worth_no_trust": sum(1 for r in rows if r["verdict"] == "not to be trusted"),
            "outside_any_group": sorted(record["outside"]),
        },
        "the_nine_group_cut_it_came_from": {
            "groups": before,
            "mean_cohesion": mean([r["cohesion"] for r in before]),
            "mean_stability": mean([r["stability_over_runs"] for r in before]),
            "above_the_stable_threshold": sum(1 for r in before if r["verdict"] == "stable"),
            "restricted_to_the_criteria_the_shipped_grouping_covers": {
                "groups": like_for_like,
                "why": (
                    "The two means above are measured against different sets, so they do not "
                    "compare. This cuts the nine-group cut down to the same thirty-seven "
                    "criteria and scores it against the same resamples as the shipped "
                    "grouping, which is the comparison that is allowed."
                ),
                "mean_stability": mean([r["stability_over_runs"] for r in like_for_like]),
                "above_the_stable_threshold": sum(
                    1 for r in like_for_like if r["verdict"] == "stable"
                ),
            },
        },
        "the_four_that_stand_outside": {
            "why_this_is_here": (
                "The record in czech.groupings_pragmatic.outside gives a reason for each of "
                "these and quotes a distance for them. This derives those distances so the "
                "prose can be checked against them, and publishes two things the prose left "
                "out: how many of the runs placed the criterion at all, and how many runs each "
                "share rests on. A share is the runs that grouped a pair over the runs that "
                "placed both, so a criterion most clusterings left unplaced has a distance "
                "computed from a handful of answers. Reading it beside a distance computed "
                "from nine is the error this project calls treating an absence as a "
                "measurement, and the record did it. The counts are split by run for the same "
                "reason: the record quoted them out of nine when they are counts out of the "
                "eight model runs, and the ninth answer -- the Claude agent's -- is sometimes "
                "a different kind of answer, two groups at once rather than one or none. A run "
                "that gave a criterion two groups is left out of that criterion's shares, "
                "because the method takes one group per criterion per run."
            ),
            "criteria": standalone,
            "nothing_placed_these": list(NOT_PLACED),
            "these_went_back_into_a_group_on_2026_11_16": went_back(
                table, shipped, found, record
            ),
            "the_pairs_the_audit_acted_on": pairs(found),
            "what_rehoming_the_unplaceable_four_would_cost": rehoming(table, shipped, found),
            "what_that_counterfactual_is_for": (
                "It is the evidence for leaving the four outside rather than forcing them in, "
                "and it is a counterfactual: nobody proposes moving them. Each joins the group "
                "it sits closest to and every group that gains one is measured again. Read it "
                "beside the runs behind each share: K08's closest group rests on one run, which "
                "is a bad reason to move a criterion in either direction."
            ),
        },
        "what_the_authors_have_to_decide": {
            "why_this_is_here": (
                "Three things the grouping cannot settle. They stood in a document written "
                "for the authors until 2026-11-15, when D41 took this project's judgements "
                "of individual criteria out of it before it went to the panel; the questions "
                "survived the removal and had nowhere left to be read. Which three are on "
                "the list is a judgement. Every figure beside them is derived here."
            ),
            "status": (
                "None of the three is decided, and on 2026-11-16 one half of two of them "
                "was: D46 left K08 and K23 outside the groups and the sheet says so, which "
                "is where they sit and not what they are. What stays open for all three is "
                "what this file cannot settle -- for K08 and K23 whether a criterion nothing "
                "places is an item or a layer, for K34 its block and its procedure. The "
                "meeting the first rater proposed in his notes of 2026-11-02 had not taken "
                "place as of 2026-11-16, which the investigator stated after a record in "
                "this repository had said the opposite for a day: the assistant took a "
                "remark of his for a fact and wrote it down."
            ),
            "criteria": agenda(standalone, czech, shipped),
        },
        "reading_order": {
            "what_this_is": (
                "The sequence the panel sheet prints, derived here so that the sheet's row "
                "order is a view of this measurement and not a second grouping beside it. "
                "The investigator asked for it on 2026-11-16: the groups together, the "
                "closest criteria side by side, the ungrouped ones last."
            ),
            "groups": [row["group"] for row in sorted(rows, key=lambda r: -r["cohesion"])],
            "groups_ordered_by": (
                "cohesion, highest first -- the mean pair share inside the group, which is "
                "the one figure here that says how much a group is one thing"
            ),
            "within_a_group_ordered_by": (
                "a greedy chain from the group's closest pair, on the same pair table; "
                "`reading_order` beside each group holds the result"
            ),
            "what_it_does_not_order": (
                f"The {len(standalone)} criteria in no group. Nothing measured "
                "places them -- that is why they stand outside -- so the sheet keeps them in "
                "the seed's shuffled order at the end of their block and this file claims "
                "no sequence for them."
            ),
            "what_printing_it_costs": (
                "The sheet's order is also the order of the tab that asks the panel which two "
                "criteria are the same thing, so from 2026-11-16 that tab stands a group's "
                "members side by side. The duplicate answers can still disagree with the "
                "grouping, but they are no longer blind to it. The sheet has named each "
                "criterion's group in a column since 2026-11-05, so what the sort adds is "
                "adjacency rather than the disclosure, and the protocol records the trade "
                "rather than this file alone."
            ),
        },
        "the_measurement_this_file_was_corrected_for": (
            "Until 2026-11-08 the shipped grouping was compared against a cut of all "
            f"{len(pool)} criteria, and came out at mean 0.60 with nothing above the threshold "
            "and three groups not to be trusted. Those figures were wrong, and a claim was "
            "built on them: that the repair which separated K37 and K38 from K01, K36 from K05 "
            "and K28, and K29 from K11 had cost stability, because the nesting was the "
            "strongest signal in the pool. The nesting is real and the catalog does record it "
            "-- both definitions open `Distinct from K01` -- and taking it out was right. What "
            "is withdrawn is the price. Measured where the two can be compared, the repair "
            "neither cost stability nor bought any. The weakest group -- K13, K41, K43 -- "
            "scored 0.35 against a ceiling of 0.30, which is how the mismatch was found."
        ),
        "what_follows_from_it": (
            f"{sum(1 for r in rows if r['verdict'] == 'stable')} of the {len(rows)} groups clear "
            "the threshold `fpc::clusterboot` calls stable when the question is changed from "
            "which criteria to which models were asked, and the rest do not. That is enough to "
            "report the grouping with its figures and not enough to call it a structure of the "
            "instrument: the column in the sheet is an ordering for reading, which is what the "
            "investigator decided a cluster means, and the panel's own duplicate answers -- "
            "which the protocol designates as the criterion and which do not exist yet -- "
            "remain the only evidence that could make it more than that."
        ),
    }
    OUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {OUT.relative_to(REPO).as_posix()}")
    ship = payload["shipped"]
    nine_row = payload["the_nine_group_cut_it_came_from"]
    print(
        f"  shipped:  {len(rows)} groups | cohesion {ship['mean_cohesion']} | "
        f"stability {ship['mean_stability']} | stable {ship['above_the_stable_threshold']}"
    )
    same = nine_row["restricted_to_the_criteria_the_shipped_grouping_covers"]
    print(
        f"  nine-cut: {len(before)} groups | cohesion {nine_row['mean_cohesion']} | "
        f"stability {nine_row['mean_stability']} over all {len(pool)} | stable "
        f"{nine_row['above_the_stable_threshold']}"
    )
    print(
        f"    the same cut over the shipped {len(covered)}: stability "
        f"{same['mean_stability']} | stable {same['above_the_stable_threshold']}"
    )
    for row in sorted(rows, key=lambda r: -r["stability_over_runs"]):
        print(
            f"    {row['stability_over_runs']:.2f}  ceiling {row['ceiling']:.2f}  "
            f"{row['verdict']:28} ({row['size']:2}) {row['group']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
