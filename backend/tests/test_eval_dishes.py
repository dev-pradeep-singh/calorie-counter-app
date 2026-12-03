"""Keeps scripts/eval_dishes.csv loadable, so a bad edit fails here and not mid-run."""

import pytest

from scripts.eval_indian_food import load_dishes


def test_dishes_csv_is_valid():
    dishes = load_dishes()
    assert len(dishes) >= 30


@pytest.mark.parametrize(
    "row, message",
    [
        ("poha,ek plate poha,abc,,estimate,", "line 2"),
        ("poha,ek plate poha,270,,guess,", "source must be"),
        ("poha,ek plate poha,0,,estimate,", "positive"),
        ("poha,ek plate poha,270,,estimate,\npoha,again,270,,estimate,", "duplicate"),
    ],
)
def test_bad_rows_are_rejected(tmp_path, row, message):
    path = tmp_path / "dishes.csv"
    path.write_text("key,description,ref_kcal,grams,source,notes\n" + row + "\n")
    with pytest.raises(ValueError, match=message):
        load_dishes(path)


def test_grams_and_verified(tmp_path):
    path = tmp_path / "dishes.csv"
    path.write_text("key,description,ref_kcal,grams,source,notes\nmaggi,1 packet Maggi,310,70,Label,pack\n")
    [d] = load_dishes(path)
    assert d.grams == 70 and d.source == "label" and d.verified
