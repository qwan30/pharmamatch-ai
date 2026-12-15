from __future__ import annotations

import io
import json
from pathlib import Path

import httpx
import pyarrow.parquet as pq
import pytest
from PIL import Image

from pharmamatch_data.acquisition.http_fetcher import (
    fetch_public_http,
    ingest_manual_export,
    store_real_artifact,
)
from pharmamatch_data.normalization.real_public import normalize_real_receipts
from pharmamatch_data.sources import authorize, load_registry


def test_real_mode_authorizes_public_sources_only_and_keeps_synthetic_locked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    synth_reg = load_registry()
    with pytest.raises(PermissionError):
        authorize(synth_reg["vn_dav_registration"], "fetch")

    monkeypatch.setenv("DP_SOURCE_MODE", "real")
    real_reg = load_registry()
    for src_id in ("vn_dav_registration", "vn_dav_tender", "vn_dav_changes", "vn_mcocr"):
        authorize(real_reg[src_id], "fetch")
        authorize(real_reg[src_id], "local_process")

    for blocked_id in ("vn_bhxh_procurement", "vn_hospital_docs"):
        with pytest.raises(PermissionError):
            authorize(real_reg[blocked_id], "fetch")


def test_http_fetcher_rejects_disallowed_hosts_redirects_403_and_captcha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DP_SOURCE_MODE", "real")
    src = load_registry()["vn_dav_registration"]

    with pytest.raises(PermissionError, match="allowlist"):
        fetch_public_http(src, url="https://untrusted.example/drugs")

    for status, body in (
        (302, b""),
        (401, b"Unauthorized"),
        (403, b"Forbidden"),
        (200, b"<html><div class='cf-turnstile'>Verify you are human</div></html>"),
    ):
        transport = httpx.MockTransport(
            lambda _req, st=status, b=body: httpx.Response(
                st, content=b, headers={"Content-Type": "text/html"}
            )
        )
        with pytest.raises(PermissionError):
            fetch_public_http(src, transport=transport, wait=pytest.fail)


def test_http_fetcher_and_normalizer_write_silver_parquet_for_dav_json_and_html(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("DP_SOURCE_MODE", "real")
    reg = load_registry()

    dav_reg_payload = json.dumps(
        {
            "data": [
                {
                    "soDangKy": "VD-32145-26",
                    "tenThuoc": "Paracetamol 500mg",
                    "hoatChat": "Paracetamol",
                    "nongDo": "500mg",
                    "dangBaoChe": "Viên nén",
                    "congTySx": "Dược Hậu Giang",
                    "nuocSx": "Việt Nam",
                    "quyCachDongGoi": "Hộp 10 vỉ x 10 viên",
                }
            ]
        },
        ensure_ascii=False,
    ).encode("utf-8")

    reg_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200, content=dav_reg_payload, headers={"Content-Type": "application/json"}
        )
    )
    payload, mime, fmt, url = fetch_public_http(reg["vn_dav_registration"], transport=reg_transport)
    receipt1 = store_real_artifact(
        reg["vn_dav_registration"],
        payload=payload,
        mime=mime,
        fmt=fmt,
        source_url=url,
        dest_dir=tmp_path,
    )

    tender_html = (
        b"<html><body><table>"
        b"<tr><th>soDangKy</th><th>tenThuoc</th><th>donGia</th><th>soLuong</th><th>congTyTrungThau</th></tr>"
        b"<tr><td>VD-32145-26</td><td>Paracetamol 500mg</td><td>95.000</td><td>200</td><td>Duoc Minh Tam</td></tr>"
        b"</table></body></html>"
    )
    tender_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, content=tender_html, headers={"Content-Type": "text/html"})
    )
    t_payload, t_mime, t_fmt, t_url = fetch_public_http(
        reg["vn_dav_tender"], transport=tender_transport
    )
    receipt2 = store_real_artifact(
        reg["vn_dav_tender"],
        payload=t_payload,
        mime=t_mime,
        fmt=t_fmt,
        source_url=t_url,
        dest_dir=tmp_path,
    )

    parquet_file = tmp_path / "silver" / "dav.parquet"
    summary = normalize_real_receipts(
        [receipt1, receipt2], store_dir=tmp_path, silver_out_path=parquet_file
    )
    assert summary["row_count"] == 2
    assert parquet_file.is_file()
    table = pq.read_table(parquet_file)
    assert table.num_rows == 2
    records = table.to_pylist()
    assert {r["kind"] for r in records} == {"registration", "award"}
    assert all(r["identity_status"] == "NEEDS_REVIEW" for r in records)
    award_row = next(r for r in records if r["kind"] == "award")
    assert str(award_row["unit_price"]) == "95000.000000"


def test_mcocr_manual_export_ingests_csv_and_images_and_blocks_formula_injection(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("DP_SOURCE_MODE", "real")
    mcocr_src = load_registry()["vn_mcocr"]

    export_dir = tmp_path / "mcocr_export"
    export_dir.mkdir()
    img_buf = io.BytesIO()
    Image.new("RGB", (64, 64), (255, 255, 255)).save(img_buf, format="PNG")
    (export_dir / "mcocr_001.png").write_bytes(img_buf.getvalue())
    (export_dir / "labels.csv").write_text(
        "img_id,seller,total_cost,anno_texts\nmcocr_001,Nha thuoc An Khang,125000,Paracetamol 500mg\n",
        encoding="utf-8",
    )

    store_dir = tmp_path / "store"
    receipts = ingest_manual_export(mcocr_src, export_dir=export_dir, dest_dir=store_dir)
    assert len(receipts) == 2
    out = normalize_real_receipts(
        receipts,
        store_dir=store_dir,
        silver_out_path=store_dir / "silver" / "vn_mcocr.parquet",
    )
    assert out["row_count"] == 1
    assert (store_dir / "silver" / "vn_mcocr.parquet").is_file()

    bad_dir = tmp_path / "mcocr_bad"
    bad_dir.mkdir()
    (bad_dir / "bad.csv").write_text("a,b\n1,=cmd()\n", encoding="utf-8")
    with pytest.raises(ValueError, match="formula"):
        ingest_manual_export(mcocr_src, export_dir=bad_dir, dest_dir=store_dir)
