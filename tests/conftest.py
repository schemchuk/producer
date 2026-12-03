from datetime import date

import pytest

from producer import learning

PAST_MONTH = learning.Period(date(2026, 10, 1), date(2026, 11, 1))


@pytest.fixture(autouse=True)
def _learning_month_is_over(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> None:
    """Tests see a learning month that already ended, unless marked `real_learning_month`.

    Tests of the month itself pass a `Period` explicitly or read the real file.
    """
    if request.node.get_closest_marker("real_learning_month") is None:
        monkeypatch.setattr(learning, "load", lambda path=learning.PERIOD_FILE: PAST_MONTH)
