# -*- coding: utf-8 -*-
"""What the eight pragmatic runs agree on, and what they say cannot be placed.

The runs are in `clustering/pragmatic-runs.json`, one per family per input order.
This reads them and answers four questions, each with the number behind it.

**Which pairs survive every run.** A pair is comparable in a run when that run
placed both criteria under exactly one property; it agrees when both landed
under the same one. Pairs are reported by their share, and the share carries its
denominator, because a pair comparable in two runs and a pair comparable in
eight are not the same evidence.

**Which criteria resist placement.** A model may answer that no listed property's
procedure settles a criterion, or that it runs across several. That is an answer
and not a gap -- the prompt says so in those words -- and a criterion that
answers that way in run after run is telling us something about the criterion.

**Whether agreement is a property of the criteria or of the model.** Two runs of
one model at different input orders, against two runs of different families.
If within-model agreement is high and cross-family agreement is low, the groups
are the model's.

**Whether it departs from the semantic side, and from what the catalog already
claimed.** The departure is the result: the semantic clustering of the same
criteria cannot tell an overlap from a tension, so a pragmatic grouping that
merely reproduced it would have bought nothing.

Nothing here decides the sheet column. The Czech names are a model's drafts, the
opponent step has not run, and the panel's own duplicate answers -- which the
protocol designates as the criterion -- do not exist yet.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUNS = HERE / "clustering" / "pragmatic-runs.json"
SEMANTIC = HERE / "clustering" / "semantic.json"
PAIRS = HERE / "criterion-pairs.json"
CATALOG = HERE / "catalog" / "catalog.json"
OUT = HERE / "clustering" / "consensus.json"


def _semantic_module():
    spec = importlib.util.spec_from_file_location("gen2_cluster_semantic", HERE / "cluster_semantic.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_cluster_semantic", module)
    spec.loader.exec_module(module)
    return module


def co_clustering(runs: list[dict]) -> dict[tuple[str, str], tuple[int, int]]:
    """{pair: (times together, times both placed under exactly one property)}."""
    together: Counter = Counter()
    comparable: Counter = Counter()
    for run in runs:
        of = run["of"]
        for one, other in combinations(sorted(of), 2):
            comparable[(one, other)] += 1
            if of[one] == of[other]:
                together[(one, other)] += 1
    return {pair: (together[pair], count) for pair, count in comparable.items()}


def resists(runs: list[dict]) -> list[dict]:
    """Criteria the models answered about by refusing to place them."""
    none_of_them: Counter = Counter()
    across: Counter = Counter()
    for run in runs:
        none_of_them.update(run["no_property_settles_it"])
        across.update(run["runs_across_properties"].keys())
    codes = sorted(set(none_of_them) | set(across), key=lambda c: (-none_of_them[c] - across[c], c))
    return [
        {
            "criterion": code,
            "no_property_settles_it": none_of_them[code],
            "runs_across_properties": across[code],
            "of_runs": len(runs),
        }
        for code in codes
    ]


def agreement(runs: list[dict], ari) -> dict:
    """Chance-corrected agreement between every pair of runs, and the two means.

    Computed over the criteria both runs placed under exactly one property, so
    the denominator moves between pairs of runs and is reported with each.
    """
    rows = []
    for left, right in combinations(range(len(runs)), 2):
        a, b = runs[left], runs[right]
        shared = sorted(set(a["of"]) & set(b["of"]))
        if len(shared) < 3:
            continue
        rows.append(
            {
                "left": f"{a['model']}:{a['order_seed']}",
                "right": f"{b['model']}:{b['order_seed']}",
                "same_model": a["model"] == b["model"],
                "criteria_compared": len(shared),
                "ari": round(ari([a["of"][c] for c in shared], [b["of"][c] for c in shared]), 4),
            }
        )
    within = [r["ari"] for r in rows if r["same_model"]]
    across = [r["ari"] for r in rows if not r["same_model"]]
    return {
        "pairs_of_runs": rows,
        "within_one_model_mean": round(sum(within) / len(within), 4) if within else None,
        "within_one_model_n": len(within),
        "across_families_mean": round(sum(across) / len(across), 4) if across else None,
        "across_families_n": len(across),
        "how_to_read_it": (
            "Within one model, two runs differ only in the order the criteria were listed. "
            "Across families they differ in the model as well. If the first is high and the "
            "second is low, the grouping is the model's rather than the criteria's."
        ),
    }


def against_recorded_claims(shares: dict, semantic_mod) -> dict:
    """The consensus against what was written down before any of this ran."""
    groups = semantic_mod.development_set()
    out = {}
    for name, chosen in groups.items():
        rows = [shares[pair] for pair in sorted(chosen) if pair in shares]
        agreed = [n for n, total in rows if total]
        if not rows:
            out[name] = None
            continue
        out[name] = {
            "pairs_in_the_pool": len(rows),
            "mean_share_together": round(
                sum(n / total for n, total in rows if total) / len(rows), 4
            ),
            "together_in_every_comparable_run": sum(
                1 for n, total in rows if total and n == total
            ),
            "together_in_none": sum(1 for n, total in rows if total and n == 0),
        }
        del agreed
    everything = [n / total for n, total in shares.values() if total]
    out["all_pairs"] = {
        "pairs_in_the_pool": len(everything),
        "mean_share_together": round(sum(everything) / len(everything), 4),
        "together_in_every_comparable_run": sum(
            1 for n, total in shares.values() if total and n == total
        ),
        "together_in_none": sum(1 for n, total in shares.values() if total and n == 0),
    }
    return out


def against_the_semantic_side(shares: dict) -> dict:
    """Where the two branches part company, which is what this exercise is for."""
    if not SEMANTIC.is_file():
        return {"status": "the semantic artefact is not built"}
    stored = json.loads(SEMANTIC.read_text(encoding="utf-8"))
    primary = next(r for r in stored["runs"] if r["role"] == "primary")
    # Ten clusters, the depth the pragmatic runs chose for themselves, so the two
    # sides are compared at a granularity neither was given by the other.
    cut = primary["cuts"]["10"]["of"]
    rows = []
    for (one, other), (n, total) in shares.items():
        if not total or one not in cut or other not in cut:
            continue
        rows.append(
            {
                "pair": [one, other],
                "pragmatic_share": round(n / total, 3),
                "semantic_together": cut[one] == cut[other],
            }
        )
    agreed = [r for r in rows if r["semantic_together"] == (r["pragmatic_share"] >= 0.5)]
    only_pragmatic = [r for r in rows if r["pragmatic_share"] >= 0.5 and not r["semantic_together"]]
    only_semantic = [r for r in rows if r["pragmatic_share"] < 0.5 and r["semantic_together"]]
    return {
        "compared_at": "ten clusters, the depth the pragmatic runs chose for themselves",
        "pairs_compared": len(rows),
        "agree": len(agreed),
        "together_only_pragmatically": len(only_pragmatic),
        "together_only_semantically": len(only_semantic),
        "examples_together_only_pragmatically": sorted(
            (r["pair"] for r in only_pragmatic if r["pragmatic_share"] == 1.0)
        )[:12],
        "examples_together_only_semantically": sorted(r["pair"] for r in only_semantic)[:12],
    }


def main() -> int:
    stored = json.loads(RUNS.read_text(encoding="utf-8"))
    runs = [r for r in stored["runs"] if not r.get("failed") and r.get("of")]
    if not runs:
        raise SystemExit("no usable run in pragmatic-runs.json")
    semantic_mod = _semantic_module()
    label = {
        c["id"]: c["label"] for c in json.loads(CATALOG.read_text(encoding="utf-8"))["candidates"]
    }

    shares = co_clustering(runs)
    unanimous = sorted(
        pair for pair, (n, total) in shares.items() if total >= len(runs) - 2 and n == total
    )
    payload = {
        "what_this_is": (
            "What the pragmatic runs agree on, what they refuse to place, and where that "
            "departs from the semantic clustering and from the claims the catalog recorded "
            "before any of this existed."
        ),
        "what_it_is_not": (
            "Not the cluster column for a rater's sheet. The Czech names in the runs are a "
            "model's drafts, no opponent has tried to break these groups yet, and the "
            "criterion the protocol designates -- the raters' own answers on the Podobnost "
            "tab -- does not exist."
        ),
        "built_on": "2026-11-05",
        "runs_used": [f"{r['model']}:{r['order_seed']}" for r in runs],
        "families": sorted({r["model"] for r in runs}),
        "criteria": len(stored["criteria"]),
        "agreement": agreement(runs, semantic_mod.adjusted_rand),
        "pairs_together_in_every_comparable_run": [
            {
                "pair": list(pair),
                "labels": [label[pair[0]], label[pair[1]]],
                "runs": shares[pair][1],
            }
            for pair in unanimous
        ],
        "criteria_that_resist_placement": [
            {**row, "label": label[row["criterion"]]} for row in resists(runs)
        ],
        "against_recorded_claims": against_recorded_claims(shares, semantic_mod),
        "against_the_semantic_side": against_the_semantic_side(shares),
    }
    OUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {OUT.relative_to(REPO).as_posix()}")
    agree = payload["agreement"]
    print(
        f"  runs {len(runs)} | within one model {agree['within_one_model_mean']} "
        f"(n={agree['within_one_model_n']}) | across families "
        f"{agree['across_families_mean']} (n={agree['across_families_n']})"
    )
    print(f"  unanimous pairs: {len(unanimous)}")
    claims = payload["against_recorded_claims"]
    for name in ("overlaps_claimed", "tensions", "merge_proposals", "all_pairs"):
        row = claims.get(name)
        if row:
            print(
                f"  {name:20} n={row['pairs_in_the_pool']:4} mean share "
                f"{row['mean_share_together']:.4f} | always {row['together_in_every_comparable_run']}"
            )
    side = payload["against_the_semantic_side"]
    if "pairs_compared" in side:
        print(
            f"  vs semantic: {side['agree']}/{side['pairs_compared']} agree | "
            f"only pragmatic {side['together_only_pragmatically']} | "
            f"only semantic {side['together_only_semantically']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
