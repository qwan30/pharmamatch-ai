import pytest

from evaluation.scripts.public_layouts import checked, select_pairs, validate_url


def test_only_pinned_https_hosts_and_verified_bytes_are_accepted():
    validate_url("https://us.aws.cdn.hf.co/asset")
    for url in (
        "http://huggingface.co/",
        "https://huggingface.co.example/",
        "https://user@huggingface.co/",
        "https://huggingface.co:8443/",
    ):
        with pytest.raises(ValueError):
            validate_url(url)
    with pytest.raises(ValueError):
        checked(b"changed", "0" * 64)


def test_cannot_count_duplicate_or_unpaired_layouts():
    with pytest.raises(ValueError):
        select_pairs([])
    row = {
        "doc_type": "quote",
        "version": "clean",
        "template_id": "vt-t001",
        "file_name": "vt-001-clean.jpg",
        "layout_signature": "a",
    }
    with pytest.raises(ValueError):
        select_pairs([row] * 60)
    with pytest.raises(ValueError):
        select_pairs([dict(row, file_name="../../x.jpg")])
