import pytest

from crawlrover.pipelines.metrics import score


def test_score():
    result = score([True, True, True, False], [True, True, False, True])
    assert result.precision == pytest.approx(2 / 3)
    assert result.recall == pytest.approx(2 / 3)
    assert result.f1 == pytest.approx(2 / 3)


def test_no_positives():
    assert score([False], [False]).f1 == 0


def test_length_mismatch():
    with pytest.raises(ValueError):
        score([True], [])
