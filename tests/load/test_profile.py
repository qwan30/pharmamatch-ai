import pytest

from scripts.load.profile import schedule


def test_full_profile_preserves_warmup_ramp_and_soak():
    stages = schedule("full")
    assert [s["vus"] for s in stages] == [1, 5, 20, 20, 25, 20]
    assert [s["duration"] for s in stages] == [120, 60, 60, 600, 60, 1800]
    assert [s["name"] for s in stages][-3:] == ["steady", "stress", "soak"]
    assert sum(s["duration"] for s in schedule("check")) <= 90
    with pytest.raises(ValueError):
        schedule("unknown")
