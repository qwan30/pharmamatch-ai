\getenv pw DP_PASSWORD
CREATE ROLE dp_writer LOGIN PASSWORD :'pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
REVOKE ALL ON DATABASE pm_control FROM PUBLIC;
GRANT CONNECT ON DATABASE pm_control TO dp_writer;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE TABLE data_snapshot (
    product text NOT NULL,
    release_id uuid NOT NULL,
    manifest_sha256 text NOT NULL CHECK (manifest_sha256 ~ '^[a-f0-9]{64}$'),
    manifest jsonb NOT NULL CHECK (manifest->>'classification' = 'SYNTHETIC'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (product, release_id)
);
CREATE TABLE publication (
    product text NOT NULL,
    version bigint NOT NULL CHECK (version > 0),
    release_id uuid NOT NULL,
    published_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (product, version),
    UNIQUE (product, release_id),
    FOREIGN KEY (product, release_id) REFERENCES data_snapshot
);
CREATE TABLE publication_pointer (
    product text PRIMARY KEY,
    version bigint NOT NULL,
    FOREIGN KEY (product, version) REFERENCES publication
);
CREATE TABLE withdrawal (
    product text NOT NULL,
    release_id uuid NOT NULL,
    reason text NOT NULL CHECK (length(trim(reason)) > 0),
    withdrawn_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (product, release_id),
    FOREIGN KEY (product, release_id) REFERENCES data_snapshot
);
CREATE TABLE data_run (
    run_key text PRIMARY KEY CHECK (run_key ~ '^[a-f0-9]{64}$'),
    product text NOT NULL,
    run_id uuid NOT NULL UNIQUE,
    state text NOT NULL CHECK (state IN ('PLANNED','ACQUIRING','VALIDATING','TRANSFORMING','QUALITY_CHECK','READY_TO_PUBLISH','PUBLISHED','BLOCKED','RETRYABLE_FAILURE')),
    fence bigint NOT NULL DEFAULT 1,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    release_id uuid,
    FOREIGN KEY (product, release_id) REFERENCES data_snapshot
);
CREATE TABLE data_run_step (
    run_id uuid NOT NULL REFERENCES data_run(run_id),
    fence bigint NOT NULL,
    step text NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(run_id, fence, step)
);
GRANT SELECT, INSERT ON data_snapshot, publication, publication_pointer, withdrawal, data_run, data_run_step TO dp_writer;
GRANT UPDATE ON publication_pointer, data_run TO dp_writer;
