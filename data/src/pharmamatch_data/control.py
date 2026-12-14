"""Local synthetic snapshots. PostgreSQL selects one immutable object manifest."""

import hashlib
import json
import os
import re
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from minio import Minio
from minio.error import S3Error
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from urllib3 import PoolManager, Retry, Timeout

from .sources import check_rights

ROOT = Path(__file__).resolve().parents[3]


class Conflict(RuntimeError):
    pass


class IntegrityError(RuntimeError):
    pass


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def canonical(data) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def safe_path(name):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*", name) or any(
        part in {"", ".", ".."} for part in name.split("/")
    ):
        raise ValueError("unsafe object name")
    return name


class Control:
    def __init__(self, product="synthetic-warehouse"):
        if not re.fullmatch(r"[a-z0-9-]{1,64}", product):
            raise ValueError("invalid product")
        self.product = product
        self.bucket = "dp-gold"
        env = Path(os.getenv("DP_ENV_FILE", ROOT / ".local/dp-runtime.env"))
        settings = dict(line.split("=", 1) for line in env.read_text("ascii").splitlines())
        self._password = settings["DP_PASSWORD"]
        self.store = Minio(
            "127.0.0.1:39099",
            access_key="dp_fixture_writer",
            secret_key=settings["DP_WRITER_SECRET"],
            secure=False,
            http_client=PoolManager(
                timeout=Timeout(connect=3, read=15),
                retries=Retry(
                    total=2,
                    backoff_factor=0.2,
                    redirect=0,
                    allowed_methods=frozenset({"GET", "HEAD"}),
                ),
            ),
        )

    def connect(self):
        return psycopg.connect(
            host="127.0.0.1",
            port=55439,
            dbname="pm_control",
            user="dp_writer",
            password=self._password,
            connect_timeout=4,
            row_factory=dict_row,
            options="-c lock_timeout=5000 -c statement_timeout=30000",
        )

    def check(self):
        with self.connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM pg_roles WHERE rolname=current_user AND NOT rolsuper AND NOT rolbypassrls"
            ).fetchone():
                raise PermissionError("unexpected data role")
            conn.execute("SELECT * FROM publication_pointer LIMIT 0")
        for bucket in ("dp-bronze", "dp-quarantine", "dp-silver", "dp-gold", "dp-evaluation"):
            if not self.store.bucket_exists(bucket):
                raise IntegrityError(f"bucket missing: {bucket}")

    def key(self, release_id, name):
        return f"{self.product}/{UUID(str(release_id))}/{safe_path(name)}"

    def stage(self, files, metadata: dict):
        release = str(uuid4())
        if callable(files):
            files = files(release)
        if not files or "manifest.json" in files:
            raise ValueError("empty or reserved file set")
        manifest = {
            "release_id": release,
            "product": self.product,
            "classification": "SYNTHETIC",
            "metadata": metadata,
            "files": {safe_path(k): sha(v) for k, v in files.items()},
        }
        encoded = canonical(manifest)
        for name, data in {**files, "manifest.json": encoded}.items():
            self.put_once(self.bucket, self.key(release, name), data)
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO data_snapshot(product,release_id,manifest_sha256,manifest) VALUES (%s,%s,%s,%s)",
                (self.product, release, sha(encoded), Jsonb(manifest)),
            )
        return release

    def put_once(self, bucket, key, payload):
        ref = {"bucket": bucket, "key": safe_path(key), "sha256": sha(payload)}
        try:
            # Pinned minio-py public put_object cannot set If-None-Match.
            self.store._put_object(bucket, key, payload, headers={"If-None-Match": "*"})
        except S3Error as exc:
            if exc.code != "PreconditionFailed":
                raise
        self.verified_bytes(ref)
        return ref

    def verified_bytes(self, ref):
        if ref["bucket"] not in {"dp-bronze", "dp-silver", "dp-gold"}:
            raise PermissionError("unsupported bucket")
        try:
            response = self.store.get_object(ref["bucket"], safe_path(ref["key"]))
            try:
                payload = response.read()
            finally:
                response.close()
                response.release_conn()
        except S3Error as exc:
            raise IntegrityError("missing or inaccessible object") from exc
        if sha(payload) != ref["sha256"]:
            raise IntegrityError("object digest mismatch")
        return payload

    def _fetch(self, release, name, digest):
        return self.verified_bytes(
            {"bucket": self.bucket, "key": self.key(release, name), "sha256": digest}
        )

    def verify_upstream(self, metadata):
        refs = metadata.get("upstream", [])
        if "run_key" in metadata and not refs:
            raise IntegrityError("missing upstream inventory")
        for ref in refs:
            self.verified_bytes(ref)

    def _manifest(self, conn, release):
        row = conn.execute(
            """SELECT s.manifest,s.manifest_sha256,w.withdrawn_at
            FROM data_snapshot s LEFT JOIN withdrawal w USING(product,release_id)
            WHERE s.product=%s AND s.release_id=%s""",
            (self.product, release),
        ).fetchone()
        if not row or row["withdrawn_at"] is not None:
            raise PermissionError("unknown or withdrawn snapshot")
        actual = self._fetch(release, "manifest.json", row["manifest_sha256"])
        if actual != canonical(row["manifest"]):
            raise IntegrityError("manifest mismatch")
        metadata = row["manifest"]["metadata"]
        check_rights(metadata)
        return row["manifest"]

    def current(self):
        with self.connect() as conn:
            return conn.execute(
                """SELECT version,release_id::text FROM publication_pointer
              JOIN publication USING(product,version) WHERE product=%s""",
                (self.product,),
            ).fetchone()

    def read(self, name, release=None):
        if release is None:
            current = self.current()
            if not current:
                raise LookupError("no publication")
            release = current["release_id"]
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock_shared(hashtext(%s))", (self.product,))
            if not conn.execute(
                "SELECT 1 FROM publication WHERE product=%s AND release_id=%s",
                (self.product, release),
            ).fetchone():
                raise PermissionError("unpublished")
            manifest = self._manifest(conn, release)
            if name == "manifest.json":
                return canonical(manifest)
            return self._fetch(release, name, manifest["files"][name])

    def publish(self, release, expected_version, *, before_commit=None, run=None):
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self.product,))
            row = conn.execute(
                """SELECT version,release_id::text FROM publication_pointer
               JOIN publication USING(product,version) WHERE product=%s""",
                (self.product,),
            ).fetchone()
            manifest = self._manifest(conn, release)
            version = row["version"] if row else 0
            replay = row and row["release_id"] == release
            if not replay and version != expected_version:
                raise Conflict("stale publication pointer")
            self.verify_upstream(manifest["metadata"])
            for name, digest in manifest["files"].items():
                self._fetch(release, name, digest)
            if replay:
                return version
            conn.execute(
                "INSERT INTO publication(product,version,release_id) VALUES(%s,%s,%s)",
                (self.product, version + 1, release),
            )
            conn.execute(
                """INSERT INTO publication_pointer(product,version) VALUES (%s,%s)
               ON CONFLICT(product) DO UPDATE SET version=excluded.version""",
                (self.product, version + 1),
            )
            if before_commit:
                before_commit()
            if run:
                run.transition(conn, "PUBLISHED", release)
            return version + 1

    def withdraw(self, release, reason):
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self.product,))
            conn.execute(
                """INSERT INTO withdrawal(product,release_id,reason)
                VALUES(%s,%s,%s) ON CONFLICT DO NOTHING""",
                (self.product, release, reason),
            )
