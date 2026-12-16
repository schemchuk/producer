from datetime import date
from pathlib import Path
from typing import Any

import pytest

from producer import config, patterns, value

SETTINGS = patterns.Settings(
    formats=(
        patterns.Format("cozy", "затишні", "village|cozy"),
        patterns.Format("facts", "факти", r"\bfacts?\b"),
        patterns.Format("clips", "чужі кліпи", "movie scenes", risk="law"),
    ),
    min_channels=2,
    top=3,
)
PRICES = value.Prices(
    long={"default": 1.0, "US": 5.0, "IN": 0.15},
    shorts={"default": 0.05, "US": 0.33, "IN": 0.009},
    niche={},
)


def _card(shows: str, views: float, age: int = 100, made: str = "Shorts") -> dict[str, Any]:
    return {"shows": shows, "made": made, "rule": {"age_days": age}, "tools": ["3D animation"],
            "numbers": {"views_per_day": {"value": views}}}  # fmt: skip


CARDS = [
    _card("Cozy village cooking", 200_000),
    _card("A village at dawn", 100_000, made="long videos"),
    _card("Space facts", 50_000),
    _card("Edited movie scenes", 9_000_000),
    _card("Movie scenes again", 9_000_000),
]


def test_formats_rank_by_median_views() -> None:
    found = patterns.stats(CARDS, SETTINGS, PRICES)
    cozy = next(s for s in found if s.id == "cozy")
    assert (cozy.channels, cozy.views_per_day, cozy.shorts) == (2, 150_000, 1)
    assert [s.id for s in patterns.ranked(found, SETTINGS)] == ["cozy"]  # facts: 1 channel


def test_a_format_against_the_law_is_never_ranked() -> None:
    found = patterns.stats(CARDS, SETTINGS, PRICES)
    assert found[0].id == "clips" and "clips" not in {
        s.id for s in patterns.ranked(found, SETTINGS)
    }
    text = "\n".join(patterns.lines(found, SETTINGS, len(CARDS), {}))
    assert "чужі кліпи" not in text and "затишні: 2 каналів, ≈ $55 на день (150 тис." in text


def test_the_log_keeps_each_run_and_names_the_move(tmp_path: Path) -> None:
    cfg = config.Config(data=tmp_path, projects=())
    found = patterns.stats(CARDS[:1], SETTINGS, PRICES)
    assert patterns.record(cfg, found, 1, date(2026, 12, 7)) == {}
    before = patterns.record(cfg, patterns.stats(CARDS, SETTINGS, PRICES), 5, date(2026, 12, 14))
    lines = patterns.lines(patterns.stats(CARDS, SETTINGS, PRICES), SETTINGS, 5, before)
    assert "(каналів було 1)" in "\n".join(lines)
    assert [w["date"] for w in patterns.read_log(cfg)] == ["2026-12-07", "2026-12-14"]


def test_no_cards_says_so() -> None:
    assert patterns.lines([], SETTINGS, 0, {}) == ["Ринок: ще нема жодної картки каналу."]


def test_the_live_formats_file_reads() -> None:
    settings = patterns.load()
    assert settings.formats and any(f.risk == "law" for f in settings.formats)


def test_a_bad_regex_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "f.yaml"
    path.write_text("formats:\n  - {id: x, name: x, match: '('}\n")
    with pytest.raises(patterns.PatternsError):
        patterns.load(path)


def test_lessons_may_change_the_formats() -> None:
    from producer import learn

    assert learn.allowed("market/formats.yaml", learn.load_settings())


def test_moved_when_the_top_changes(tmp_path: Path) -> None:
    found = patterns.stats(CARDS, SETTINGS, PRICES)
    assert patterns.moved(found, SETTINGS, {})
    cfg = config.Config(data=tmp_path, projects=())
    patterns.record(cfg, found, 5, date(2026, 12, 14))
    assert not patterns.moved(found, SETTINGS, patterns.read_log(cfg)[-1])


