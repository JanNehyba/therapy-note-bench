"""The one Czech table of the candidate catalog, generated.

Five hand-run scripts in a temp directory had produced five Czech views of the
same criteria, and on 2026-10-13 they claimed 36, 34, 33, 17 and 16 of them. The
counts had been written into the pages by hand, so each was correct on the day
it ran and wrong the day after; one was six days old and sixteen criteria short.
A panel shown the wrong one would rate a different instrument.

So this is the only Czech view, it is generated from `catalog.json` and
`czech.json`, and it counts rather than states: no number on the page is typed
anywhere. The header carries the catalog digest, so a stale copy says so instead
of having to be recounted.

Two tiers, in that order. First what each criterion is, in one sentence with one
example of it failing, two columns and nothing else; then the detailed table with
the state, the unit, the rule and the sources. The detailed table came first and
was the whole page, which was the mistake: every column it gained was another
thing to decipher for a reader who did not yet know what any of the criteria
were. The plain tier also carries the seven questions of the first-generation
Czech sheet, under their own heading, because they are not candidates and a
reader meeting them in one list would have no way to tell.

Writes into a gitignored directory, because the published pages are English.
Carries no Czech of its own: the wording is in `czech.json`, which keeps this
file public-safe like the rest of the catalog scripts.
"""

from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OPERATIONAL_PATH = HERE / "operational.json"
CATALOG_PATH = HERE / "catalog.json"
OUT = REPO / "local" / "kriteria-cesky.html"


def _catalog_module():
    spec = importlib.util.spec_from_file_location("gen2_catalog", HERE / "catalog.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_catalog", module)
    spec.loader.exec_module(module)
    return module


esc = html.escape

#: Shared with the English renderer, so one table decides which ids can be linked.
ledger_url = _catalog_module().ledger_url

STYLE = """
:root{color-scheme:light dark;--bg:#fcfcfb;--panel:#f3f2ed;--ink:#0b0b0b;--ink2:#52514e;
--mut:#79776f;--line:#e2e0d8;--src:#2a78d6;--norm:#1baf7a;--note:#4a3aa7;--rater:#eb6834;
--ind:#79776f}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#1a1a19;--panel:#232321;
--ink:#fff;--ink2:#c3c2b7;--mut:#9b998f;--line:#35352f;--src:#3987e5;--norm:#199e70;
--note:#9085e9;--rater:#d95926;--ind:#9b998f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);padding:1.5rem 1rem 4rem;
font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:94rem;margin:0 auto}
h1{font-size:1.5rem;margin:0 0 .3rem}
h2{font-size:1.2rem;margin:2.4rem 0 .3rem}
h3{font-size:1rem;margin:1.8rem 0 .3rem;color:var(--ink2)}
p{margin:.4rem 0;max-width:68rem;color:var(--ink2)}
.bar{display:flex;gap:.5rem;margin:1rem 0 .4rem;flex-wrap:wrap}
button{font:inherit;padding:.35rem .9rem;border-radius:.3rem;border:1px solid var(--line);
background:var(--panel);color:var(--ink);cursor:pointer}
button[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;min-width:60rem}
th,td{border-top:1px solid var(--line);padding:.42rem .5rem;text-align:left;vertical-align:top}
th{position:sticky;top:0;background:var(--panel);font-size:.75rem;letter-spacing:.04em;
text-transform:uppercase;color:var(--mut);z-index:1}
tr.off{color:var(--mut)} tr.off b{font-weight:600}
td.id{font-family:ui-monospace,monospace;color:var(--mut);white-space:nowrap}
.ask{color:var(--ink2);font-size:.92rem} .small{font-size:.88rem}
.gap{color:var(--mut);font-style:italic}
.chip{display:inline-block;padding:.02rem .42rem;border-radius:1rem;font-size:.8rem;
border:1px solid;white-space:nowrap}
.chip.src{color:var(--src);border-color:var(--src)}
.chip.norm{color:var(--norm);border-color:var(--norm)}
.chip.note{color:var(--note);border-color:var(--note)}
.chip.rater{color:var(--rater);border-color:var(--rater)}
.chip.ind{color:var(--ind);border-color:var(--ind)}
/* The plain-language tier: two columns and nothing else, so it stays readable
   at a width where the nine-column table below it has to scroll. */
table.plain{min-width:0}
table.plain td:first-child{width:22rem}
table.plain td.what{max-width:56rem;color:var(--ink)}
.code{display:block;font-family:ui-monospace,monospace;font-size:.78rem;color:var(--mut)}
.code a{color:inherit;text-decoration:none;border-bottom:1px dotted currentColor}
.ex{display:block;margin-top:.3rem;color:var(--ink2);font-size:.93rem}
.ex b{color:var(--mut);font-weight:600}
footer{margin-top:2rem;border-top:1px solid var(--line);padding-top:.7rem;color:var(--mut);
font-size:.85rem}
"""

