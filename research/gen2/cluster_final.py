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


def cut(table: dict, pool: list[str], k: int) -> list[set[str]]:
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

    size = len(pool)
    matrix = [
        [0.0 if i == j else 1 - table[(pool[i], pool[j])] for j in range(size)]
        for i in range(size)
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


def verdict(mean: float) -> str:
    if mean >= THRESHOLDS["stable"]:
        return "stable"
    if mean >= THRESHOLDS["pattern_but_membership_doubtful"]:
        return "pattern, membership doubtful"
    return "not to be trusted"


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