def test_cards_no_format_catches_are_counted_and_named(tmp_path: Path) -> None:
    cards = [*CARDS, _card("Bird nests", 80_000), _card("Moral tales", 120_000)]
    loose = patterns.unmatched(cards, SETTINGS)
    assert [c["shows"] for c in loose] == ["Bird nests", "Moral tales"]
    text = "\n".join(
        patterns.lines(patterns.stats(cards, SETTINGS, PRICES), SETTINGS, 7, {}, loose)
    )
    assert "Без формату: 2 з 7 каналів, 100 тис. переглядів на день" in text
    cfg = config.Config(data=tmp_path, projects=())
    patterns.record(cfg, [], 7, date(2026, 12, 14), len(loose))
    assert patterns.read_log(cfg)[-1]["unmatched"] == 2


def test_every_card_caught_says_nothing_of_loose_ones() -> None:
    loose = patterns.unmatched(CARDS, SETTINGS)
    assert loose == []
    text = "\n".join(
        patterns.lines(patterns.stats(CARDS, SETTINGS, PRICES), SETTINGS, 5, {}, loose)
    )
    assert "Без формату" not in text


@pytest.mark.parametrize(
    ("shows", "fmt"),
    [
        ("Hindi family drama about a mother-in-law and kindness repaid", "moral-drama"),
        ("Emotional Islamic moral tales about divine help", "faith"),
        ("Science what-if Shorts that zoom out to cosmic scale", "science"),
        ("Animated journeys inside the human body", "science"),
        ("Close-up nature clips of birds building nests", "animals"),
        ("Relaxing piano music for deep sleep", "relax-music"),
    ],
)
def test_the_live_formats_catch_the_clusters_the_scan_found(shows: str, fmt: str) -> None:
    settings = patterns.load()
    assert fmt in {s.id for s in patterns.stats([_card(shows, 1)], settings)}


@pytest.mark.parametrize(
    ("shows", "fmt"),
    [
        ("Workspace tips for offices", "science"),
        ("Animated what-if crossovers of anime heroes", "science"),
        ("Atmospheric ambient scenes of an old village in winter", "relax-music"),
        ("Relaxing stories of village cooking on rainy days", "relax-music"),
    ],
)
def test_the_live_formats_do_not_mix_neighbours(shows: str, fmt: str) -> None:
    found = patterns.stats([_card(shows, 1, made="long videos")], patterns.load())
    assert fmt not in {s.id for s in found}


def test_a_format_names_its_tools_whatever_the_studio_has() -> None:
    text = "\n".join(patterns.lines(patterns.stats(CARDS, SETTINGS, PRICES), SETTINGS, 5, {}))
    assert "Роблять: 3d animation." in text


@pytest.mark.parametrize(
    ("made", "kind"),
    [
        ("Vertical Shorts under a minute, posted daily.", "shorts"),
        ("Very short Shorts, only seconds long, AI-generated.", "shorts"),
        ("Short story clips of a couple of minutes, in Hindi.", "unclear"),
        ("Short explainers of two to three minutes with emoji titles.", "unclear"),
        ("Regularly uploaded long‑form narrative videos with twists.", "long"),
        ("Long videos of roughly twenty to thirty minutes.", "long"),
        ("A long video of about a dozen minutes, in 3D animation.", "long"),
        ("Daily Shorts released as parts, then collected into long compilations.", "unclear"),
    ],
)
def test_the_live_file_tells_shorts_from_long_videos(made: str, kind: str) -> None:
    assert patterns.length({"made": made}, patterns.load()) == kind


LENGTHS = [
    _card("Cozy village tales", 400_000, made="Vertical Shorts under a minute"),
    _card("Cozy village tales", 300_000, made="Vertical Shorts under a minute"),
    _card("Cozy village tales", 20_000, made="Long videos of twenty minutes"),
    _card("Village stories", 50_000, made="Short story clips of a few minutes"),
    _card("Space facts", 90_000, made="Long-form videos"),
    _card("Space facts", 70_000, made="Long-form videos"),
]


