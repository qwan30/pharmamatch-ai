import pytest

from datasets.generator.groups import AXES, components, independent_counts


def sample(i, split="train", **overrides):
    return {
        **{axis: f"{axis}-{i}" for axis in AXES},
        "row_id": f"r{i}",
        "split": split,
        **overrides,
    }


@pytest.mark.parametrize("axis", AXES)
def test_single_shared_axis_blocks(axis):
    a = sample(0)
    b = sample(1, "test", **{axis: a[axis]})
    with pytest.raises(ValueError, match="overlap"):
        components([a, b])
    b[axis] = None
    with pytest.raises(ValueError, match="missing"):
        components([a, b])


def test_duplicate_row_and_split_tamper():
    with pytest.raises(ValueError, match="duplicate"):
        components([sample(0), sample(0)])
    with pytest.raises(ValueError, match="split"):
        components([sample(1, "oops")])


def test_abstentions_do_not_break_bridges():
    rows = [sample(i, "test") for i in range(598)]
    decisions = {r["row_id"]: False for r in rows}
    rows.append(
        sample(
            598,
            "test",
            product_family_id=rows[0]["product_family_id"],
            layout_template_id=rows[1]["layout_template_id"],
        )
    )
    assert independent_counts(rows, decisions) == (597, 0)
    decisions.update(r0=True, r1=True)
    assert independent_counts(rows[::-1], decisions) == (597, 1)
    assert components(rows[::-1]) == components(rows)
    with pytest.raises(ValueError):
        independent_counts(rows, {"unlisted": True})
