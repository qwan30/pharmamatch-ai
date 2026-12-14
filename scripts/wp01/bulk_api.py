import base64
import csv
import io
import json
import time
import uuid
import zipfile
from datetime import UTC, datetime
from xml.sax.saxutils import escape

from api_test import A, B, request
from local import ROOT

OUT = ROOT / "artifacts/wp02"
COLUMNS = [
    "skuCode",
    "brand",
    "genericName",
    "familyCode",
    "manufacturerCode",
    "dosageForm",
    "route",
    "releaseType",
    "provenance",
    "status",
    "components",
    "pack",
    "identifiers",
]


def cells(sku):
    return [
        json.dumps(sku[key]) if key in COLUMNS[-3:] else sku.get(key, "")
        for key in COLUMNS
    ]


def spreadsheet(data):
    sheet = io.BytesIO()
    with zipfile.ZipFile(sheet, "w", zipfile.ZIP_DEFLATED) as archive:
        ns = "http://schemas.openxmlformats.org"
        rels = f"{ns}/officeDocument/2006/relationships"
        main = f"{ns}/spreadsheetml/2006/main"
        content = "application/vnd.openxmlformats-officedocument.spreadsheetml"
        archive.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{ns}/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{content}.sheet.main+xml"/>'
            f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{content}.worksheet+xml"/></Types>',
        )
        for path, kind, target in [
            ("_rels/.rels", "officeDocument", "xl/workbook.xml"),
            ("xl/_rels/workbook.xml.rels", "worksheet", "worksheets/sheet1.xml"),
        ]:
            archive.writestr(
                path,
                f'<Relationships xmlns="{ns}/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="{rels}/{kind}" Target="{target}"/></Relationships>',
            )
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{rels}"><sheets>'
            '<sheet name="Catalog" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        rows = []
        for number, fields in enumerate(data, 1):
            row = "".join(
                f'<c r="{chr(65 + col)}{number}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
                for col, value in enumerate(fields)
            )
            rows.append(f'<row r="{number}">{row}</row>')
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main}"><sheetData>{"".join(rows)}</sheetData></worksheet>',
        )
    return sheet.getvalue()


