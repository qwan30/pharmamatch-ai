import csv
import hashlib
import io
from collections import defaultdict
from collections.abc import Callable


def parse_text_row(description: str, supplier_code: str | None) -> dict:
    from pharmamatch.parsers.spreadsheet import parse_csv

    stream = io.StringIO(newline="")
    csv.writer(stream).writerows(
        (("Description", "Supplier SKU"), (description, supplier_code))
    )
    data = stream.getvalue().encode()
    _, _, rows, _, _, _, _ = parse_csv(
        data=data,
        artifact_sha256=hashlib.sha256(data).hexdigest(),
        filename="comparison-quote.csv",
        delimiter=",",
    )
    return rows[0].to_ir_dict() if len(rows) == 1 else {}


def verified_code_index(
    mappings: list[dict], normalize: Callable[[str | None], str]
) -> dict[tuple[str, str], str]:
    codes = defaultdict(list)
    for row in mappings:
        code = normalize(row["supplier_code"])
        if row["active"] is True and row["verified"] is True and code:
            codes[row["supplier_id"], code].append(row["sku_id"])
    return {key: skus[0] for key, skus in codes.items() if len(skus) == 1}
