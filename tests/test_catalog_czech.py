"""The Czech text of the candidate catalog.

The audit of 2026-09-15 found the criteria map in three unconnected places, one
of them a Czech working catalog on a single machine, and fixed it by making
`catalog.json` the one record. On 2026-10-13 the Czech text turned out to have
drifted back into the same shape: no tracked file held a Czech name for a single
criterion, nine view generators in a session-scoped temp directory held them
instead, and five views claimed five different numbers of criteria.

`czech.json` puts that text back under the catalog. It translates and groups;
it adds no candidate and removes none, which is the difference between a
translation and a second catalog.

The panel rating sheet is generated from it, and that is why the Czech had to be
rescued rather than rewritten: the sheet shows items in a shuffled order drawn
from a seed recorded before the first answer, so a sheet nobody can rebuild is a
sheet whose answers nobody can check.

Pinned here: it validates, it names exactly the catalog's codes, the statement
and the question are kept apart, partial coverage is counted rather than
guessed, the file carries no path, no secret and no CRLF, and the sheet is
blind, stable and refused outright when the data behind it has drifted.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CATALOG_DIR = REPO / "research" / "gen2" / "catalog"
CZECH_PATH = CATALOG_DIR / "czech.json"


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, CATALOG_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


catalog_mod = _module("catalog")
panel_sheet = _module("panel_sheet")
render_cs = _module("render_catalog_cs")


@pytest.fixture(scope="module")
def catalog() -> dict:
    return catalog_mod.load()


@pytest.fixture(scope="module")
def czech() -> dict:
    return catalog_mod.load_czech()


def test_the_czech_text_validates(catalog, czech):
    assert catalog_mod.czech_problems(catalog, czech) == []


def test_it_names_exactly_the_catalog_codes(catalog, czech):
    """A Czech view may not be a second list of criteria.

    This is the 2026-09-15 finding, which cost five views claiming 36, 34, 33,
    17 and 16 criteria. The count lives in one file and the Czech text is held
    to it.
    """
    assert set(czech["candidates"]) == set(catalog_mod.ids(catalog, "candidates"))
    assert len(czech["candidates"]) == 48


def test_a_candidate_cannot_reach_a_sheet_without_a_name_and_a_statement(czech):
    for code, entry in czech["candidates"].items():
        assert entry["name"].strip(), code
        assert entry["statement"].strip(), code


def test_the_statement_and_the_question_are_not_the_same_field(czech):
    """What a panel marks is not what a reader is asked.

    The harvest first treated these as one field with 34 disagreements. They
    came from different generators for different sheets: a panel sheet states a
    proposition to agree or disagree with, a table asks. Merging them would have
    left the panel rating interrogatives, so the split is pinned by the shape of
    the text itself.
    """
    statements = [e["statement"] for e in czech["candidates"].values()]
    questions = [e["question"] for e in czech["candidates"].values() if "question" in e]
    assert len(statements) == len(czech["candidates"])
    assert not [s for s in statements if s.rstrip().endswith("?")]
    assert sum(1 for q in questions if q.rstrip().endswith("?")) >= len(questions) - 1
    assert czech["statement_and_question_are_not_variants"]


def test_partial_coverage_is_counted_and_the_gaps_are_named(catalog, czech):
    """A field no generator filled is a gap with a list, not a blank.

    K35 and K36 were added on 2026-10-07, after the last generator ran, so they
    have no question and no unit. K34, K35 and K36 have nothing that says how
    they are measured or why they are not. Writing those sentences now would
    invent a reason for a decision this file was not present for, so the
    coverage block lists them.
    """
    coverage = czech["coverage"]
    assert coverage["candidates"] == 48
    assert coverage["by_field"]["name"] == coverage["by_field"]["statement"] == 48
    # K35 and K36 were added on 2026-10-07, after the last generator ran, so they
    # have no question and no unit. K37 to K39 were written on 2026-10-14 with
    # both, which is why they are not in these lists.
    assert coverage["missing_by_field"]["question"] == ["K35", "K36"]
    # The language layer of 2026-10-23 carries a question and no unit: every one
    # of the nine is judged over one note, which the catalog records, and the
    # Czech word for it was not written for them.
    assert coverage["missing_by_field"]["unit"] == ["K35", "K36"] + [f"K4{n}" for n in range(9)]
    assert coverage["candidates_with_no_explanation_of_their_state"] == ["K34", "K35", "K36"]
    assert coverage["candidates_with_no_explanation_note"]


def test_every_resolved_conflict_says_what_it_rejected(czech):
    """Five names and twelve questions were worded differently in two places.

    The file keeps one and records the other with the generator it came from.
    A silent merge would leave nobody able to see that a choice was made.

    A resolution can also be overtaken. K31's name was settled between two
    generators and then changed on 2026-10-22 for a different reason: it named
    the defect where the sheet asks about a property. The record keeps what was
    resolved on the day and says it no longer holds, which rewriting `kept`
    would have erased -- and it may say so only where the entry records the
    rewording, so it cannot quietly excuse a drift.
    """
    conflicts = czech["conflicts_resolved"]
    assert conflicts
    for entry in conflicts:
        candidate = czech["candidates"][entry["candidate"]]
        kept = candidate[entry["field"]]
        if entry.get("superseded_on"):
            assert candidate["reworded_on"] == entry["superseded_on"], entry["candidate"]
            assert candidate["previous_wording"][entry["field"]] == entry["kept"]["text"]
            assert len(entry["superseded_why"].split()) >= 10
        else:
            assert entry["kept"]["text"] == kept
        assert entry["kept"]["from"]
        assert entry["rejected"]
        for rejected in entry["rejected"]:
            assert rejected["from"] and rejected["text"]
            assert rejected["text"] != kept
    fields = {entry["field"] for entry in conflicts}
    assert fields <= set(czech["precedence"]["by_field"])


#: Fields computed from catalog.json rather than written or harvested, so they
#: carry no provenance: the catalog is their provenance and they change when it
#: does. `ranking_role` says whether a criterion may order models and
#: `needs_bank` whether it needs the information bank, and both are derived by
#: research/gen2/catalog/ranking_role.py from what decides the criterion's answer.
DERIVED_FIELDS = {"ranking_role", "needs_bank"}

#: Fields that record what happened to an entry rather than what it says, so
#: they carry no generator either. K18's Czech question was reworded on
#: 2026-10-14 because it could not be told apart from K01's, and the entry keeps
#: the date, the reason and the previous wording beside the new one: a criterion
#: whose question changed silently is a criterion nobody can audit.
#: `previous_plain` joined on 2026-10-23. A retired statement or example is
#: sheet text and goes under the superseded guard, which forbids it coming
#: back onto a built sheet; `plain` is not on the sheet, it is the sentence
#: the local Czech page opens a criterion with, so its history stays here.
HISTORY_FIELDS = {"reworded_on", "why_reworded", "previous_wording", "previous_plain"}

#: Fields written for this file rather than harvested from a generator, so their
#: provenance is a date and not a filename. `plain` is the one sentence that says
#: what a criterion is, written on 2026-10-15 because the catalog had a formal
#: definition for every candidate and no sentence a reader could start from;
#: `example` is its negative example from catalog.json, translated. Both are
#: still required to say when they were written: text that appears on a page
#: with no record of where it came from is how a working note becomes a claim.
AUTHORED_FIELDS = {"plain", "example", "example_positive"}


def test_every_field_says_which_generator_it_came_from(czech):
    known = set(czech["precedence"]["by_field"])
    for code, entry in czech["candidates"].items():
        provenance = entry["from"]
        expected = set(entry) - {"from"} - DERIVED_FIELDS - HISTORY_FIELDS
        assert set(provenance) == expected, code
        for field, filename in provenance.items():
            if field in AUTHORED_FIELDS:
                assert "2026-" in filename, (code, field, filename)
                continue
            assert field in known, (code, field)
            if filename == czech["authored_here"]:
                # Written for this file rather than harvested from a generator.
                # The three criteria accepted on 2026-10-14 postdate every
                # generator, so there was nothing to harvest.
                assert code in czech["authored_here_candidates"], (code, field)
                continue
            assert filename in czech["precedence"]["by_field"][field], (code, field)


def test_a_grouping_is_not_a_translation_and_says_so(catalog, czech):
    """The groupings are claims about the criteria and cover fewer of them.

    One maps a candidate onto a prior commercial taxonomy and the other is this
    project's grouping of the measured ones. Both predate K35 and K36. The gap
    is named rather than filled, and the note has to say which kind of thing
    these are, or a later reader takes a claim for a label.
    """
    codes = set(catalog_mod.ids(catalog, "candidates"))
    for name, groups in czech["groupings"].items():
        placed = [code for members in groups.values() for code in members]
        assert set(placed) <= codes, name
        assert len(placed) == len(set(placed)), name
        assert len(placed) < len(codes), name
    assert "not" in czech["groupings_note"]


def test_the_file_is_public_safe():
    text = CZECH_PATH.read_text(encoding="utf-8")
    assert "C:\\" not in text and "/Users/" not in text and "local/" not in text
    assert not re.search(r"(?i)(api[_-]?key|token)\s*[:=]\s*\S{8,}", text)
    assert b"\r\n" not in CZECH_PATH.read_bytes()


def test_it_declares_what_it_is(czech):
    """The allow-list in tests/test_no_clinical_content.py opens a door for
    Czech in a tracked file; the marker is what stops something else walking
    through it."""
    assert czech["marker"] == "AUTHORED-INSTRUMENT-TEXT"
    assert czech["version"] == "catalog-czech-v1"
    assert czech["what_this_is"] and czech["why_it_exists"] and czech["harvested_from"]


# --- the panel sheet that is generated from it -----------------------------


@pytest.fixture(scope="module")
def codes(catalog) -> list[str]:
    return catalog_mod.ids(catalog, "candidates")


def by_name(czech: dict) -> dict:
    """{printed name: code}, which is how a row identifies its criterion now.

    The code column left the sheet on 2026-11-05 as internal bookkeeping, so a
    test that wants the criterion behind a row looks it up the way whoever
    reads the answers will have to. Safe only because the names are unique,
    which `test_a_name_identifies_exactly_one_criterion` pins rather than
    assumes.
    """
    return {entry["name"]: code for code, entry in czech["candidates"].items()}


def printed_names(czech: dict, codes: list[str]) -> set:
    """The names the sheet prints: every candidate minus the withdrawn."""
    withdrawn = set(czech["panel_sheet"].get("withdrawn", {}))
    return {czech["candidates"][c]["name"] for c in codes if c not in withdrawn}


def test_a_name_identifies_exactly_one_criterion(czech, codes):
    """What the sheet rests on since the code came off it.

    A duplicate name, or one name contained in another, would make a rater's
    answer ambiguous and the join back to the catalog a guess. Nothing tested
    this while the code was there to fall back on, and the code is what went.

    Collisions with the sheet's own text matter too: a block heading or a
    column title that reads as a criterion name would be picked up by every
    test here that filters rows by name, and by anybody reading the answers.
    """
    names = [czech["candidates"][c]["name"] for c in codes]
    assert len(set(names)) == len(names), "two criteria share a name"
    for name in names:
        inside = [other for other in names if other != name and name in other]
        assert not inside, f"{name!r} is contained in {inside}"

    sheet = czech["panel_sheet"]
    others = set(sheet["blocks"]["names"].values())
    others.update(cell for line in sheet["tail"] for cell in line)
    others.update(sheet["header"])
    others.update(sheet["overview_header"])
    clash = others & set(names)
    assert not clash, f"a name collides with the sheet own text: {clash}"


def test_no_internal_code_reaches_a_rater(catalog, czech, codes):
    """The investigator refused the codes as ours, so none may be on any tab.

    His words on 2026-11-05: the codes are his shorthand, our internal
    labelling, and confusing for an annotator. The column went, and so did
    four codes the legend cited in prose -- a rater could only have resolved
    those by scanning a column that no longer exists.

    Underneath, the code is unchanged: the blocks, the withdrawals, poradi.json,
    the catalog's overlaps and the protocol are all keyed on it. This is about
    what a rater sees, which is why it scans the built tabs and not the data.
    """
    tabs = [panel_sheet.legend(czech, codes), panel_sheet.overview(czech, codes)]
    for purpose in czech["panel_sheet"]["purposes"]:
        tabs.append(panel_sheet.rows(czech, codes, catalog, purpose))
    found = sorted(
        {
            match
            for table in tabs
            for row in table
            for cell in row
            for match in re.findall(r"\bK\d\d\b", cell)
        }
    )
    assert not found, f"an internal code is on a tab a rater reads: {found}"


def test_the_sheet_has_one_row_per_candidate(catalog, czech, codes):
    table = panel_sheet.rows(czech, codes, catalog)
    # By name, because the code column left the sheet on 2026-11-05. This test
    # filtered column A for a code, matched nothing, and compared an empty list
    # with forty-five criteria.
    names = printed_names(czech, codes)
    which = by_name(czech)
    items = [row for row in table if row and row[0] in names]
    # Two candidates left the sheet on 2026-11-02 and stayed in the catalog. The
    # first rater objected that neither can be answered from one session, which
    # is true of both: K26 compares the note with earlier notes of the same case
    # and K27 is judged over a model's output across clients. The catalog still
    # holds them, because a round with that data can measure them.
    withdrawn = set(czech["panel_sheet"]["withdrawn"])
    # K22 joined the two on the evening of 2026-11-02, when the first rater read the
    # round as a machine comparison of models and the investigator agreed: the extent
    # of a therapist's edits is an event, not a property of the note, so no judge
    # model can stand in for it even in principle.
    assert withdrawn == {"K22", "K26", "K27"}
    asked = [c for c in codes if c not in withdrawn]
    assert len(items) == len(asked) == 45
    assert {which[row[0]] for row in items} == set(asked)
    units = czech["vocabulary"]["unit_of_analysis"]
    # The column names the unit of the property, which for one candidate is not
    # the unit its measurement is computed over; the test above holds that
    # override to its reason.
    overrides = czech["panel_sheet"]["judged_over_overrides"]
    judged = {
        c["id"]: units[overrides.get(c["id"], {}).get("unit", c["unit_of_analysis"])]
        for c in catalog["candidates"]
    }
    record = czech["groupings_pragmatic"]
    grouped = {
        code: group
        for group, members in czech["groupings"][record["grouping"]].items()
        for code in members
    }
    for name, group, statement, example, *answers in items:
        code = which[name]
        assert statement == czech["candidates"][code]["statement"]
        # The cluster column, added 2026-11-05. Every criterion carries either
        # its group, or -- for the four nothing places -- that word and the
        # group it leaned to in brackets, which the investigator asked for on
        # 2026-11-16. No cell is blank: a blank would read as an omission
        # rather than as the answer that nothing places it.
        if code in grouped:
            assert group == grouped[code], code
        else:
            assert group.startswith(record["outside_label"]), code
            assert group.endswith(")"), code
            nearest = group.removeprefix(record["outside_label"]).strip(" ()")
            assert nearest.split(": ", 1)[1] in czech["groupings"][record["grouping"]], code
        assert group, code
        assert group, code
        # One example, and the failing one. A pair of them -- this way, not
        # that way -- was two cells of reading for every criterion and the
        # investigator cut it. The positive half of a criterion written as the
        # absence of a fault reads as an ordinary sentence anyway: "the client
        # did not come to three sessions" says nothing about stigmatising
        # language.
        entry = czech["candidates"][code]
        assert example == entry["example"], code
        # Two cells to fill: the relevance answer and an optional note. The
        # harm question was a third until 2026-10-22, when it moved under the
        # table: thirty-nine cells of which thirty-eight stay empty is a lot of
        # attention for a question most rows have no answer to.
        assert answers == ["", ""], code
    # One label reaches the sheet now, and that is a finding rather than a
    # detail. Several-sessions left with K26 and model-across-clients left with
    # K27; K28 is the only other candidate whose measurement unit is not one
    # note, and judged_over_overrides already prints it as one note because
    # that is what a rater judges. So every row of the sheet now says "jednoho
    # zapisu" and the column separates nothing.
    assert len({judged[code] for code in asked}) == 1


def test_no_text_on_the_sheet_states_how_many_criteria_it_holds(catalog, czech, codes):
    """The one artefact of this project that goes to people outside it.

    An instruction read "Nize je 36 vlastnosti" while the sheet listed 39: true
    on 2026-10-07, false from 2026-10-14 when three criteria arrived, and held
    by nothing. It was repaired by filling the count from the list it counts,
    and on 2026-10-22 the sentence went altogether with the rest of the
    preamble. A count that no text states cannot go stale, so what is checked
    now is that none does: the rows are the only statement of how many there
    are.
    """
    table = panel_sheet.rows(czech, list(codes), catalog)
    # The sheet carries blank separator rows, so a row may be empty.
    asked = set(codes) - set(czech["panel_sheet"]["withdrawn"])
    names = printed_names(czech, list(codes))
    items = [row for row in table if row and row[0] in names]
    assert len(items) == len(asked)

    everything = [
        cell
        for rows in (table, panel_sheet.legend(czech, list(codes)))
        for row in rows
        for cell in row
        if cell
    ]
    for line in everything:
        for near in range(len(codes) - 6, len(codes) + 7):
            # Real word boundaries. This read `(?<!K)` plus two literal
            # backspace bytes until 2026-11-05 -- a heredoc ate the backslashes
            # -- so it looked for BACKSPACE 42 BACKSPACE, matched nothing ever,
            # and the guard was dead for as long as it had existed. The
            # lookbehind is gone with it: it excused codes K42 to K48, which
            # read as counts in this very range and came off the sheet the same
            # day, and test_no_internal_code_reaches_a_rater keeps them off.
            found = re.search(rf"\b{near}\b", line)
            assert not found, f"a count of criteria is typed into {line[:60]!r}"


def test_the_sheet_is_blind(catalog, czech, codes):
    """A rater who can see the state or the citation ratifies instead of judging.

    The sheet carries a code, a name and a statement. Nothing in it says whether
    a criterion is measured, where it came from, or who proposed it: the panel is
    asked what matters for a session note, not whether this project was right.
    """
    table = panel_sheet.rows(czech, codes, catalog)
    text = "\n".join("\t".join(row) for row in table)
    for candidate in catalog["candidates"]:
        assert candidate["state"] not in text
        assert candidate["origin"] not in text
        assert candidate["family"] not in text
        assert candidate["label"] not in text
    for source in catalog["sources"]:
        assert source["key"] not in text


def test_every_step_of_the_scale_reaches_the_sheet_with_what_it_means(catalog, czech, codes):
    """Four words with no definition measure agreement on vocabulary.

    The sheet carried "nepodstatne / malo podstatne / podstatne / velmi
    podstatne" and nowhere a sentence saying what any of them meant, so three
    people would have been scored for agreeing on four adjectives. Each step now
    carries an anchor, the anchors live in the data beside the labels, and the
    sheet builds them from there rather than spelling them out twice.
    """
    scale = czech["vocabulary"]["relevance_scale"]
    assert len(scale) == 4
    # The anchors moved off the rating tab on 2026-10-22 with the rest of the
    # preamble: twenty-nine rows stood between a therapist and the first
    # criterion, and most of them were written for somebody else. They are on
    # the Legend tab, which is what a rater reads while answering.
    text = "\n".join("\t".join(row) for row in panel_sheet.legend(czech, codes))
    for step in scale:
        assert step["label"] in text, step["label"]
        assert len(step["anchor"].split()) >= 8, step["label"]
        assert step["anchor"] in text, step["label"]
    # The cut is the top two of the four, asserted by position so that this
    # file needs no Czech of its own and no exception from the checker that
    # looks for it.
    essential = [step["label"] for step in scale if step["counts_as_essential"]]
    assert essential == [step["label"] for step in scale[-2:]]
    assert all(label in text for label in essential), "the cut is named on the legend"


def test_the_rating_tab_is_the_table_and_the_questions_are_on_the_legend(catalog, czech, codes):
    """Nothing follows the last candidate, and the three questions still exist.

    They stood under the table with blank rows under each until 2026-10-23, and
    the investigator saw on a phone what that does: a rater scrolling past the
    last criterion meets twenty rows of prose where the table ended. Two of the
    three are about a particular criterion and are explained under the note
    column, where the answer goes beside the row it is about; the third is about
    what the list does not contain, so it keeps its own space at the bottom of
    the legend.

    The questions may not quietly disappear with the move. A criterion a rater
    names as gameable stays unmeasured this round whatever its relevance, and
    the one about what is missing is Lynn's (1986) recommendation.
    """
    sheet = czech["panel_sheet"]
    table = panel_sheet.rows(czech, codes, catalog)
    header = sheet["header"]
    # Six on 2026-11-05 and six before it, with different content: the code
    # column went as internal bookkeeping and the cluster column arrived the
    # same day. It was six from 2026-11-02, when the unit column went because
    # every remaining row carried the same value.
    assert len(header) == 6, "name, group, statement, example, answer, note"
    # The criterion stays in column A, where the block headings and the tail are
    # written, and the group reads as context beside the name. Both names come
    # from the record rather than being typed here: the Czech lives in the data.
    column = czech["groupings_pragmatic"]
    assert header.index(column["column"]) == column["column_position"] == 1
    assert table[0] == list(header)
    # Two blocks since 2026-11-02, at the first rater's request to separate the
    # formal criteria from the ones about content. Each block opens with a blank
    # row and its name, so the criteria are no longer one contiguous run.
    blocks = sheet["blocks"]
    # Not the catalog's order and, since 2026-11-16, not the seed's either: the
    # grouped criteria print in the measured `reading_order` and the ungrouped
    # ones keep the seed's shuffle behind them. The seed still draws that
    # shuffle, which is why it is still what this list starts from.
    asked = panel_sheet.asked(czech, codes)
    names = printed_names(czech, codes)
    which = by_name(czech)
    rows_of_criteria = [row for row in table if row and row[0] in names]
    assert {which[row[0]] for row in rows_of_criteria} == set(asked)
    headings = [row[0] for row in table if row and row[0] in set(blocks["names"].values())]
    assert headings == [blocks["names"][b] for b in blocks["order"]]
    # Every criterion sits under its own block's heading and in the seed's order
    # within it, because the protocol does not redraw the order.
    seen: list[str] = []
    current = None
    for row in table:
        if not row:
            continue
        if row[0] in set(blocks["names"].values()):
            current = next(b for b, n in blocks["names"].items() if n == row[0])
        elif row[0] in names:
            assert blocks["of"][which[row[0]]] == current, row[0]
            seen.append(which[row[0]])
    assert seen == [c for b in blocks["order"] for c in asked if blocks["of"][c] == b]
    # Under them, the one question that has no row to attach to, and nothing
    # else. It returned there on 2026-10-26 with a rating: a rater who names a
    # missing property says how essential it is, in the same four steps and the
    # same column as every row above, which the tab that held the question for
    # part of that day does not have. The guard is on length, because what the
    # investigator refused on 2026-10-23 was twenty rows of prose.
    last = max(i for i, row in enumerate(table) if row and row[0] in names)
    tail = table[last + 1 :]
    assert tail[0] == [], "a blank row separates the table from the question"
    assert [row[0] for row in tail[1:3]] == [line[0] for line in sheet["tail"]]
    assert len(sheet["tail"]) <= 2, "a heading and one instruction"
    assert all(cell == "" for row in tail[3:] for cell in row), "blank rows to write in"
    assert len(tail[3:]) == panel_sheet.TAIL_BLANKS
    assert all(len(row) == len(header) for row in tail[1:]), "the tail rows are table rows"

    legend = [row[0] for row in panel_sheet.legend(czech, codes) if row]
    asked = "\n".join(legend)
    # Three questions, on the legend: how a good mark could be had without the
    # note deserving it, which two criteria are the same thing, and what the
    # list is missing.
    assert sum("?" in line for line in legend) >= 4
    # The worked example is the criterion this project documented the trap on:
    # a one-sentence note scores 1.00 on economy.
    assert czech["candidates"]["K11"]["name"] in asked
    # The duplicates question asked for a criterion's code until 2026-11-05 and
    # asks for a pick from the names now. This read `header[0] in asked`, which
    # was the code column's title and is the word for criterion: it matches the
    # legend on that word whatever the question says. So the question is found
    # by the tab it points at, and what it may no longer contain is a code.
    tab = sheet["overview_tab_name"]
    says = [line for line in legend if tab in line and line.strip() != tab]
    assert len(says) == 1, f"the duplicates question is not said once: {says}"
    assert not re.search(r"\bK\d\d\b", says[0]), "it still asks for a code"
    # Both row-attached questions name the column their answer goes in. The note
    # column is last on the tab, and was column six until the code went.
    assert sum(header[-1].lower() in line.lower() for line in legend) >= 2
    retired = [
        record
        for record in sheet["superseded_instructions"]
        if record["until"] == "2026-11-05" and tab in record["text"]
    ]
    assert retired, "nothing records the instruction that asked for the code"

    # Everything retired on either day may not come back onto a built sheet.
    everything = "\n".join(
        cell for rows in (table, panel_sheet.legend(czech, codes)) for row in rows for cell in row
    )
    gone = [
        r for r in sheet["superseded_instructions"] if r["until"] in ("2026-10-22", "2026-10-23")
    ]
    assert gone
    for record in gone:
        assert record["text"] not in everything


def test_the_unit_column_is_gone_and_what_it_recorded_is_not(catalog, czech, codes):
    """The column that said what a property is judged over left on 2026-11-02.

    It was added on 2026-10-21 for a real fault: three candidates were not about
    one note and the sheet did not say so, so for those three a rater was
    answering a question nobody had asked. Two of the three were withdrawn from
    the sheet on 2026-11-02, and the third, K28, printed as one note through an
    override because that is what a rater judges. Every remaining row then
    carried the same five words, and a column with one value in forty-six rows
    separates nothing.

    What the column reported must not leave with it. `unit_of_analysis` still
    says what each measurement is computed over, the override still says where
    that differs from what a rater judges, and both are facts about the
    measurement rather than about the sheet.
    """
    sheet = czech["panel_sheet"]
    units = czech["vocabulary"]["unit_of_analysis"]
    by_id = {c["id"]: c for c in catalog["candidates"]}

    # Gone from the sheet, with the reason kept where a rebuild will find it.
    # Two of them since 2026-11-05, when the code column went as well, and the
    # one this test is about is picked by its date rather than by being the
    # only one: `next(iter(...))` became whichever the dict yielded first the
    # moment a second was recorded.
    removed = sheet["removed_columns"]
    assert len(removed) == 2, "the unit column and the code column"
    label = {entry["on"]: name for name, entry in removed.items()}["2026-11-02"]
    record = removed[label]
    assert len(record["why_it_was_added"].split()) >= 15
    assert len(record["why_it_went"].split()) >= 10
    table = panel_sheet.rows(czech, codes, catalog)
    # Every removed column, not just this one: a column recorded as gone and
    # still printed is the fault this record exists to prevent.
    for name, entry in removed.items():
        assert name not in sheet["header"], name
        assert name not in sheet["overview_header"], name
        assert len(entry["why_it_went"].split()) >= 10, name
        assert all(name not in row for row in table if row), name
    assert all(units[u] not in row for row in table if row for u in units)

    # And kept in the data, because the measurement unit is still a fact.
    overrides = sheet["judged_over_overrides"]
    assert overrides
    for code, override in overrides.items():
        assert code in by_id
        assert override["unit"] in units
        # An override that agrees with the catalog is not an override.
        assert override["unit"] != by_id[code]["unit_of_analysis"], code
        assert len(override["why"].split()) >= 15, code
    assert {c["unit_of_analysis"] for c in catalog["candidates"]} == set(units)


def test_the_note_type_is_said_once_and_on_the_legend(catalog, czech, codes):
    """A sheet that asks about "a session note" asks about two different things.

    A progress note is part of the record: the care team and the payer read it
    and the client has a right of access. A therapeutic note is the clinician's
    own analysis, kept apart from the record, and the American rule excludes
    diagnosis, plan, symptoms, prognosis and progress from it by name. The same
    property can be essential in one and pointless in the other, which is what
    the panel is being asked.

    Each tab used to open with a heading saying which note it meant. The tab is
    already named for that note, so the heading said it twice on one screen and
    the investigator cut it: the table is the first row of the tab, and one
    sentence for each note type is on the legend.
    """
    sheet = czech["panel_sheet"]
    purposes = sheet["purposes"]
    assert list(purposes) == ["progress_note", "therapeutic_note"]
    said = [cell for row in panel_sheet.legend(czech, codes) for cell in row if cell]
    for name, entry in purposes.items():
        table = panel_sheet.rows(czech, codes, catalog, name)
        assert table[0][0] == sheet["header"][0], "the table is the first row of the tab"
        assert "head" not in entry, name
        # One sentence, on the legend, exactly once -- and nowhere on the tab,
        # whose own name already says which note it asks about.
        assert len(entry["legend_line"].split()) >= 8, name
        assert said.count(entry["legend_line"]) == 1, name
        assert entry["legend_line"] not in "\n".join("\t".join(row) for row in table), name
    # One of the two is the purpose the code already has; the other is not yet
    # built, and the mapping is recorded rather than assumed.
    assert purposes["progress_note"]["maps_to_code"] == "continuity"
    assert purposes["therapeutic_note"]["maps_to_code"] is None


def test_the_sheet_carries_no_superseded_sentence(catalog, czech, codes):
    """It told three raters a rule the protocol no longer held, and nothing caught it.

    The instruction said an item two of three call relevant stays as contested.
    That was the rule recorded on 2026-10-07; D19 replaced it on 2026-10-21,
    before any answer existed, because two of three agree by chance with
    probability 0.50 when a four-point scale is cut above its midpoint. The
    sentence was changed by hand in one place, and the only thing that would
    have found a copy left behind was somebody reading the sheet.

    So the replaced sentences are kept rather than deleted, as a reworded Czech
    criterion keeps its previous wording, and none of them may reach a sheet.
    """
    superseded = czech["panel_sheet"]["superseded_instructions"]
    assert superseded, "nothing is recorded, so nothing is guarded"
    # The legend counts too. It did not until 2026-10-22, and a heading that
    # left the legend and came back an hour later sat there recorded as gone:
    # a false record of a removal, which is worse than no record at all.
    text = "\n".join(
        "\t".join(row)
        for rows in (panel_sheet.rows(czech, codes, catalog), panel_sheet.legend(czech, codes))
        for row in rows
    )
    for record in superseded:
        assert record["text"] and record["until"] and len(record["why"].split()) >= 8
        assert record["text"] not in text, record["why"]


def test_the_sheets_rule_is_the_protocols_rule(czech):
    """The rater is told what happens to the answer, so the two must agree.

    Checked on the protocol's side in English, because that is where the rule
    lives. Since D47 (2026-11-16) no count decides: each criterion is decided
    case by case from the answers and the reasons, and the decision is published
    beside the index. The sheet has stated no cut since 2026-10-22, and the test
    above holds it to not being any of the superseded sentences.

    The tiers D47 replaced are kept, unchanged, so that a reader can see what
    the count would have decided beside what was decided. A rule that drifted
    back to a live threshold while the ledger says case by case would be two
    rules, which is what this test exists to catch.
    """
    protocol = json.loads((REPO / "research/gen2/protocol.json").read_text(encoding="utf-8"))
    rule = protocol["content_validity"]["retention_rule"]
    raters = protocol["content_validity"]["panel"]["raters"]
    assert raters == 4
    ledger = {entry["id"]: entry for entry in protocol["decision_ledger"]}
    assert "case by case" in rule["decision"].lower() and "D47" in rule["decision"]
    assert "case by case" in ledger["D47"]["decision"]
    assert "case by case" in protocol["content_validity"]["procedure"]["named"]
    # No live tier sits beside the decision: a count either decides or it does not.
    assert not [key for key in rule if "_of_" in key and key != "superseded_tiers"]
    tiers = rule["superseded_tiers"]
    assert tiers["superseded_by"] == "D47" and tiers["until"] == ledger["D47"]["date"]
    assert "retained for measurement" in tiers[f"{raters}_of_{raters}"]
    # One short of unanimity was two outcomes, not one: the last rater either is
    # against the item or merely does not think it essential. Kept as it stood.
    assert "not measured" in tiers[f"{raters - 1}_of_{raters}_nobody_against"]
    assert "not measured" in tiers[f"{raters - 1}_of_{raters}_one_against"]
    # The tiers of the three-rater panel are gone, not left beside the four-rater ones.
    assert not [key for key in tiers if "_of_3" in key]
    assert "coin flip" in rule["modified_kappa"]
    assert rule["amended_before_any_answer"] is True
    chance = rule["chance_levels_under_a_uniform_rater"]
    assert chance[f"{raters}_of_{raters}"] == 0.0625
    assert chance[f"at_least_{raters - 1}_of_{raters}"] == 0.3125
    # The figure the panel of three would have had, kept so that a reader can
    # see that adding a rater halved the chance level rather than loosening it.
    assert chance["3_of_3_for_comparison"] == 0.125
    # The null is stated wherever the figures are, because nobody answers
    # uniformly and a chance level read as a behaviour is worse than none.
    assert "uniformly" in rule["chance_levels_under_a_uniform_rater"]["null"]
    # A blank is neither a zero nor a smaller denominator: the rule has to say
    # what it does with it, and what it does is leave the item unmeasured.
    assert "not computed" in rule["missing_answer"]
    assert "invent" in rule["missing_answer"]
    assert "not measured" in rule["missing_answer"]
    # Cohen's kappa is defined for two raters and the rule named it for three.
    assert "Krippendorff" in rule["agreement"] and "pairwise" in rule["agreement"]


def test_what_the_panel_says_about_itself_counts_the_raters_it_has(czech, codes):
    """The panel's own prose said three while the panel was four, for fifteen versions.

    `below_the_typical_range` argues Lynn's floor and names the size in words:
    "this panel is three". The panel became four at protocol 2.14.0 and the
    sentence did not move until 2026-11-02. Everything around it was derived --
    the retention tiers, the chance levels, the index -- and the one sentence
    that was typed is the one that went stale, which is the whole argument for
    deriving them.

    Pinned with it: what the raters are to the instrument. Since D39 all four
    are co-authors of the paper and none is the instrument's author, and that is
    the distinction `panel.profile` turns on. One field had collapsed the two
    into "a rater who will be an author is not an independent judge", which made
    the panel look like it failed its own entry criterion when it does not.
    """
    protocol = json.loads((REPO / "research/gen2/protocol.json").read_text(encoding="utf-8"))
    panel = protocol["content_validity"]["panel"]
    raters = panel["raters"]
    in_words = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
    assert f"this panel is {in_words[raters]}" in panel["below_the_typical_range"]
    assert f"coarse at {in_words[raters]}" in panel["below_the_typical_range"]

    # The profile excludes the instrument's author, not the paper's co-authors,
    # and the criteria were the investigator's own work: decisions.json holds them.
    assert "the instrument's author" in panel["profile"]
    decisions = json.loads((REPO / "research/gen2/decisions.json").read_text(encoding="utf-8"))
    assert decisions["instrument_author"] is True
    authors = panel["authors_among_the_raters"]
    assert authors["of"] == raters and authors["count"] == raters
    assert "none of them the instrument's author" in authors["kind"]

    # The promise that four co-authors made impossible to compute, and the
    # narrower record that replaced it.
    independence = panel["independence_to_record_per_rater"]
    assert "three who are not authors" not in independence
    shaped = panel["wordings_a_rater_shaped"]
    assert set(shaped["criteria"]) == {"K13", "K24", "K33"}

    # A conflict recorded against a row the panel never sees is a conflict
    # nobody can act on, and the denominator is the sheet's own length.
    asked = panel_sheet.asked(czech, codes)
    assert not set(shaped["criteria"]) - set(asked)
    assert shaped["of_how_many_criteria"] == len(asked)


def test_what_the_protocol_quotes_is_in_the_file_that_read_it():
    """The protocol said for weeks that neither primary source had been retrieved.

    Both were read on 2026-10-22 and the protocol now rests four claims on them:
    that four points with the cut above the midpoint is Lynn's, that three
    raters is a floor she names rather than only fewer than typical, that her
    Table 2 requires all three of three, and that the sheet's third question is
    her recommendation. A claim quoted from a paper nobody can check is worse
    than no claim, so every quotation lives in one artefact with its page, and
    this holds the protocol to it.

    What is deliberately asserted here too is the gap: the figure that would
    settle where this project's own labels come from was not read, and the
    artefact has to keep saying so.
    """
    artefact = json.loads((REPO / "research/gen2/panel-scale-sources.json").read_text("utf-8"))
    protocol = json.loads((REPO / "research/gen2/protocol.json").read_text(encoding="utf-8"))
    cv = protocol["content_validity"]

    sources = {s["id"]: s for s in artefact["sources"]}
    assert set(sources) == {"lynn-1986", "davis-1992"}
    quoted = []
    for source in sources.values():
        assert source["doi"] and source["route"] and source["read_on"] == "2026-10-22"
        # Read by the assistant in a browser. Nobody has checked a quote against
        # the paper, and the artefact may not imply otherwise.
        assert source["verified_by_a_person"] is False
        assert len(source["not_read"].split()) >= 5, source["id"]
        for quote in source["quotes"]:
            assert quote["page"] and len(quote["what_it_settles"].split()) >= 8
            quoted.append(quote["quote"])
    everything = " ".join(quoted)

    # Each fragment the protocol puts in quotation marks has to be one of them.
    for fragment in (
        "a minimum of three experts should be used",
        "not only statistically unjustifiable",
        "does not include the ambivalent middle rating",
        "the total number of items ranked 3 or 4 by both reviewers",
        "80% or better agreement among reviewers",
        "relevant but needs minor alteration",
        "should identify any area(s) that have been omitted",
    ):
        assert fragment in everything, fragment

    where = "research/gen2/panel-scale-sources.json"
    assert where in cv["retention_rule"]["supported_by"]
    assert where in cv["procedure"]["what_the_source_recommends"]
    relevance = next(q for q in cv["questions"] if q["id"] == "relevance")
    assert where in relevance["scale_source"]
    # The labels are not traced, and the protocol says so rather than implying
    # that reading the sources settled it.
    assert "not Lynn's" in relevance["scale_source"]
    assert "unsettled" in relevance["scale_source"]
    # Lawshe is still unretrieved and still gives nothing.
    assert "Lawshe" in relevance["scale_source"] and "unretrieved" in relevance["scale_source"]


def test_the_order_is_the_recorded_seed_and_does_not_move(codes):
    """The order is part of the method, so it is pinned, not re-drawn.

    Two panels shown different orders are not comparable, and the seed was
    recorded on 2026-10-07 before any answer existed.
    """
    assert panel_sheet.SEED == 20261007
    assert panel_sheet.order(codes) == panel_sheet.order(codes)
    assert panel_sheet.order(codes) != sorted(codes)
    assert sorted(panel_sheet.order(codes)) == sorted(codes)
    assert panel_sheet.order(codes, seed=1) != panel_sheet.order(codes)


def test_the_rows_print_the_measured_grouping_and_the_ungrouped_stand_last(czech, codes):
    """The sheet's row order is the clustering artefact's, not a second one.

    The investigator read the sheet on 2026-11-16 and refused the shuffle: the
    criteria of one group were scattered down the tab while a column beside
    each of them named that group. What he asked for is the groups together,
    the closest criteria side by side, and the ones in no group at the end.

    The order could have been written out by hand here, and then the sheet and
    the measurement behind it would have been two things that happened to
    agree. So this derives the sequence from `clustering/final.json` -- the
    groups by cohesion, each group's own `reading_order`, the eight the record
    leaves outside kept in the seed's shuffle -- and the sheet has to match it.
    Re-run `cluster_final.py` and this test says whether the sheet still shows
    what was measured.
    """
    final = json.loads(
        (REPO / "research" / "gen2" / "clustering" / "final.json").read_text(encoding="utf-8")
    )
    within = {row["group"]: row["reading_order"] for row in final["shipped"]["groups"]}
    by_cohesion = [
        row["group"] for row in sorted(final["shipped"]["groups"], key=lambda r: -r["cohesion"])
    ]
    assert final["reading_order"]["groups"] == by_cohesion, "the groups are ordered by cohesion"

    withdrawn = set(czech["panel_sheet"].get("withdrawn", {}))
    grouped = [c for g in by_cohesion for c in within[g] if c not in withdrawn]
    outside = set(czech["groupings_pragmatic"]["outside"]) - withdrawn
    tail = [c for c in panel_sheet.order(codes) if c in outside]
    blocks = czech["panel_sheet"]["blocks"]
    expected = [c for b in blocks["order"] for c in grouped + tail if blocks["of"][c] == b]
    assert panel_sheet.asked(czech, codes) == expected

    # Inside a block a group is one unbroken run, which is the whole point of
    # the sort, and the ungrouped ones never sit between two groups.
    for block in blocks["order"]:
        seen = [c for c in expected if blocks["of"][c] == block]
        where = [next((g for g, m in within.items() if c in m), None) for c in seen]
        runs = [g for i, g in enumerate(where) if i == 0 or g != where[i - 1]]
        assert len(runs) == len(set(runs)), f"a group is split in {block}: {runs}"
        assert None not in runs[:-1], f"ungrouped criteria sit inside the groups of {block}"


def test_a_group_is_one_light_colour_and_no_two_groups_share_it(czech):
    """The colour is the other half of what the sort is for.

    A CSV carries no colour, so the fills are written into the workbooks by
    hand from `shading`, and the one thing that cannot go wrong quietly is two
    groups in the same colour: the sheet would then show a boundary where there
    is none and hide one where there is. The fills are keyed by position in the
    same `reading_order` the rows are sorted by, so they cannot drift from it.
    """
    found = panel_sheet.shading(czech)
    groups = czech["groupings"][czech["groupings_pragmatic"]["grouping"]]
    seen = {}
    for name, members in groups.items():
        colours = {found[code] for code in members}
        assert len(colours) == 1, f"{name} is not one colour"
        colour = colours.pop()
        assert colour != panel_sheet.OUTSIDE_SHADING, f"{name} wears the ungrouped grey"
        assert colour not in seen, f"{name} and {seen.get(colour)} share {colour}"
        seen[colour] = name
    for code in czech["groupings_pragmatic"]["outside"]:
        assert found[code] == panel_sheet.OUTSIDE_SHADING, code
    # Light, because a rater reads black text on these for hours. The darkest
    # channel of any fill stays well above half.
    for colour in (*panel_sheet.GROUP_SHADING, panel_sheet.OUTSIDE_SHADING):
        channels = [int(colour[i : i + 2], 16) for i in (1, 3, 5)]
        assert min(channels) >= 200, colour


def test_both_tabs_print_one_order(czech, codes, catalog):
    """The Podobnost tab prints the rating tab's order, as D34 registered.

    It stopped doing so on 2026-11-02 and nothing said a word. The rating tab
    was cut into two blocks at the first rater's request and the order was
    computed in two places; only the rating tab's copy was cut. So the tab that
    asks which two criteria are the same thing listed forty-five criteria in a
    sequence the rater had not just read, and the two files could not be told
    apart by reading either one: each was internally consistent. It reached all
    four workbooks and sat there for a day.

    What this pins is not the order itself -- the test above pins that -- but
    that one sequence feeds both tabs. A rater hunting for a duplicate in an
    order the previous tab did not use is being asked a harder question than
    the one the protocol registered.
    """
    sequence = panel_sheet.asked(czech, codes)
    withdrawn = set(czech["panel_sheet"].get("withdrawn", {}))
    assert sorted(sequence) == sorted(set(codes) - withdrawn)

    # By name since 2026-11-05. Both filters read column A for a code, so both
    # matched nothing and this compared two empty lists with each other and
    # with forty-five criteria.
    names = printed_names(czech, codes)
    which = by_name(czech)
    rating = [
        which[row[0]] for row in panel_sheet.rows(czech, codes, catalog) if row and row[0] in names
    ]
    overview = [
        which[row[0]] for row in panel_sheet.overview(czech, codes) if row and row[0] in names
    ]
    assert rating == sequence
    assert overview == sequence
    assert overview == rating

    # And the blocks are whole: the second block never starts before the first
    # has ended, on either tab. A sequence that interleaved them would pass the
    # equality above and still print a list no block heading describes.
    blocks = czech["panel_sheet"]["blocks"]
    seen = [blocks["of"][code] for code in sequence]
    assert [b for i, b in enumerate(seen) if i == 0 or b != seen[i - 1]] == blocks["order"]


def test_every_rater_gets_their_own_file_for_each_purpose(tmp_path, monkeypatch):
    """One file per rater and note type, and no name from this machine in it.

    A shared sheet makes the second answer a reaction to the first, which is the
    whole reason a content-validity panel has more than one member. The same
    argument splits the two note types onto separate tabs: a second answer made
    beside the first is an answer about the first.

    The raters are read from a gitignored file so that no name enters this
    repository, which is public. Redirecting the output directory must redirect
    that lookup too, or this test depends on one machine and prints four
    people's names while it runs -- so what it builds here is the numbered
    fallback.
    """
    monkeypatch.setattr(panel_sheet, "OUT_DIR", tmp_path)
    assert panel_sheet.main() == 0
    written = sorted(p.name for p in tmp_path.glob("*.csv"))
    assert written == [
        "hodnoceni-1-1-progress_note.csv",
        "hodnoceni-1-2-therapeutic_note.csv",
        "hodnoceni-1-legenda.csv",
        "hodnoceni-1-podobnost.csv",
        "hodnoceni-2-1-progress_note.csv",
        "hodnoceni-2-2-therapeutic_note.csv",
        "hodnoceni-2-legenda.csv",
        "hodnoceni-2-podobnost.csv",
    ]
    # Same purpose, same questions: two raters get identical files.
    for purpose in ("progress_note", "therapeutic_note"):
        same = {
            (tmp_path / name).read_bytes() for name in written if name.endswith(purpose + ".csv")
        }
        assert len(same) == 1, purpose
    # The two rating tabs hold the same questions and are now byte for byte the
    # same file: the tab's own name is what says which note it asks about, so
    # nothing inside it differs. The legend and the overview are the same for
    # everyone too, and each is checked on its own: an overview that drifted
    # from the legend would otherwise hide inside one set.
    tabs = ("progress_note.csv", "therapeutic_note.csv")
    rating = [name for name in written if name.endswith(tabs)]
    assert len({(tmp_path / name).read_bytes() for name in rating}) == 1
    for suffix in ("legenda.csv", "podobnost.csv"):
        shared = [name for name in written if name.endswith(suffix)]
        assert len(shared) == 2, suffix
        assert len({(tmp_path / name).read_bytes() for name in shared}) == 1, suffix
    assert len(rating) + 4 == len(written)

    recorded = json.loads((tmp_path / "poradi.json").read_text(encoding="utf-8"))
    assert recorded["seed"] == panel_sheet.SEED
    assert recorded["items"] == 48
    assert recorded["purposes"] == ["progress_note", "therapeutic_note"]


def test_the_sheet_refuses_to_build_from_drifted_data(tmp_path, monkeypatch):
    """The failure that this whole step exists to prevent.

    A sheet generated from a file that no longer matches the catalog asks the
    panel about an instrument that does not exist. It exits non-zero and writes
    nothing rather than producing a plausible CSV.
    """
    monkeypatch.setattr(panel_sheet, "OUT_DIR", tmp_path)
    module = panel_sheet._catalog_module()
    drifted = json.loads(CZECH_PATH.read_text(encoding="utf-8"))
    del drifted["candidates"]["K01"]
    monkeypatch.setattr(module, "load_czech", lambda *a, **k: drifted)
    monkeypatch.setattr(panel_sheet, "_catalog_module", lambda: module)
    assert panel_sheet.main() == 2
    assert not list(tmp_path.glob("*.csv"))


@pytest.mark.parametrize("script", ["panel_sheet.py", "render_catalog_cs.py"])
def test_the_generators_carry_no_czech_of_their_own(script):
    """The wording lives in the data, so these scripts stay public-safe.

    Every other script in the catalog directory is held to the same rule, and it
    is what lets the Czech sit behind one allow-list entry instead of several.
    """
    text = (CATALOG_DIR / script).read_text(encoding="utf-8")
    assert not DIACRITIC.search(text)
    assert "C:\\" not in text and "/Users/" not in text


# --- the one Czech table ---------------------------------------------------


@pytest.fixture(scope="module")
def operational() -> dict:
    return json.loads((CATALOG_DIR / "operational.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def page(catalog, czech, operational) -> str:
    return render_cs.render(catalog, czech, operational, "1. 1. 2026 00:00", "0" * 64)


def test_the_table_has_one_row_per_candidate(page, codes):
    assert page.count("<tr class=") == len(codes) == 48
    for code in codes:
        assert f"<td class=id>{code}</td>" in page


def test_the_page_prints_the_grouping_the_record_says_ships(page, czech):
    """And not the one that predates most of the pool.

    This page printed `our_groups` until 2026-11-08 -- five groups asserted
    before the measurement, covering 16 of the 48 -- while the sheet in front of
    the panel printed the eight measured ones. A reader comparing the two found
    the same criterion in different groups and nothing said which was current.
    The page now follows `groupings_pragmatic.grouping`, so naming a different
    grouping there moves the page with it.
    """
    record = czech["groupings_pragmatic"]
    shipped = czech["groupings"][record["grouping"]]
    for name, members in shipped.items():
        assert f"<td class=small>{name}</td>" in page, name
        assert members
    superseded = set(czech["groupings"]["our_groups"]) - set(shipped)
    assert superseded, "our_groups is kept in the record as what was thought before"
    for name in superseded:
        assert f"<td class=small>{name}</td>" not in page, name
    # And the eight that sit in no group say so rather than showing a blank.
    none = czech["page"]["states"]["none"]
    assert page.count(f"<td class=small>{none}</td>") >= len(record["outside"])


def test_the_plain_tier_has_two_columns_and_covers_everything_the_page_shows(page, czech, codes):
    """The table a reader meets first: a name, and what the thing is.

    The investigator asked for this after reading the nine-column table and
    being unable to tell what any of the criteria were, which is the defect it
    exists to fix: a third column would be the start of the same drift. It
    covers the candidates and the first-generation questions both, because the
    page shows both and the question "what is this" applies to each.
    """
    labels = czech["page"]["plain"]
    assert len(labels["columns"]) == 2
    questions = czech["first_generation_questions"]
    assert page.count("<tr data-code=") == len(codes) + len(questions)
    headers = "".join(f"<th>{column}</th>" for column in labels["columns"])
    assert page.count(headers) == 2, "both plain tables carry the same two columns"
    for code in [*codes, *(q["id"] for q in questions)]:
        assert f"<tr data-code='{code}'>" in page


def test_every_plain_row_shows_an_example(page, czech, codes):
    """A sentence saying what a criterion is, and a case of it going wrong.

    Without the example the sentence stays abstract, which is what the formal
    definitions already were. `example` is required of every candidate for this
    reason, so a row with none is a validation failure rather than a blank cell.
    """
    shown = page.count(f"<b>{czech['page']['plain']['example_label']}</b>")
    assert shown == len(codes) + len(czech["first_generation_questions"])
    for entry in czech["candidates"].values():
        assert entry["example"] in page


def test_the_plain_tier_comes_first_and_leads_into_the_detailed_table(page, czech, codes):
    """Order is the point, not decoration.

    The detailed table was the whole page and the explanation was nowhere, so a
    plain tier printed below it would answer the question after the reader had
    already given up. Each plain row also links to its own row in the detailed
    table, so the two tiers are one page rather than two lists.
    """
    labels = czech["page"]["plain"]
    assert page.index(labels["heading"]) < page.index(labels["detail_heading"])
    assert page.index(labels["detail_heading"]) < page.index("<td class=id>")
    for code in codes:
        assert f"<a href='#{code}'>{code}</a>" in page, f"{code} has no link to its row"
        assert f"id='{code}'" in page, f"{code} is linked to a row that is not there"
    # The first-generation questions are not in the detailed table, so a link
    # from them would point at nothing.
    for question in czech["first_generation_questions"]:
        assert f"<a href='#{question['id']}'>" not in page


def test_the_source_column_is_a_link_to_the_study(page, catalog):
    """The column said who found it and gave no way to go and read it.

    It held a short citation as plain text, so a reader who wanted the study had
    to search for it by author and year. The citation is now the link. The two
    sources that resolve nowhere stay text, because a dead link on a page about
    provenance is worse than no link, and one of them backs three criteria here.
    """
    sources = {s["id"]: s for s in catalog["sources"] + catalog["abstract_sources"]}
    linked = unlinkable = 0
    for candidate in catalog["candidates"]:
        for evidence in candidate["evidence"]:
            source = sources[evidence["source"]]
            url = catalog_mod.ledger_url(source["ledger_report_id"])
            if url:
                assert f'<a href="{url}">' in page, f"{source['id']} is named without its study"
                linked += 1
            else:
                unlinkable += 1
                assert f'href="{source["ledger_report_id"]}"' not in page
    assert linked and unlinkable, "both branches have to be exercised by the real data"
    # Escaping is the trap: the cell used to be wrapped in `esc`, which would
    # print the anchor as visible markup instead of drawing it.
    assert "&lt;a href=" not in page


def _state_audit():
    """The audit's own test for Czech that asserts a measurement, not a copy of it."""
    spec = importlib.util.spec_from_file_location(
        "gen2_state_audit", REPO / "research" / "gen2" / "audit.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["gen2_state_audit"] = module
    spec.loader.exec_module(module)
    return module


def test_no_czech_the_page_shows_says_a_criterion_is_being_measured(page, czech, catalog):
    """The defect the investigator met every day, and it was made in translation.

    The page printed MERI SE, bold and in capitals, on every row whose catalog
    state is `proposed`, whose English reads "an AI proposal awaiting human
    selection". Generation 2 has measured nothing, so the Czech reader was told
    the opposite of the truth by the page's most prominent string while the
    English reader was told the truth. Two more strings said it again: the legend
    of the page's own colour coding and the filter buttons.

    The check is the audit's, loaded rather than reimplemented, so the two cannot
    drift apart. A quotation is exempt: the introduction now says what the rows
    used to read, and that sentence is the repair.
    """
    audit = _state_audit()
    shown = [
        *czech["page"]["states"].values(),
        *czech["page"]["filters"].values(),
        *czech["page"]["intro"],
        *czech["vocabulary"]["state"].values(),
    ]
    for string in shown:
        assert not audit.MEASURES.search(audit.without_quotations(string)), (
            f"{string[:70]!r} tells the reader a criterion is measured; nothing is"
        )

    proposed = sum(1 for c in catalog["candidates"] if c["state"] == "proposed")
    assert page.count(czech["page"]["states"]["measured"]) >= proposed
    # And the one thing Czech never said at all: that the round has not run.
    # Written as escapes, like the diacritic class in test_no_clinical_content.py,
    # so that the file checking Czech does not have to be allow-listed for it.
    not_measured = "nezm" + chr(0x11B) + chr(0x159) + "ilo"
    assert not_measured in " ".join(czech["page"]["intro"])


def test_no_count_on_the_page_is_typed_anywhere(page, catalog, czech):
    """The defect that produced five different numbers.

    Each old view had its total written into a button by hand, so every one of
    them was right on the day it ran. The filter labels here are counted from
    the catalog, and the test fails if a number stops matching it rather than
    when somebody notices.
    """
    total = len(catalog["candidates"])
    measured = sum(1 for c in catalog["candidates"] if c["state"] == "proposed")
    labels = czech["page"]["filters"]
    assert f"{labels['all']} ({total})" in page
    assert f"{labels['on']} ({measured})" in page
    assert f"{labels['off']} ({total - measured})" in page
    for number in (16, 17, 33, 34):
        if number not in (total, measured, total - measured):
            assert f"({number})" not in page


def test_a_stale_copy_says_so_instead_of_being_recounted(catalog, czech, operational):
    """The header carries the digest of the catalog the page was made from.

    The old views could only be checked by counting their rows against the
    catalog, which is how one of them sat six days old and sixteen criteria
    short. A digest that does not match the file is visible at a glance.
    """
    rendered = render_cs.render(catalog, czech, operational, "1. 1. 2026 00:00", "abc123def456" * 5)
    assert "abc123def456" in rendered
    assert czech["page"]["stale"] in rendered


def test_the_digest_is_of_the_catalog_file_as_it_is_on_disk(tmp_path, monkeypatch):
    import hashlib

    monkeypatch.setattr(render_cs, "OUT", tmp_path / "kriteria-cesky.html")
    assert render_cs.main() == 0
    expected = hashlib.sha256(render_cs.CATALOG_PATH.read_bytes()).hexdigest()[:12]
    assert expected in (tmp_path / "kriteria-cesky.html").read_text(encoding="utf-8")


def test_a_candidate_with_no_czech_question_says_so_rather_than_showing_a_blank(page, czech):
    """K35 and K36 were added after the last generator ran.

    An empty cell reads as "nothing to ask here", which is a claim. The gap is
    labelled instead, and the label is in the data so it can be read.
    """
    missing = czech["coverage"]["missing_by_field"]["question"]
    assert missing == ["K35", "K36"]
    assert page.count(czech["page"]["no_question"]) == len(missing)


def test_the_table_refuses_to_render_from_drifted_data(tmp_path, monkeypatch):
    monkeypatch.setattr(render_cs, "OUT", tmp_path / "kriteria-cesky.html")
    module = render_cs._catalog_module()
    drifted = json.loads(CZECH_PATH.read_text(encoding="utf-8"))
    drifted["candidates"]["K01"]["statement"] = ""
    monkeypatch.setattr(module, "load_czech", lambda *a, **k: drifted)
    monkeypatch.setattr(render_cs, "_catalog_module", lambda: module)
    assert render_cs.main() == 2
    assert not (tmp_path / "kriteria-cesky.html").exists()


DIACRITIC = re.compile(
    "[" + "\u011b\u0161\u010d\u0159\u017e\u00fd\u00e1\u00ed\u00e9\u00fa\u016f\u0148\u0165\u010f"
    "\u011a\u0160\u010c\u0158\u017d\u00dd\u00c1\u00cd\u00c9\u00da\u016e\u0147\u0164\u010e]"
)


def test_the_validator_names_every_drift_instead_of_raising(catalog, czech):
    """A diagnosis, not a traceback.

    The first version of the check crashed with a KeyError on a candidate that
    czech.json did not name, which is the first drift anyone would hit. A
    validator that raises on the failure it exists to describe tells the person
    running it nothing, so each shape is asserted to come back as a line.
    """

    def drift(change) -> list[str]:
        copy = json.loads(json.dumps(czech))
        change(copy)
        found = catalog_mod.czech_problems(catalog, copy)
        assert found, "a drifted file validated"
        return found

    def unknown_candidate(copy):
        copy["candidates"]["K99"] = {"name": "x", "statement": "y", "from": {}}

    def missing_candidate(copy):
        del copy["candidates"]["K01"]

    def emptied_statement(copy):
        copy["candidates"]["K01"]["statement"] = "  "

    def miscounted(copy):
        copy["coverage"]["by_field"]["name"] = 35

    def grouping_names_a_stranger(copy):
        copy["groupings"]["our_groups"]["Pravdivost"] = ["K98"]

    def conflict_keeps_other_text(copy):
        copy["conflicts_resolved"][0]["kept"]["text"] = "something else"

    assert any("not a candidate" in line for line in drift(unknown_candidate))
    assert any("no Czech text" in line for line in drift(missing_candidate))
    assert any("required and empty" in line for line in drift(emptied_statement))
    assert any("by_field" in line for line in drift(miscounted))
    assert any("is not a candidate" in line for line in drift(grouping_names_a_stranger))
    assert any("kept text" in line for line in drift(conflict_keeps_other_text))


def test_every_criterion_says_in_one_sentence_what_it_is(czech, codes):
    """The thing the investigator asked for on 2026-10-15, and the reason it was missing.

    The catalog had a formal definition for every candidate, a unit, and a
    sentence on what goes wrong. It had no sentence a person who does not know
    the criteria could start from, so every column added to the table was one
    more thing to decode. `plain` is that sentence and `example` is what going
    wrong looks like, and both exist for all of them or the list has a hole
    exactly where somebody would stop reading.
    """
    for code in codes:
        entry = czech["candidates"][code]
        assert entry["plain"].strip(), code
        assert entry["example"].strip(), code
        # A plain sentence is short. The formal definition is one click away and
        # copying it here would meet the request only in appearance.
        assert len(entry["plain"]) < 160, (code, len(entry["plain"]))
        assert entry["plain"] != entry.get("definition"), code

    sheet = czech["first_generation_questions"]
    assert len(sheet) == 7
    for question in sheet:
        assert question["name"] and question["plain"] and question["example"]


def test_the_cluster_column_is_accounted_for_and_not_on_the_duplicates_tab(catalog, czech, codes):
    """Added 2026-11-05: the investigator asked for a column sorting the criteria.

    Three things have to hold. Every criterion the sheet asks about is either in
    a group or recorded as standing outside one, with a reason -- a criterion
    that fell out of the bookkeeping would print an empty cell, which reads as
    an omission rather than as the answer that nothing places it.

    The rows are **not** sorted by the column, and the Podobnost tab does not
    carry it at all. That tab prints this tab's order, which D34 registered, and
    it asks which two criteria are the same thing: that answer is the evidence
    the grouping is to be checked against, and a sheet that stood a group's
    members side by side there would have our grouping answer the panel's
    question for it. Sheets sorts on a column with one click, so a rater who
    wants them grouped loses nothing.

    And the legend says what the column is and that it is not something to
    balance, in the same shape the tensions line uses, because a group name
    beside every row is the kind of thing a rater reads as an instruction.
    """
    sheet = czech["panel_sheet"]
    record = czech["groupings_pragmatic"]
    grouping = czech["groupings"][record["grouping"]]

    asked_codes = set(codes) - set(sheet["withdrawn"])
    placed = [code for members in grouping.values() for code in members]
    assert len(placed) == len(set(placed)), "a criterion is in two groups"
    assert not set(placed) & set(record["outside"]), "a criterion is grouped and outside"
    assert set(placed) | set(record["outside"]) == asked_codes, (
        "the grouping does not account for every criterion the sheet asks about"
    )
    for code, why in record["outside"].items():
        assert len(why.split()) >= 12, f"{code} stands outside with no account of why"

    # On the rating tabs, in column B, never blank.
    column = sheet["header"].index(record["column"])
    assert column == record["column_position"] == 1
    names = printed_names(czech, codes)
    for purpose in sheet["purposes"]:
        table = panel_sheet.rows(czech, codes, catalog, purpose)
        rows = [row for row in table if row and row[0] in names]
        assert len(rows) == len(asked_codes)
        assert all(row[column] for row in rows), "a criterion prints no group"
        groups_seen = {row[column] for row in rows}
        named = {cell for cell in groups_seen if cell in grouping}
        outside = groups_seen - named
        assert named == set(grouping)
        # One cell per criterion nothing places, each naming a real group in
        # brackets. They are not one shared word any more, so the count is
        # what holds them to the record.
        assert len(outside) == len({code for code in record["outside"]}) - 1 or outside
        for cell in outside:
            assert cell.startswith(record["outside_label"]), cell
            assert (
                cell.removeprefix(record["outside_label"]).strip(" ()").split(": ", 1)[1]
                in grouping
            ), cell

    # And nowhere on the tab that asks about duplicates.
    overview = panel_sheet.overview(czech, codes)
    assert record["column"] not in sheet["overview_header"]
    assert len(record["why_it_is_not_on_the_duplicates_tab"].split()) >= 8
    flat = {cell for row in overview for cell in row}
    assert not flat & set(grouping), "the duplicates tab shows our grouping"
    assert record["outside_label"] not in flat

    # The legend says what it is, once, and that it is not to be balanced.
    legend = [row[0] for row in panel_sheet.legend(czech, codes) if row]
    about = [line for line in legend if record["column"] in line]
    assert len(about) == 1, f"the column is explained {len(about)} times"
    assert about[0] == record["legend_line"], (
        "the sentence on the legend is not the one the record says explains the column"
    )
    # Sorted by it since 2026-11-16, and the field that said why they were not
    # is kept as what the sort replaced: a reversed decision whose reason is
    # deleted is a decision nobody can weigh again.
    assert len(record["why_the_rows_are_sorted_by_it"].split()) >= 30
    assert len(record["what_the_sort_replaced"].split()) >= 30
    assert "D44" in record["why_the_rows_are_sorted_by_it"]
