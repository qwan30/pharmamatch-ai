from pathlib import Path

import pytest


def test_digest_failure_before_opening_any_database(tmp_path):
    from scripts.data.restore import materialize

    class Untrusted:
        def read(self, name, release):
            return b"changed"

    manifest = {"release_id": "id", "files": {"warehouse.duckdb": "a" * 64}}
    with pytest.raises(ValueError, match="digest"):
        materialize(Untrusted(), manifest, tmp_path)
    assert not list(Path(tmp_path).iterdir())


@pytest.mark.parametrize("name", ["../file", "a/../b", "D:/a", "/absolute", "nested\\file"])
def test_reject_unsafe_recovery_location(tmp_path, name):
    from scripts.data.restore import materialize

    with pytest.raises(ValueError):
        materialize(None, {"release_id": "id", "files": {name: "a" * 64}}, tmp_path)