SCRIPT = """
const rows = [...document.querySelectorAll('tbody tr')];
const btns = [...document.querySelectorAll('button[data-f]')];
function show(f) {
  btns.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.f === f)));
  rows.forEach(r => {
    const on = r.dataset.on === 'true';
    r.hidden = (f === 'on' && !on) || (f === 'off' && on);
  });
}
btns.forEach(b => b.onclick = () => show(b.dataset.f));
show('all');
"""

#: Which css class paints the basis chip. The vocabulary itself is Czech and
#: lives in czech.json; only the colour is decided here.
CHIP = {
    "source": "src",
    "norm": "norm",
    "note": "note",
    "rater": "rater",
    "derived": "ind",
    "indicator": "ind",
}


def short_cite(citation: str) -> str:
    """Author and year, or the title's opening where the first word is not a surname."""
    year = re.search(r"(19|20)\d{2}", citation)
    head = re.split(r"\s+et al\.|,|\.\s", citation.strip())[0].split()
    name = head[0] if head else "?"
    if name.lower().strip(",.:") in {
        "the",
        "clinical",
        "development",
        "race",
        "errors",
        "quality",
        "what",
        "objective",
        "american",
        "decree",
        "benefits",
        "assessing",
        "preliminary",
        "updated",
        "prisma",
    }:
        name = " ".join(citation.split()[:4]).rstrip(",.:")
    return f"{name} {year.group(0) if year else ''}".strip()


def sources_for(catalog: dict, abstract_only_suffix: str) -> dict[str, str]:
    """One citation list per candidate, linked to the study, abstract-only marked.

    A source read only in abstract supports a candidate more weakly than one
    read in full, and the page has to show which is which or it overstates its
    own evidence.

    The citation is the link. This column used to be plain text, so a reader who
    wanted the study had to search for it by author and year; two of the sources
    resolve nowhere, a Czech decree and a supplied file, and those stay text
    rather than becoming a link that goes nowhere.
    """
    records = {s["id"]: s for s in catalog["sources"] + catalog["abstract_sources"]}
    full = {s["id"] for s in catalog["sources"]}
    out = {}
    for candidate in catalog["candidates"]:
        seen: dict[str, str] = {}
        for evidence in candidate["evidence"]:
            source = records[evidence["source"]]
            label = short_cite(source["citation"])
            if evidence["source"] not in full:
                label += abstract_only_suffix
            url = ledger_url(source["ledger_report_id"])
            seen.setdefault(label, f'<a href="{esc(url)}">{esc(label)}</a>' if url else esc(label))
        out[candidate["id"]] = "; ".join(seen.values())
    return out


