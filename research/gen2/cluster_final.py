# -*- coding: utf-8 -*-
"""The numbers behind the grouping that is in the sheet, recomputed rather than typed.

`czech.groupings.pragmatic_clusters` holds the eight groups and
`czech.groupings_pragmatic` says why eight criteria stand outside them. Neither
carries a figure, on purpose: this recomputes them from the runs, so a figure
quoted anywhere can be checked and none of them is somebody's memory.

**And it reports the thing that is awkward about the grouping in the sheet.**
Two versions were considered. The nine-group one that came straight out of the
consensus is more stable under resampling and asserts three things the catalog's
own definitions deny: K37 and K38 read `Distinct from K01` and were grouped with
it in all nine runs, K36 reads `Distinct from K05` and `Distinct from K28` and
was grouped with both, and K29 was grouped with K11 in 88% of runs while
`tensions` records the two as competing for one resource. The eight-group one,
which is what shipped, takes those out and is **less** stable.

That is not a defect in the repair. It is what the repair revealed: the
strongest co-clustering signal in the pool was the nesting. A wrong number is
also an unsupported claim, so K01, K37 and K38 travel together in every run --
and once they are separated, because the catalog says they are one observation
in three units, the structure that is left is weaker than it looked. Both sets
of figures are published side by side here for that reason.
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


def stability(cc, rs: list[dict], pool: list[str], groups: list[set[str]], k: int) -> list[float]:
    """Hennig (2007): resample the runs, match each group to its nearest, average."""
    rng = random.Random(SEED)
    scores: list[list[float]] = [[] for _ in groups]
    for _ in range(BOOTSTRAP):
        sample = [rs[rng.randrange(len(rs))] for _ in rs]
        drawn = cut(shares(cc, sample, pool), pool, k)
        for index, group in enumerate(groups):
            scores[index].append(max(jaccard(group, other) for other in drawn))
    return [round(sum(s) / len(s), 4) for s in scores]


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
    shipped_stability = stability(cc, rs, pool, groups, len(groups))
    rows = [
        {
            "group": name,
            "criteria": sorted(members),
            "size": len(members),
            "cohesion": cohesion(table, members),
            "stability_over_runs": score,
            "verdict": verdict(score),
        }
        for (name, members), score in zip(shipped.items(), shipped_stability, strict=True)
    ]

    # The nine-group cut this one was derived from, for the comparison the
    # module docstring explains. Same runs, same distances, one fewer repair.
    nine = cut(table, pool, 9)
    nine_stability = stability(cc, rs, pool, nine, 9)
    before = [
        {
            "criteria": sorted(group),
            "size": len(group),
            "cohesion": cohesion(table, sorted(group)),
            "stability_over_runs": score,
            "verdict": verdict(score),
        }
        for group, score in zip(nine, nine_stability, strict=True)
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
        "bootstrap": {"resamples": BOOTSTRAP, "seed": SEED, "unit": "the runs"},
        "thresholds": {
            **THRESHOLDS,
            "source": "fpc::clusterboot, after Hennig (2007)",
            "caveat": "Stability is not validity: an inflexible method can be stable and wrong.",
        },
        "shipped": {
            "groups": rows,
            "mean_cohesion": mean([r["cohesion"] for r in rows]),
            "mean_stability": mean([r["stability_over_runs"] for r in rows]),
            "above_the_stable_threshold": sum(1 for r in rows if r["verdict"] == "stable"),
            "outside_any_group": sorted(record["outside"]),
        },
        "the_nine_group_cut_it_came_from": {
            "groups": before,
            "mean_cohesion": mean([r["cohesion"] for r in before]),
            "mean_stability": mean([r["stability_over_runs"] for r in before]),
            "above_the_stable_threshold": sum(1 for r in before if r["verdict"] == "stable"),
        },
        "why_the_shipped_one_is_less_stable": (
            "Because the repair took the nesting out, and the nesting was the strongest signal "
            "in the pool. K01, K37 and K38 were grouped together in every one of the runs -- a "
            "wrong number is also an unsupported claim -- and both their definitions open the "
            "same way, `Distinct from K01`, with the reason: K01 records that a claim is "
            "distorted and not that what moved was a quantity. Separating them, and K36 from "
            "K05 and K28, and K29 from K11, removes the pairs that agreed most and leaves a "
            "weaker structure. That is what the repair revealed rather than what it broke: the "
            "apparent stability was partly built out of criteria the catalog had already said "
            "were one observation counted more than once."
        ),
        "what_follows_from_it": (
            "The column in the sheet is an ordering for reading and nothing else, which is what "
            "the investigator decided a cluster means. No group here clears the threshold "
            "`fpc::clusterboot` calls stable, so no paper sentence may call these groups a "
            "structure of the instrument, and the panel's own duplicate answers -- which the "
            "protocol designates as the criterion and which do not exist yet -- remain the only "
            "evidence that could."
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
    print(
        f"  nine-cut: {len(before)} groups | cohesion {nine_row['mean_cohesion']} | "
        f"stability {nine_row['mean_stability']} | stable "
        f"{nine_row['above_the_stable_threshold']}"
    )
    for row in sorted(rows, key=lambda r: -r["stability_over_runs"]):
        print(
            f"    {row['stability_over_runs']:.2f}  {row['verdict']:28} "
            f"({row['size']:2}) {row['group']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
