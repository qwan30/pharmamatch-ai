"""Operator commands for the local, private, synthetic profile."""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from uuid import UUID, uuid4

from .acquisition import intake, plan_acquisition
from .control import ROOT, Control
from .sources import authorize, load_registry
from .verification import SCOPES, release_blockers, verify

OUT = ROOT / "artifacts/data"
STORE = ROOT / ".local/data"


def source_operation(args):
    mode = os.getenv("DP_SOURCE_MODE", "synthetic").strip().lower()
    registry = load_registry(mode=mode)
    if args.cmd == "source" and args.action == "list":
        return {key: v.status for key, v in registry.items()}
    source = registry.get(args.source)
    if not source:
        raise ValueError("unknown source")
    if args.cmd == "source":
        authorize(source, "local_process", mode=mode)
        return {"source_id": source.source_id, "registry_version": source.registry_version}
    if args.cmd == "intake":
        if mode == "real":
            from .acquisition.http_fetcher import default_real_store, ingest_manual_export
            from .normalization.real_public import normalize_real_receipts

            dest = default_real_store()
            export_dir = args.file if args.file.is_dir() else args.file.parent
            receipts = ingest_manual_export(source, export_dir=export_dir, dest_dir=dest)
            norm = normalize_real_receipts(
                receipts,
                store_dir=dest,
                silver_out_path=dest / "silver" / f"{source.source_id}.parquet",
            )
            return {"receipts": receipts, "normalized": norm}
        return intake(source, args.file, STORE, source_url=args.source_url).model_dump(mode="json")
    plan = plan_acquisition(source, args.interval)
    if args.execute:
        if mode != "real":
            raise PermissionError(
                "network acquisition disabled; use intake with an approved fixture"
            )
        from .acquisition.http_fetcher import (
            default_real_store,
            fetch_public_http,
            store_real_artifact,
        )
        from .normalization.real_public import normalize_real_receipts

        dest = default_real_store()
        payload, mime, fmt, resolved_url = fetch_public_http(source)
        receipt = store_real_artifact(
            source,
            payload=payload,
            mime=mime,
            fmt=fmt,
            source_url=resolved_url,
            dest_dir=dest,
        )
        norm = normalize_real_receipts(
            [receipt],
            store_dir=dest,
            silver_out_path=dest / "silver" / f"{source.source_id}.parquet",
        )
        return {"receipt": receipt, "normalized": norm}
    return plan


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="cmd", required=True)
    source = commands.add_parser("source").add_subparsers(dest="action", required=True)
    source.add_parser("list")
    source.add_parser("validate").add_argument("--source", required=True)
    inp = commands.add_parser("intake")
    inp.add_argument("--source", required=True)
    inp.add_argument("--file", required=True, type=Path)
    inp.add_argument("--source-url", required=True)
    acquire = commands.add_parser("acquire")
    acquire.add_argument("--source", required=True)
    acquire.add_argument("--interval", required=True)
    mode = acquire.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--execute", action="store_true")
    commands.add_parser("build", help="Build an unpublished local warehouse")
    commands.add_parser("run", help="Publish only the approved private synthetic fixture batch")
    commands.add_parser("profile", help="Recompute fixture quality and source reports")
    commands.add_parser("verify").add_argument(
        "--scope", choices=[*SCOPES, "all"], default=os.getenv("DP", "all")
    )
    preview = commands.add_parser("replay")
    preview.add_argument("--input-manifest", required=True, type=Path)
    preview.add_argument("--dry-run", required=True, action="store_true")
    window = commands.add_parser("backfill")
    window.add_argument("--source", required=True)
    window.add_argument("--from", dest="start", required=True, type=date.fromisoformat)
    window.add_argument("--to", dest="end", required=True, type=date.fromisoformat)
    window.add_argument("--input-manifest", required=True, type=Path)
    trace = commands.add_parser("lineage")
    trace.add_argument("--release", required=True, type=UUID)
    trace.add_argument("--record-key", required=True)
    proposals = commands.add_parser("catalog").add_subparsers(dest="action", required=True)
    propose = proposals.add_parser("propose", help="Offline synthetic draft only, no Go mutation")
    propose.add_argument("--tenant", required=True, choices=["synthetic-local"])
    propose.add_argument("--release", required=True, type=UUID)
    data = commands.add_parser("dataset").add_subparsers(dest="action", required=True)
    data.add_parser("verify").add_argument("--manifest", type=Path, required=True)
    freeze = data.add_parser("freeze")
    freeze.add_argument("--corpus", required=True)
    freeze.add_argument("--policy", type=Path, required=True)
    commands.add_parser("release-check").add_argument("--manifest", type=Path)
    return p


def dispatch(args):
    if args.cmd == "catalog":
        from .catalog import propose

        return propose(Control(), str(args.release), args.tenant, OUT / "proposals")
    if args.cmd == "dataset":
        if args.action == "freeze":
            raise PermissionError("holdout requires independent labeling and adjudication")
        from datasets.generator import verify as verify_dataset

        if args.manifest.name != "manifest.json" or args.manifest.is_symlink():
            raise ValueError("expected a development manifest.json")
        return verify_dataset(args.manifest.parent)
    if args.cmd in ("replay", "backfill", "lineage"):
        from .history import backfill, lineage, replay

        client = Control()
        if args.cmd == "lineage":
            return lineage(client, str(args.release), args.record_key)
        if args.cmd == "replay":
            return replay(client, args.input_manifest)
        return backfill(client, args.input_manifest, args.source, args.start, args.end)
    if args.cmd in ("source", "intake", "acquire"):
        return source_operation(args)
    if args.cmd == "release-check":
        payload = json.loads(args.manifest.read_bytes()) if args.manifest else {}
        if not isinstance(payload, dict):
            raise ValueError("invalid verification manifest")
        problems = release_blockers(payload)
        if problems:
            raise PermissionError("expanded release blocked: " + ", ".join(problems))
        return {"release_eligible": True}
    if args.cmd == "verify":
        return verify(args.scope)
    from .pipeline import execute, silver, take_inputs

    if args.cmd == "run":
        client = Control()
        result = execute(STORE, client)
        pin = OUT / "releases" / result["release_id"] / "manifest.json"
        pin.parent.mkdir(parents=True, exist_ok=True)
        raw = client.read("manifest.json", result["release_id"])
        try:
            with pin.open("xb") as f:
                f.write(raw)
        except FileExistsError:
            if pin.read_bytes() != raw:
                raise ValueError("manifest pin differs from ledger") from None
        return {**result, "manifest_path": str(pin)}
    receipts = take_inputs(STORE)
    if args.cmd == "profile":
        from .normalization import normalize
        from .quality.reports import write_source_reports

        batch = normalize(receipts, STORE)
        write_source_reports(OUT, receipts, batch)
        return batch.profile
    from .warehouse import build

    run_id = uuid4().hex
    run = OUT / "runs" / run_id
    silver(receipts, STORE, run / "silver")
    return build(run / "silver", run / "gold", run_id)


def main():
    args = parser().parse_args()
    try:
        print(json.dumps(dispatch(args), ensure_ascii=False, indent=2, default=str))
    except (ValueError, PermissionError, RuntimeError, LookupError) as exc:
        print(f"BLOCK: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