def plain_table(entries: list[tuple[str, dict]], labels: dict, *, linked: bool) -> str:
    """One row per criterion: what it is called, and what it is.

    Two columns and no third. The nine-column table below this one was built
    first, and every column added to it was another thing to decipher for a
    reader who did not yet know what any of the criteria were. This answers that
    one question and leaves the rest where it was.

    `linked` makes the code jump to the criterion's row in the detailed table.
    The first-generation questions are not in that table, so theirs do not link
    to a row that is not there.
    """
    rows = []
    for code, entry in entries:
        shown = f"<a href='#{esc(code)}'>{esc(code)}</a>" if linked else esc(code)
        example = (
            f"<span class=ex><b>{esc(labels['example_label'])}</b> {esc(entry['example'])}</span>"
        )
        rows.append(
            f"<tr data-code='{esc(code)}'>"
            f"<td><span class=code>{shown}</span><b>{esc(entry['name'])}</b></td>"
            f"<td class=what>{esc(entry['plain'])}{example}</td></tr>"
        )
    headers = "".join(f"<th>{esc(column)}</th>" for column in labels["columns"])
    return (
        f"<div class=wrap><table class=plain><thead><tr>{headers}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def plain_section(catalog: dict, czech: dict) -> str:
    """The plain tier: the catalog's candidates, then the first-generation sheet.

    Both under their own heading rather than mixed, because the seven questions
    of the Czech sheet are not candidates and never were, and a reader who meets
    them in one list has no way to tell. Both are counted from the data, so
    neither heading states a total.
    """
    labels = czech["page"]["plain"]
    candidates = [(c["id"], czech["candidates"][c["id"]]) for c in catalog["candidates"]]
    questions = [(q["id"], q) for q in czech["first_generation_questions"]]
    intro = "".join(f"<p>{esc(paragraph)}</p>" for paragraph in labels["intro"])
    return (
        f"<h2>{esc(labels['heading'])}</h2>\n{intro}\n"
        f"{plain_table(candidates, labels, linked=True)}\n"
        f"<h3>{esc(labels['first_generation_heading'])}</h3>\n"
        f"<p>{esc(labels['first_generation_intro'])}</p>\n"
        f"{plain_table(questions, labels, linked=False)}\n"
    )


def render(catalog: dict, czech: dict, operational: dict, stamp: str, digest: str) -> str:
    page = czech["page"]
    labels = page["states"]
    with_rule = {k for m in operational["methods"] for k in m["construct_ids"]} | {
        x["construct_id"] for x in operational["measurements"]
    }
    written = {r["construct_id"] for r in operational["rules_written_not_in_this_round"]["items"]}
    basis_cz = czech["vocabulary"]["basis"]
    why_cz = czech["vocabulary"]["why_state"]
    # The grouping the record names as the one that ships, not a grouping named
    # here. Until 2026-11-08 this page printed `our_groups`, five groups over 16
    # of the 48 criteria, asserted rather than measured and predating most of
    # the pool -- while the sheet in front of the panel printed the eight
    # measured ones. The same criterion was in a different group depending on
    # which of the two you were reading. `our_groups` stays in the record with
    # its date, because it is what was thought before.
    shipped = czech["groupings"][czech["groupings_pragmatic"]["grouping"]]
    groups = {code: name for name, members in shipped.items() for code in members}
    cites = sources_for(catalog, page["abstract_only"])

    body = []
    measured = 0
    for candidate in catalog["candidates"]:
        code = candidate["id"]
        entry = czech["candidates"][code]
        on = candidate["state"] == "proposed"
        measured += on
        if on:
            state = f"<b>{esc(labels['measured'])}</b>"
            rule = labels["rule_yes"] if code in with_rule else labels["rule_other"]
        else:
            # "the rule is missing" was the label for every unmeasured candidate
            # and stopped being true once the rules were written: what is missing
            # then is not the rule but a place in the round.
            if candidate["state"] == "not_yet_operationalized" and code in written:
                state = esc(labels["rule_but_no_round"])
            else:
                state = esc(why_cz[candidate["state"]])
            rule = labels["rule_written_not_used"] if code in written else labels["none"]
        chip = CHIP[candidate["decided_by"]]
        question = entry.get("question")
        asked = esc(question) if question else f"<span class=gap>{esc(page['no_question'])}</span>"
        unit = entry.get("unit")
        counted = f"<b>{esc(unit)}</b>" if unit else f"<span class=gap>{esc(labels['none'])}</span>"
        body.append(
            f"<tr class='{'on' if on else 'off'}' id='{esc(code)}' "
            f"data-on='{str(on).lower()}'>"
            f"<td class=id>{esc(code)}</td>"
            f"<td><b>{esc(entry['name'])}</b></td>"
            f"<td class=ask>{asked}</td>"
            f"<td class=small>{esc(groups.get(code, labels['none']))}</td>"
            f"<td class=small>{cites[code] or esc(labels['none'])}</td>"
            f"<td class=small>{counted}</td>"
            f"<td class=small><span class='chip {chip}'>{esc(basis_cz[candidate['decided_by']])}"
            f"</span></td>"
            f"<td class=small>{esc(rule)}</td>"
            f"<td class=small>{state}</td></tr>"
        )

    total = len(catalog["candidates"])
    counts = {"all": total, "on": measured, "off": total - measured}
    buttons = "".join(
        f"<button data-f={key}>{esc(label)} ({counts[key]})</button>"
        for key, label in page["filters"].items()
    )
    headers = "".join(f"<th>{esc(column)}</th>" for column in page["columns"])
    intro = "".join(f"<p>{paragraph}</p>" for paragraph in page["intro"])
    generated = page["generated"].format(stamp=esc(stamp), digest=esc(digest[:12]))
    return (
        "<!doctype html><html lang=cs><head><meta charset=utf-8>\n"
        '<meta name=viewport content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(page['title'])}</title><style>{STYLE}</style></head><body><main>\n"
        f"<h1>{esc(page['title'])}</h1>\n{intro}\n"
        f"<p class=small>{generated} {esc(page['stale'])}</p>\n"
        f"{plain_section(catalog, czech)}\n"
        f"<h2>{esc(page['plain']['detail_heading'])}</h2>\n"
        f"<div class=bar>{buttons}</div>\n"
        f"<div class=wrap><table><thead><tr>{headers}</tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table></div>\n"
        f"<footer>{page['footer']}</footer>\n"
        f"<script>{SCRIPT}</script></main></body></html>\n"
    )


def main() -> int:
    catalog = _catalog_module()
    cat = catalog.load()
    czech = catalog.load_czech()
    problems = catalog.czech_problems(cat, czech)
    if problems:
        for line in problems:
            print(line)
        return 2
    operational = json.loads(OPERATIONAL_PATH.read_text(encoding="utf-8"))
    # The digest is of the bytes on disk, not of the parsed object: what a
    # reader needs to know is whether this page was made from the file they are
    # looking at.
    digest = hashlib.sha256(CATALOG_PATH.read_bytes()).hexdigest()
    stamp = datetime.now().strftime("%d. %m. %Y %H:%M")
    page = render(cat, czech, operational, stamp, digest)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(page.encode("utf-8"))
    print(f"wrote {OUT} | candidates: {len(cat['candidates'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