def exercise(sku, admin, buyer, suffix):
    OUT.mkdir(parents=True, exist_ok=True)
    # Catalog search includes trigram matches against earlier synthetic brands.
    prefix = f"I{suffix.upper()}{uuid.uuid4().hex[:16].upper()}"

    def product(index, **values):
        code = f"{prefix}-{index}"
        return {
            **sku,
            "skuCode": code,
            "brand": f"Synthetic {code}",
            "identifiers": [{"kind": "INTERNAL_SKU", "value": code, "verified": True}],
            **values,
        }

    def preview(ext, content):
        payload = {
            "filename": f"synthetic.{ext}",
            "mappingVersion": "v1",
            "contentBase64": base64.b64encode(content).decode(),
        }
        created = request(admin, "POST", "/catalog/imports", A, payload, status=201)[
            "data"
        ]
        assert created["status"] == "UPLOADED" and created["rows"] == []
        path = "/catalog/imports/" + created["id"]
        request(buyer, "GET", path, A, status=403)
        batch = request(admin, "POST", path + "/finalize", A, {}, created["version"])[
            "data"
        ]
        assert batch["status"] == "PREVIEW"
        return path, batch

    first = product(
        1,
        brand="=SUM(1,2)",
        provenance="@synthetic",
        identifiers=[{"kind": "GTIN", "value": prefix, "verified": True}],
    )
    second = product(2)
    invalid = product(3, route="UNKNOWN")
    duplicate = product(4)
    csv_data = io.StringIO(newline="")
    writer = csv.writer(csv_data)
    writer.writerow(COLUMNS)
    writer.writerows(
        cells(row) for row in (first, invalid, second, duplicate, duplicate, sku)
    )
    path, batch = preview("csv", csv_data.getvalue().encode())
    assert [row["status"] for row in batch["rows"]] == [
        "VALID",
        "INVALID",
        "VALID",
        "INVALID",
        "INVALID",
        "WARNING",
    ], batch["rows"]
    assert all(row["issues"] for row in batch["rows"] if row["status"] != "VALID")
    route, version = path + "/commit", batch["version"]
    request(admin, "POST", route, A, {"selectedRows": [2, 3]}, version, status=422)
    subset = {"selectedRows": [2, 4, 7], "chunkSize": 1}
    first_key = str(uuid.uuid4())
    interrupted = request(admin, "POST", route, A, subset, version, first_key)["data"]
    assert interrupted["status"] == "PARTIALLY_COMMITTED"
    assert (
        interrupted["summary"]["committed"] == 1
        and interrupted["summary"]["pending"] == 2
    )
    assert request(admin, "GET", path, A)["data"] == interrupted
    assert (
        request(admin, "POST", route, A, subset, version, first_key)["data"]
        == interrupted
    )
    request(admin, "POST", route, A, subset, version, status=409)
    request(
        admin,
        "POST",
        route,
        A,
        {"selectedRows": [4]},
        interrupted["version"],
        status=409,
    )
    resume = {"selectedRows": [7, 4, 2], "chunkSize": 2}
    key = str(uuid.uuid4())
    done = request(admin, "POST", route, A, resume, interrupted["version"], key)["data"]
    assert (
        request(admin, "POST", route, A, resume, interrupted["version"], key)["data"]
        == done
    )
    assert done["status"] == "COMMITTED" and done["rows"][0] == interrupted["rows"][0]
    assert [row["outcome"] for row in done["rows"]] == [
        "COMMITTED",
        "EXCLUDED",
        "COMMITTED",
        "EXCLUDED",
        "EXCLUDED",
        "UNCHANGED",
    ]
    assert request(admin, "GET", path, A)["data"] == done
    file = spreadsheet(
        [
            COLUMNS,
            cells(product(5)),
            cells(invalid),
            cells({**sku, "identifiers": first["identifiers"]}),
            cells({**second, "brand": "Conflicting"}),
        ]
    )
    xlsx_path, xlsx = preview("xlsx", file)
    assert [r["status"] for r in xlsx["rows"]] == [
        "VALID",
        "INVALID",
        "INVALID",
        "INVALID",
    ]
    assert "IDENTIFIER_CONFLICT" in xlsx["rows"][-2]["issues"]
    assert "IDENTITY_CONFLICT" in xlsx["rows"][-1]["issues"]
    xlsx_done = request(
        admin, "POST", xlsx_path + "/commit", A, {"selectedRows": [2]}, xlsx["version"]
    )["data"]
    assert (
        xlsx_done["summary"]["committed"] == 1 and xlsx_done["summary"]["excluded"] == 3
    )
    (OUT / "at03-bulk-import-resume.log").write_text(
        json.dumps(
            {
                "preview": batch,
                "interrupted": interrupted,
                "resumed": done,
                "xlsx": xlsx_done,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        "AT-03 CSV/XLSX preview, invalid exclusions, stale & changed selection rejection, interrupt, replay, resume passed"
    )

    filters = {"status": "ACTIVE", "q": prefix}
    export = request(buyer, "POST", "/catalog/exports", A, filters, status=202)["data"]
    assert export["status"] == "QUEUED"
    export_path = "/catalog/exports/" + export["id"]
    request(admin, "GET", export_path, A, status=404)
    request(buyer, "GET", export_path, B, status=404)
    deadline = time.monotonic() + 10
    while export["status"] == "QUEUED" and time.monotonic() < deadline:
        export = request(buyer, "GET", export_path, A)["data"]
    assert export["status"] == "READY"
    assert datetime.fromisoformat(export["expiresAt"]) > datetime.now(UTC)
    rows = list(csv.DictReader(io.StringIO(export["csv"])))
    assert sorted(row["skuCode"] for row in rows) == [
        f"{prefix}-{n}" for n in [1, 2, 5]
    ]
    target = next(row for row in rows if row["skuCode"] == first["skuCode"])
    assert target["brand"] == "'=SUM(1,2)" and target["provenance"] == "'@synthetic"
    assert target["version"] == "1" and target["revision"] == "1"
    (OUT / "catalog-export-formula-check.log").write_text(
        json.dumps(
            {
                "id": export["id"],
                "expiresAt": export["expiresAt"],
                "filters": filters,
                "rows": rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        "AT-35 catalog CSV formula escaping, version, filters, actor and tenant isolation, expiry passed"
    )