def test_a_format_counts_shorts_and_long_videos_apart() -> None:
    found = patterns.stats(LENGTHS, SETTINGS, PRICES)
    cozy = next(s for s in found if s.id == "cozy")
    assert (cozy.channels, cozy.shorts, cozy.long, cozy.long_views_per_day) == (4, 2, 1, 20_000)
    facts = next(s for s in found if s.id == "facts")
    assert (facts.shorts, facts.long, facts.long_views_per_day) == (0, 2, 80_000)


def test_the_summary_names_the_split_and_the_best_long_format() -> None:
    found = patterns.stats(LENGTHS, SETTINGS, PRICES)
    text = "\n".join(patterns.lines(found, SETTINGS, len(LENGTHS), {}))
    assert "затишні: 4 каналів, ≈ $18 на день (175 тис. переглядів)" in text
    assert "Shorts: 2, довгі: 1 (20 тис. на день)." in text
    assert "Найкраще в довгих відео (перегляд Shorts коштує в 10-30 разів менше): факти: 2" in text
    assert "факти: 2 каналів, ≈ $80 на день (80 тис. переглядів)." in text
    assert text.index("факти: 2 каналів, ≈") < text.index("затишні: 4")  # fewer views, more money


def test_no_best_long_format_without_enough_long_channels() -> None:
    found = patterns.stats(CARDS, SETTINGS, PRICES)  # one long channel only
    assert patterns.best_long(found, SETTINGS) is None
    text = "\n".join(patterns.lines(found, SETTINGS, len(CARDS), {}))
    assert "Найкраще в довгих" not in text
    assert "Shorts: 1, довгі: 1 (100 тис. на день)." in text


def test_the_log_keeps_the_long_videos(tmp_path: Path) -> None:
    cfg = config.Config(data=tmp_path, projects=())
    patterns.record(cfg, patterns.stats(LENGTHS, SETTINGS, PRICES), 6, date(2026, 12, 15))
    facts = next(f for f in patterns.read_log(cfg)[-1]["formats"] if f["id"] == "facts")
    assert (facts["long"], facts["long_views_per_day"]) == (2, 80_000)


def test_a_bad_length_regex_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "f.yaml"
    path.write_text("formats: []\nlength: {shorts: '('}\n")
    with pytest.raises(patterns.PatternsError):
        patterns.load(path)


def _priced(shows: str, views: float, country: str | None, made: str) -> dict[str, Any]:
    card = _card(shows, views, made=made)
    card["channel"] = {"country": country} if country else {}
    return card


def test_fewer_views_that_pay_outrank_many_cheap_ones() -> None:
    """His word 2026-12-15: the audience has its price (T41)."""
    cards = [
        _priced("Cozy village", 900_000, "IN", "Vertical Shorts"),  # 8 USD a day
        _priced("Cozy village", 800_000, "IN", "Vertical Shorts"),
        _priced("Space facts", 30_000, "US", "Long-form videos"),  # 150 USD a day
        _priced("Space facts", 20_000, "US", "Long-form videos"),
    ]
    found = patterns.ranked(patterns.stats(cards, SETTINGS, PRICES), SETTINGS)
    assert [s.id for s in found] == ["facts", "cozy"]
    facts, cozy = found
    assert (facts.value_per_day, cozy.cheap, facts.cheap) == (125.0, 2, 0)
    assert cozy.views_per_day > facts.views_per_day


def test_the_niche_prices_a_format() -> None:
    prices = value.Prices(PRICES.long, PRICES.shorts, {"cozy": 0.15})
    card = _priced("Cozy village", 100_000, "US", "Long-form videos")
    assert value.per_day(card, "long", prices, "cozy") == pytest.approx(75.0)
    assert value.per_day(card, "long", prices, "facts") == pytest.approx(500.0)
    assert value.per_day(card, "unclear", prices) == pytest.approx(33.0)  # priced as Shorts


