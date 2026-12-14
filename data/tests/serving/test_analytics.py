import pytest

from pharmamatch_data.serving.analytics import csv_value


@pytest.mark.parametrize("text", ["=SUM(1,2)", " \t -1+cmd", "@formula", "＋1", "+2", "\n=0"])
def test_escape(text):
    assert csv_value(text) == "'" + text


def test_type_preservation():
    assert csv_value(-1) == -1
    assert csv_value("abc") == "abc"
