"""Bootstrap limited local credentials using the isolated object store's admin API."""

import secrets

from minio import MinioAdmin
from minio.credentials import StaticProvider

BUCKETS = ("dp-bronze", "dp-quarantine", "dp-silver", "dp-gold", "dp-evaluation")


def configure(env):
    runtime = env.with_name("dp-runtime.env")
    settings = dict(line.split("=", 1) for line in env.read_text("ascii").splitlines())
    admin = MinioAdmin(
        endpoint="127.0.0.1:39099",
        credentials=StaticProvider("dp_local", settings["DP_OBJECT_PASSWORD"]),
        secure=False,
    )
    buckets = ["arn:aws:s3:::" + b for b in BUCKETS]
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
                "Resource": buckets,
            },
            {
                "Effect": "Allow",
                "Action": ["s3:GetObject", "s3:PutObject"],
                "Resource": [
                    b + "/*"
                    for b in buckets
                    if b.endswith(("-bronze", "-silver", "-gold"))
                ],
            },
        ],
    }
    if not runtime.exists():
        with runtime.open("x", encoding="ascii") as f:
            print("DP_PASSWORD=" + settings["DP_PASSWORD"], file=f)
            print("DP_WRITER_SECRET=" + secrets.token_hex(24), file=f)
    writer = dict(
        line.split("=", 1) for line in runtime.read_text("ascii").splitlines()
    )
    admin.policy_add("dp-fixture-writer", policy=policy)
    admin.user_add("dp_fixture_writer", writer["DP_WRITER_SECRET"])
    admin.policy_set("dp-fixture-writer", user="dp_fixture_writer")
