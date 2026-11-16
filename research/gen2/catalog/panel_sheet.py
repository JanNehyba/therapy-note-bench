"""Build the rating sheet for the content-validity panel, one file per rater.

Each rater answers on their own copy, because a shared sheet makes the second
answer a reaction to the first. Items are shown blind: the Czech name and one
statement, in a fixed random order drawn from a recorded seed, with no state, no
origin and no citation, so a rater judges rather than ratifies. The catalog's
code is not among them since 2026-11-05 -- it is our filing system, and a rater
reading a column of it is reading us rather than the criterion -- so everything
a rater sees is identified by name, and `removed_columns` in czech.json records
what that cost.

The sheet was first built on 2026-10-07 by a script in a temp directory, which
left three CSV files nobody could regenerate. The order depends on a seed and
the panel's answers depend on the order, so a sheet that cannot be rebuilt is a
sheet whose results cannot be checked. It is generated from `catalog.json`,
`czech.json` and -- for the order the rows print in, since 2026-11-16 --
`clustering/final.json`, and carries no wording of its own; the Czech lives in
the data, as it does for every other script here, so this file stays
public-safe. It is also why the fills are a list keyed by position and not by
group name.

Writes into a gitignored directory: the sheets go to people, and what comes back
is answers about an instrument, which belong in the record and not in a view.

**Seven things are not in this table and a rebuild has to carry them by hand.**
Four of them were wrong in a live workbook on 2026-10-23 and two more on
2026-10-26, and none was a value, so comparing the sheet with this file would
not have found any of them. The seventh arrived with the sort on 2026-11-16.

* **The group fills.** A CSV carries no colour, and the sort is only half of
  what the investigator asked for: the rows of one group adjacent *and* in one
  light colour. `shading` gives the fill per code from the same
  `reading_order`, so a workbook written with one and not the other would show
  stripes that cut across the groups. Write them over columns A to D and leave
  the answer and note columns as they are, because those two are where a rater
  types and a fill there reads as a cell that is already filled in.

* **Merges.** The old layout merged each question under the table across the
  row. When the list grew from thirty-nine criteria to forty-eight those merges
  landed inside it and swallowed columns B to E, because a merged range shows
  its top-left cell and nothing else. Two writes into them returned success and
  changed nothing. Unmerge the whole rating range before writing it.
* **Formatting.** Those question rows were bold, and unmerging leaves the bold.
  Normalise the body after a rebuild; the header row is the only bold one.
* **Data validation.** The answer column's dropdown does not travel with a
  value write and had gone from three rows of one tab, where a rater would have
  typed free text into the column the retention rule reads. Set it over the
  whole rating range, and read one cell back.
* **The legend's column.** The rating tabs wrap and the legend did not, so its
  cells kept Google's default and spilled sideways: the longest line is 439
  characters and about 200 of them were on the screen. A rater would have read
  half of the question about gaming a criterion and nothing would have looked
  broken. Set the legend column to wrap, give it a width that fits a laptop,
  make the section headings the only bold cells, and mark the rows under the
  last question in the answer column's colour, because that question says to
  write here and nothing else says where here is.

* **The overview tab's first row.** It holds a paragraph, and until 2026-11-05
  the tab's first column was sixty pixels wide because it held a code. Wrapped
  into sixty pixels a paragraph is a column of single letters, so the row has to
  be merged across all four columns before it reads as a sentence; that is still
  true, and the first column now holds a name and needs a name's width. The tab
  also needs its three heading rows frozen, its own column widths, and the answer
  column filled in the colour the rating tab uses for an answer.

* **Podobnost's answer column is a dropdown now, and a CSV carries no dropdown.**
  It asked the rater to type a code until 2026-11-05 and offers the criteria's
  names instead, set as data validation over the column, with this tab's own name
  column as the source. Without that step the column is free text again and the
  duplicate answer stops being machine-readable -- which is the fault 2026-10-22
  introduced and 2026-10-26 repaired, so it is not a hypothetical. Set it, then
  read one cell back.

* **The order of the tabs, and what moving one costs.** The legend is first,
  the two rating tabs alternate between raters by design, and Podobnost is
  last. None of that is in the files this builder writes, because a CSV has no
  position. Worse, the move itself is a trap: `updateSheetProperties` with an
  `index` counts the position *after* the sheet is lifted out, so asking for
  index 3 from index 2 returns success and moves nothing. Three workbooks sat
  with Podobnost wedged between the two rating tabs until the investigator
  noticed. Ask for one past where you want it, then read the order back.

Each was found a different way, and the last two only by looking at the sheet
as a reader sees it: export it to PDF and read the text back out. The API
reports a wrapped row's height as 21 pixels whether it holds one line or four,
so the question these answer cannot be asked of it.

**What the PDF cannot answer.** The rating tab prints its forty-eight rows onto
one page and the export truncates the long cells to make them fit. That is the
printer and not the sheet: on screen, where a rater works, the rows expand. So
a PDF is the way to see a layout fault and the wrong way to check that a cell
holds what it should. Read the values back through the API for that.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT_DIR = REPO / "local" / "panel"

#: The measured grouping's figures, which since 2026-11-16 also hold the order
#: the rows print in. Read, never recomputed here: see `reading_order`.
FINAL = HERE.parent / "clustering" / "final.json"


def _catalog_module():
    spec = importlib.util.spec_from_file_location("gen2_catalog", HERE / "catalog.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("gen2_catalog", module)
    spec.loader.exec_module(module)
    return module


#: Blank rows under the tail, so a rater has somewhere to write and the answer
#: column's dropdown reaches them. Four raters naming one property each is the
#: case this round expects; the fifth is slack.
TAIL_BLANKS = 5

#: Recorded before the first answer existed. The order is part of the method:
#: re-drawing it would make two panels incomparable, so it never changes.
SEED = 20261007

#: The day the names on the sheet were the names in `poradi.json`. Not the day a
#: file was written: a criterion renamed after this date and before the answers
#: come back makes the answers unjoinable, and the date is how anybody notices.
BUILT_ON = "2026-11-05"

#: The raters, read from a gitignored file so that no name enters this
#: repository, which is public. Each entry gives a surname and which purpose
#: that rater sees first; the order alternates so that four people tired on the
#: same tab do not make fatigue look like a difference between purposes. Without
#: the file the sheets are numbered, which is what the tests build.
RATERS_FILE = "raters.json"
NUMBERED = ({"surname": "1", "first": None}, {"surname": "2", "first": None})


def raters() -> list[dict]:
    # The directory is read at call time, not at import: a test that redirects
    # OUT_DIR must not reach the real file, or the suite depends on one machine
    # and prints four people's names while it runs.
    path = OUT_DIR / RATERS_FILE
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["raters"]
    return [dict(r) for r in NUMBERED]


#: The instruction line the four scale steps replace. The steps live in
#: czech.json with the rest of the Czech; a sheet that spelled them out here
#: could drift from the rule that counts them.
ANCHORS = "{anchors}"

#: The legend line the two note types replace. Each sentence sits under the
#: purpose it describes, so the data says which note it is about.
PURPOSES = "{purposes}"

#: No text on the sheet states how many criteria it holds. One did, it read 36
#: while the sheet listed 39, and the investigator cut the sentence that
#: replaced it along with the rest of the preamble. The rows are the count.


def order(codes: list[str], seed: int = SEED) -> list[str]:
    shuffled = sorted(codes)
    random.Random(seed).shuffle(shuffled)
    return shuffled


def reading_order() -> dict:
    """The measured sequence: groups by cohesion, each group's members chained.

    `cluster_final.py` derives both from the pair table it computes cohesion
    from, so the sheet's row order is a view of that measurement rather than a
    second grouping standing beside it. Read here and not recomputed: a sheet
    that worked out its own order would be the place the two could drift.
    """
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    return {
        "groups": final["reading_order"]["groups"],
        "within": {row["group"]: row["reading_order"] for row in final["shipped"]["groups"]},
    }


def asked(czech: dict, codes: list[str]) -> list[str]:
    """Every code the sheet asks about, in the order both tabs print it.

    One function, because two of them had drifted. D34 registered that the
    Podobnost tab prints the rating tab's order, and on 2026-11-02 the rating
    tab was cut into two blocks while this order was computed in two places.
    Only one of them was cut, so the tab that asks which two criteria are the
    same thing listed them in a different order from the tab the rater had
    just read. Neither file could show it: each was consistent with itself,
    and the four workbooks carried the divergence for a day.

    **The order is the measured grouping since 2026-11-16, and was the seed's
    shuffle until then.** The investigator read the sheet and refused the
    shuffle: a column that names each criterion's group while the rows stand
    scattered does not show him a grouping. So inside each block the grouped
    criteria come first, in `reading_order` -- the groups by cohesion, each
    group's members chained from its closest pair -- and the criteria the
    record leaves outside any group follow, in the seed's shuffle, because
    nothing measured places them and a sequence for them would be invented.

    The seed does not move: `order` still draws it, it still fixes which
    ungrouped criterion follows which, and `poradi.json` still records it. What
    changed is that the grouped ones are re-sorted out of it, which is why
    `printed` is written beside it rather than derived from it.

    `rows` prints a heading before each block and `overview` prints this
    sequence flat. The cost of that is in the protocol and in
    `final.reading_order.what_printing_it_costs`: the tab that asks which two
    criteria are the same thing now stands a group's members side by side, so
    the panel's duplicate answers can still disagree with our grouping but are
    no longer blind to it. The column named it from 2026-11-05, so the sort
    adds the adjacency and not the disclosure.
    """
    sheet = czech["panel_sheet"]
    blocks = sheet["blocks"]
    withdrawn = set(sheet.get("withdrawn", {}))
    shuffled = [code for code in order(codes) if code not in withdrawn]
    missing = [code for code in shuffled if code not in blocks["of"]]
    if missing:
        raise SystemExit(f"no block for {' '.join(missing)}")
    measured = reading_order()
    rank = {
        code: place
        for place, code in enumerate(c for g in measured["groups"] for c in measured["within"][g])
    }
    grouped = sorted((c for c in shuffled if c in rank), key=lambda c: rank[c])
    tail = [c for c in shuffled if c not in rank]
    # A criterion reaches the tail only by standing outside every group in the
    # record. Anything else there is a criterion the grouping lost -- renamed,
    # added, or dropped from a group -- and it would print at the bottom of its
    # block looking like a decision somebody made.
    outside = set(czech["groupings_pragmatic"]["outside"]) - withdrawn
    if set(tail) != outside:
        raise SystemExit(
            "the tail is not what the record leaves outside a group: "
            f"{' '.join(sorted(set(tail) ^ outside))}"
        )
    ordered = grouped + tail
    return [c for b in blocks["order"] for c in ordered if blocks["of"][c] == b]


def legend(czech: dict, codes: list[str]) -> list[list[str]]:
    """The tab a rater reads while answering, and the only place the method goes.

    Twenty-nine rows of preamble used to stand above the first criterion, and
    most of it was for somebody else: the chance that four people answering at
    random would agree, the dates this protocol was amended on, why the order is
    shuffled. Those are claims a reviewer of the paper checks and the protocol
    holds them. Here they told four experienced therapists that we were guarding
    against them answering randomly.

    What is left is what a rater needs while answering and nowhere else: what
    they are looking at, and what the four steps of the scale mean. The note
    type is on the tab that asks about it and is not repeated here; what happens
    to the answers goes in the message that carries the link.
    """
    sheet = czech["panel_sheet"]
    scale = czech["vocabulary"]["relevance_scale"]
    out = []
    for line in sheet["legend"]:
        if line and line[0] == PURPOSES:
            out.extend([entry["legend_line"]] for entry in sheet["purposes"].values())
            continue
        if line and line[0] == ANCHORS:
            # A colon, not a dash. The investigator struck the em-dash from
            # the sheet on 2026-10-22: a long dash between a label and its
            # sentence is the punctuation of somebody else's prose, and he
            # has refused that register here before. The anchors in
            # czech.json carry none either, so this is the only place a
            # dash could re-enter.
            out.extend([f"{step['label']}: {step['anchor']}"] for step in scale)
            # And the answer that is not a step on the scale. It is coded as
            # missing, which is what Krippendorff's alpha is built for; placed
            # among the four it would make the distance between steps mean
            # nothing.
            no_answer = czech["vocabulary"]["relevance_no_answer"]
            out.append([f"{no_answer['label']}: {no_answer['anchor']}"])
            continue
        out.append([cell.format(count=len(codes)) for cell in line])
    return out


def clusters(czech: dict) -> dict[str, str]:
    """{code: the group it is in, or the word for standing alone and what it leaned to}.

    The grouping is `czech.groupings.pragmatic_clusters`, measured on 2026-11-05
    and amended on 2026-11-16, when the four the audit had taken out of groups
    went back into them. The four that remain outside are the four nothing ever
    placed, and since 2026-11-16 each of them also names, in brackets, the group
    it sits closest to -- the investigator asked for that after reading them.

    The group in the brackets is read from `closest.group` in the clustering
    artefact, not written here: it is a measurement, and a criterion's closest
    group moves when what the groups hold moves. The bracket says nothing about
    how close it is, because the answer for all four is "barely" and a rater has
    no use for a share; `legend_line` says the link is weak and
    `why_the_nearest_group_is_in_brackets` records what printing it costs.
    """
    record = czech["groupings_pragmatic"]
    found = {
        code: name
        for name, members in czech["groupings"][record["grouping"]].items()
        for code in members
    }
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    closest = {
        code: row["closest"]["group"]
        for code, row in final["the_four_that_stand_outside"]["criteria"].items()
    }
    for code in record["outside"]:
        found[code] = record["outside_label_nearest"].format(group=closest[code])
    return found


#: One light fill per group, in `reading_order`'s sequence, and a grey for the
#: criteria that stand in no group. Keyed by position and not by name, because
#: the group names are Czech and the Czech lives in the data: this file stays
#: readable by anyone the repository is public to. Light on purpose -- the text
#: in those cells is black and a rater reads it for hours. A ninth group would
#: raise rather than reuse one of these, because two groups in one colour is
#: exactly the fault the colour is here to prevent.
GROUP_SHADING = (
    "#e3f0fb",
    "#e6f4ea",
    "#fff4e5",
    "#f3e8fd",
    "#e7f6f5",
    "#fdf2f8",
    "#fdf9e3",
    "#fde8e6",
)
OUTSIDE_SHADING = "#f1f3f4"


def shading(czech: dict) -> dict[str, str]:
    """{code: the fill its row gets on the rating tabs}.

    A CSV carries no colour, so this is for whoever writes the workbooks, and
    it is here rather than in that script so the colour and the order come from
    one place: a workbook written with the sort and not the fills would show
    stripes cutting across the groups.

    **Keyed by the group's place in the record, not by its cohesion.** The first
    version keyed the fills to `reading_order`, which is the cohesion ranking,
    and on 2026-11-16 four criteria moved between groups: the ranking shifted,
    and six of the eight groups would have changed colour with it although
    nobody decided that. A fill that moves when a figure moves is a fill nobody
    can learn. The record's own order moves only when somebody edits the record.
    """
    groups = czech["groupings"][czech["groupings_pragmatic"]["grouping"]]
    if len(groups) > len(GROUP_SHADING):
        raise SystemExit("more groups than fills; add a colour rather than reusing one")
    found = {
        code: colour
        for colour, members in zip(GROUP_SHADING, groups.values(), strict=False)
        for code in members
    }
    for code in czech["groupings_pragmatic"]["outside"]:
        found[code] = OUTSIDE_SHADING
    return found


def rows(czech: dict, codes: list[str], catalog: dict, purpose: str = None) -> list[list[str]]:
    """One rating tab: two rows of heading, then every candidate.

    `purpose` names which of the two note types this tab is about. The two are
    not two versions of one thing -- the American rule keeps diagnosis, plan,
    symptoms, prognosis and progress out of a therapeutic note by name -- so a
    property may be essential on one tab and pointless on the other, and the
    rater answers each on its own tab without seeing the other answer.
    """
    sheet = czech["panel_sheet"]
    purposes = sheet["purposes"]
    purpose = purpose or next(iter(purposes))
    if purpose not in purposes:
        raise SystemExit(f"unknown purpose {purpose!r}")
    out = [list(sheet["header"])]
    # The column that said what the property is judged over was removed on
    # 2026-11-02: two of the three candidates it existed for left the sheet and
    # the third prints as one note by an override, so all forty-six rows carried
    # the same value. `header_note` and `removed_columns` in czech.json keep why,
    # and the vocabulary and the override stay there because they still say what
    # each measurement is computed over.
    # Two blocks since 2026-11-02, content first, language and form second. The
    # first rater asked for the split and the cut is what he needs in front of
    # him to answer: content needs the transcript, language needs the note. The
    # order inside a block is the seed's and is not redrawn, so this only cuts
    # the one list in two. `blocks_note` in czech.json records the five places
    # where the cut differs from family F4 and why each of them was decided.
    blocks = sheet["blocks"]
    # The cluster column, added 2026-11-05. Until 2026-11-16 the rows were NOT
    # sorted by it, so that the Podobnost tab -- which prints this tab's order,
    # as D34 registered -- would not stand a group's members side by side while
    # asking which two criteria are the same thing. The investigator read the
    # sheet and overruled it: a column of group names beside scattered rows
    # shows nobody a grouping, and he is the reader this sheet is for. `asked`
    # sorts, `GROUP_SHADING` colours, and what it costs the duplicate question
    # is recorded in the protocol instead of being avoided here.
    group = clusters(czech)
    sequence = asked(czech, codes)
    for block in blocks["order"]:
        out.append([])
        out.append([blocks["names"][block]] + [""] * (len(sheet["header"]) - 1))
        for code in [c for c in sequence if blocks["of"][c] == block]:
            entry = czech["candidates"][code]
            # One example, and it is the failing one. A pair of them -- this way,
            # not that way -- was two cells of reading for every criterion and the
            # investigator cut it. The failing case is the informative half: a
            # criterion written as the absence of a fault has a positive example
            # that reads as an ordinary sentence and says nothing about what is
            # being asked. The cost is recorded rather than hidden: a column of
            # nothing but failures makes every property look like a live problem,
            # which can only push an answer up, and the protocol says so.
            example = entry["example"]
            # Second, not first: column A stays the criterion, so the block
            # headings and the tail line up with it as they did, and the group
            # reads as context beside the name rather than ahead of it.
            out.append([entry["name"], group.get(code, ""), entry["statement"], example, "", ""])
    # Nothing follows the last candidate. Three open questions stood here with
    # blank rows under each until 2026-10-23, and on a phone the tab stopped
    # looking like a table twenty rows before it ended. Two of them are about a
    # particular criterion and are answered in its note; the third has no row to
    # attach to and lives at the bottom of the legend.
    # Two lines and the blank rows under them, and nothing else. The tail was
    # empty from 2026-10-23, when twenty rows of prose under the last criterion
    # stopped the tab looking like a table on a phone and the investigator
    # refused it. What returns is the one question that has no row to attach to,
    # and it returns with a rating: a rater who names a missing property says in
    # the same four steps how essential it is. The guard is narrowed rather than
    # dropped, because what made the old tail unreadable was its length.
    if len(sheet["tail"]) > 2:
        raise SystemExit("the rating tab is the table; the tail is a heading and one line")
    if sheet["tail"]:
        out.append([])
        width = len(sheet["header"])
        for line in sheet["tail"]:
            out.append([line[0]] + [""] * (width - 1))
        for _ in range(TAIL_BLANKS):
            out.append([""] * width)
    return out


def overview(czech: dict, codes: list[str]) -> list[list[str]]:
    """The whole list on one screen, with a column for naming a duplicate.

    The panel is asked which two criteria are the same thing, and until this tab
    existed it was asked of someone reading forty-eight items in a shuffled
    order with no way to look back at the thirty they had passed. The
    investigator's own proposal was to print our candidate pairs beside them,
    which would have asked the panel to agree with us rather than to answer.

    So this prints no pair and no suggestion: the rating tab's order, the name,
    the one sentence, and two empty columns, one for the other criterion and one
    for what makes the pair alike. The second one arrived on 2026-10-26: the
    reason had been going into the rating tab's note column, which split one
    answer across two tabs and put half of it in a column meant for something
    else. The first one asked for a code until 2026-11-05 and asks for a name
    now, which is the one field on the whole sheet where a rater typed an
    identifier instead of choosing one.

    The order comes from `asked`, which is where the rating tab's comes from too,
    so a rater meets the criteria here in the sequence they have just read.
    Sorting by code would stand the nine criteria of the language layer side by
    side because they were added together, and that is a claim nobody made. The
    blocks are a claim as well, but one the first rater asked for and one the
    rating tab already makes on the screen before this one.
    """
    sheet = czech["panel_sheet"]
    out = [[sheet["overview_intro"]], [], list(sheet["overview_header"])]
    for code in asked(czech, codes):
        entry = czech["candidates"][code]
        out.append([entry["name"], entry["statement"], "", ""])
    # The question about what the list is missing sits under the list. It was on
    # the legend from 2026-10-23, where it went when it was cut from under the
    # rating table, and the investigator read its "napiste sem" and said what the
    # sentence had been saying all along: the question is about the list of
    # criteria, so it belongs with the list rather than three tabs away from it.
    return out


def as_csv(table: list[list[str]]) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(table)
    return buf.getvalue()


def main() -> int:
    catalog = _catalog_module()
    cat = catalog.load()
    czech = catalog.load_czech()
    problems = catalog.czech_problems(cat, czech)
    if problems:
        # A sheet built from a drifted file is a sheet whose results answer a
        # question nobody asked. Five views once claimed five different counts.
        for line in problems:
            print(line)
        return 2

    codes = catalog.ids(cat, "candidates")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    names = list(czech["panel_sheet"]["purposes"])
    written = 0
    for rater in raters():
        first = rater.get("first") or names[0]
        order_of_tabs = [first] + [p for p in names if p != first]
        # The legend is the workbook's first tab, which the investigator changed
        # by hand on 2026-10-22 and is right: a rater who opens the file on a
        # rating tab has not read what the four steps of the scale mean. The
        # position in the file name is the position among the rating tabs, which
        # still alternates between raters, so it keeps counting from one.
        for position, purpose in enumerate(order_of_tabs, start=1):
            table = rows(czech, codes, cat, purpose)
            name = f"hodnoceni-{rater['surname']}-{position}-{purpose}.csv"
            (OUT_DIR / name).write_text(as_csv(table), encoding="utf-8")
            written += 1
        name = f"hodnoceni-{rater['surname']}-legenda.csv"
        (OUT_DIR / name).write_text(as_csv(legend(czech, codes)), encoding="utf-8")
        written += 1
        # The tab's own name is in the data, because the investigator renamed it
        # in his workbook and the builder follows him rather than the reverse.
        tab = czech["panel_sheet"]["overview_tab_name"].lower()
        name = f"hodnoceni-{rater['surname']}-{tab}.csv"
        (OUT_DIR / name).write_text(as_csv(overview(czech, codes)), encoding="utf-8")
        written += 1
    # What the sheet printed, so an answer can be joined back to a criterion.
    # `order` is the seed's shuffle of all the candidates and is *not* the printed
    # sequence: it precedes the three withdrawals and the split into blocks, so
    # joining answers by position against it would be off by three rows and by a
    # block boundary. It stays, because the shuffle is the method; `printed` is
    # added beside it.
    #
    # And the names, because with the code off the sheet a name is what a rater's
    # row carries -- and names are not frozen. K13 was renamed on 2026-11-02 and
    # czech.json keeps `reworded_on` for that. A rename between this build and the
    # answers makes the answers unjoinable unless the build wrote down which name
    # stood for which code, which is what this does.
    sequence = asked(czech, codes)
    blocks = czech["panel_sheet"]["blocks"]
    (OUT_DIR / "poradi.json").write_text(
        json.dumps(
            {
                "seed": SEED,
                "order": order(codes),
                "items": len(codes),
                "purposes": names,
                "first_tab": "legenda",
                "tab_order": {r["surname"]: r.get("first") for r in raters()},
                "printed": sequence,
                "printed_items": len(sequence),
                "withdrawn": sorted(czech["panel_sheet"].get("withdrawn", {})),
                "blocks": [
                    {"block": b, "codes": [c for c in sequence if blocks["of"][c] == b]}
                    for b in blocks["order"]
                ],
                "names": [{"code": c, "name": czech["candidates"][c]["name"]} for c in sequence],
                "built_on": BUILT_ON,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"wrote {written} tabs to {OUT_DIR} | raters: {len(raters())} | items: {len(codes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