def test_the_summary_names_the_cheap_audience() -> None:
    cards = [_priced("a", 1, "IN", "Shorts"), _priced("b", 1, "IN", "Shorts"),
             _priced("c", 1, "US", "Shorts"), _priced("d", 1, None, "Shorts")]  # fmt: skip
    line = patterns.audience(cards, PRICES)
    assert line is not None and line.startswith("• Дешева аудиторія: 2 з 4 каналів")
    assert "(IN)" in line
    assert patterns.audience(cards[2:], PRICES) is None


def test_the_live_value_file_reads_and_prices_every_format() -> None:
    prices = value.load()
    assert prices.rpm("US", "long") > prices.rpm("DE", "shorts") > prices.rpm("IN", "shorts")
    assert prices.rpm("XX", "long") == prices.long["default"]
    for f in patterns.load().formats:
        assert f.id in prices.niche, f"value.yaml has no niche price for {f.id}"
    assert prices.factor("kids") < 0.5 < prices.factor("science")


def test_a_bad_value_file_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "v.yaml"
    path.write_text("long: {US: 5}\nshorts: {default: 0.05}\nniche: {}\n")  # no default
    with pytest.raises(value.ValueFileError):
        value.load(path)
    path.write_text("long: {default: -1}\nshorts: {default: 0.05}\nniche: {}\n")
    with pytest.raises(value.ValueFileError):
        value.load(path)


def _told(shows: str, own: str | None = None, language: str | None = None) -> dict[str, Any]:
    card = _priced(shows, 100_000, own, "Long-form videos")
    if language:
        card["channel"]["language"] = language
    return card


def test_a_card_without_a_country_is_priced_by_the_audience_it_names() -> None:
    """T42: a Hindi channel with no country is not priced as a world mix."""
    prices = value.load()
    hindi = _told("Cartoon stories for Hindi-speaking families")
    assert value.country(hindi) is None and value.country(hindi, prices) == "IN"
    assert value.per_day(hindi, "long", prices) == pytest.approx(15.0)  # was 100 as the world
    assert value.country(_told("Hindi stories", own="US"), prices) == "US"  # its own wins
    assert value.country(_told("Space facts"), prices) is None  # nothing named: world mix
    assert value.country(_told("Space facts", language="en-IN"), prices) == "IN"


def test_a_topic_word_is_not_an_audience() -> None:
    prices = value.load()
    for shows in ("Japanese food made at home", "German shepherd puppies", "Korean skincare"):
        assert prices.guess(_told(shows)) is None, shows
    assert prices.guess(_told("Space facts for Japanese-speaking viewers")) == "JP"
    assert prices.guess(_told("Legends for Ukrainian viewers")) == "UA"


def test_several_named_countries_take_the_dearest() -> None:
    prices = value.load()
    card = _told("Drama clips for a Hindi and Urdu-speaking audience")
    assert prices.guess(card) == "IN"  # IN 0.15 > PK 0.1
    assert prices.guess(_told("Nepali songs for a Hindi audience")) == "IN"


def test_the_summary_names_the_guessed_countries() -> None:
    prices = value.load()
    cards = [_told("Hindi cartoon stories"), _told("Space facts"), _told("Facts", own="US"),
             _told("Facts", own="IN")]  # fmt: skip
    line = patterns.audience(cards, prices)
    assert line is not None and line.startswith("• Дешева аудиторія: 2 з 4 каналів")
    assert "з мови аудиторії в картці: 1; невідома, ціна як для світу: 1." in line
    found = patterns.stats(cards[:2], SETTINGS, prices)
    assert next(s for s in found if s.id == "facts").cheap == 0
    assert (
        patterns.stats(
            [cards[0]],
            patterns.Settings((patterns.Format("cartoon", "c", "cartoon"),), 1, 1),
            prices,
        )[0].cheap
        == 1
    )


def test_a_bad_audience_regex_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "v.yaml"
    path.write_text("long: {default: 1}\nshorts: {default: 0.05}\nniche: {}\n"
                    "audience: {IN: '(hindi'}\n")  # fmt: skip
    with pytest.raises(value.ValueFileError):
        value.load(path)


def test_lessons_may_change_the_prices() -> None:
    from producer import learn

    assert learn.allowed("market/value.yaml", learn.load_settings())
