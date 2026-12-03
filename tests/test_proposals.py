from producer import proposals

FILLED = """# Channel proposal: test

## Niche and language
Science shorts, English.

## Channels grown from zero
Three cards.

## Format and how we make it
45 s vertical.

## Path to monetization
YPP in 4 months.

## Legal check
All generated, labelled.

## Risks and how we differ
Crowded niche.

## Cost
0 EUR.
"""


def test_seven_parts_of_the_spec() -> None:
    ids = [p.id for p in proposals.load_parts()]
    assert ids == ["niche", "examples", "format", "monetization", "legal", "risks", "cost"]


def test_template_has_every_part() -> None:
    page = proposals.TEMPLATE.read_text(encoding="utf-8")
    assert proposals.missing(page) == []


def test_full_page_misses_nothing() -> None:
    assert proposals.missing(FILLED) == []


def test_missing_part_is_named() -> None:
    page = FILLED.replace("## Legal check\nAll generated, labelled.\n\n", "")
    assert proposals.missing(page) == ["legal"]


def test_empty_part_counts_as_missing() -> None:
    page = FILLED.replace("0 EUR.\n", "")
    assert proposals.missing(page) == ["cost"]


def test_heading_case_and_spaces_are_ignored() -> None:
    page = FILLED.replace("## Cost", "##   COST  ")
    assert proposals.missing(page) == []
