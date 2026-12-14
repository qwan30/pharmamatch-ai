"""Opt-in, local-only robustness check against Hyperbots' CC BY 4.0 synthetic layouts."""

import hashlib
import json
import re
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "hyperbots-inc/synthetic-varied-templates"
REV = "a69449e18a4e6b542c810fa189ddca66885bb612"
CARD = "9367786fb789e1c2df8602aa5642a3c5d523538fb9395f54f6ee94dfe75058b4"
METADATA = "d9dbacc492c4897e1fd2bc4ace3b7eab10f361a4d4b4d443fb64c9b2c9fff0db"
BASE = f"https://huggingface.co/datasets/{SOURCE}"
CACHE = ROOT / "artifacts/wp11/public-layouts" / REV
KINDS = {"invoice", "quote", "purchase_order"}


def validate_url(url):
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname
        not in {"huggingface.co", "us.aws.cdn.hf.co", "cas-bridge.xethub.hf.co"}
        or parts.username is not None
        or parts.port not in (443, None)
    ):
        raise ValueError("Unexpected dataset endpoint")


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    validate_url(url)
    for attempt in range(3):
        try:
            with build_opener(Redirect()).open(url, timeout=25) as response:
                payload = response.read(2_000_001)
                if response.status != 200 or not 0 < len(payload) <= 2_000_000:
                    raise ValueError("Unexpected response size or status")
                return payload
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            wait = int(error.headers.get("Retry-After", 2 ** (attempt + 1)))
            if not 0 < wait <= 60:
                raise
            time.sleep(wait)


def checked(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Synthetic input checksum mismatch")
    return raw


def fetch(name, digest):
    path = CACHE / digest
    if path.is_file():
        return checked(path.read_bytes(), digest)
    raw = checked(download(f"{BASE}/resolve/{REV}/{name}"), digest)
    with path.open("xb") as stream:
        stream.write(raw)
    return raw


def select_pairs(records):
    pairs = {}
    for row in records:
        if row["doc_type"] not in KINDS:
            continue
        key = row["template_id"]
        version = row["version"]
        if (
            not re.fullmatch(r"vt-t[0-9]{3}", key)
            or version not in {"clean", "failure"}
            or row["file_name"] != f"vt-{key[-3:]}-{version}.jpg"
            or version in pairs.setdefault(key, {})
        ):
            raise ValueError("Invalid layout or repeated version")
        pairs[key][version] = row
    signatures = set()
    counts = Counter()
    for versions in pairs.values():
        if set(versions) != {"clean", "failure"}:
            raise ValueError("Missing paired version")
        clean, failure = versions["clean"], versions["failure"]
        if any(
            clean[k] != failure[k] for k in ("doc_type", "layout_signature", "failure")
        ):
            raise ValueError("Mismatched synthetic pair")
        counts[clean["doc_type"]] += 1
        signatures.add(clean["layout_signature"])
    if counts != {kind: 10 for kind in KINDS} or len(signatures) != 30:
        raise ValueError("Unexpected layout population")
    return [item for pair in pairs.values() for item in pair.values()]


def main():
    sys.path.insert(0, str(ROOT / "services/ai"))
    from pharmamatch.parsers.pdf_and_image import parse_image
    from pharmamatch.security.sandbox_scanner import scan_bytes_isolated

    CACHE.mkdir(exist_ok=True, parents=True)
    index = json.loads(
        download(
            f"https://huggingface.co/api/datasets/{SOURCE}/revision/{REV}?blobs=true"
        )
    )
    if index["sha"] != REV or index["cardData"]["license"] != "cc-by-4.0":
        raise ValueError("Unexpected revision or license")
    fetch("README.md", CARD)
    rows = select_pairs(
        [
            json.loads(line)
            for line in fetch("data/test/metadata.jsonl", METADATA).splitlines()
        ]
    )
    files = {f["rfilename"]: f for f in index["siblings"]}
    results = []
    for row in rows:
        name = row["file_name"]
        key = "data/test/" + name
        digest = files[key]["lfs"]["sha256"]
        if not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("Invalid LFS hash")
        raw = fetch(key, digest)
        scan = scan_bytes_isolated(data=raw, filename=name, declared_mime="image/jpeg")
        item = {
            "name": name,
            "sha256": digest,
            "layout": row["layout_signature"],
            "kind": row["doc_type"],
            "version": row["version"],
            "failure": row["failure"],
            "verdict": scan.verdict,
            "safe_abstention": False,
        }
        if scan.verdict == "CLEAN":
            _, pages, lines, _, issues, *_ = parse_image(
                data=raw, artifact_sha256=digest, filename=name
            )
            item["safe_abstention"] = (
                len(pages) == 1
                and pages[0].routing == "IMAGE_OCR"
                and not lines
                and any(
                    issue.code == "OCR_LOW_QUALITY" and issue.severity == "BLOCKING"
                    for issue in issues
                )
            )
        results.append(item)
        print(name, scan.verdict, item["safe_abstention"], flush=True)
    report = {
        "source": BASE,
        "revision": REV,
        "credit": "Hyperbots, Synthetic Varied-Template Documents",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "card_sha256": CARD,
        "metadata_sha256": METADATA,
        "created": datetime.now(UTC).isoformat(),
        "scope": "synthetic JPEG scanner and stub abstention only",
        "eligible_for_release": False,
        "independent_human_reviews_verified": 0,
        "safe_abstentions": sum(i["safe_abstention"] for i in results),
        "results": results,
    }
    output = CACHE.parent / (uuid4().hex + ".json")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output)
    return int(report["safe_abstentions"] != len(results))


if __name__ == "__main__":
    sys.exit(main())
