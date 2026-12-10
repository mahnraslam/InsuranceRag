CREATE TABLE IF NOT EXISTS documents (
    doc_key TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    doc_version INTEGER NOT NULL DEFAULT 1 CHECK (doc_version > 0),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    status TEXT NOT NULL DEFAULT 'claimed',
    failure_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (doc_key, doc_version)
);

CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_documents_active ON documents(active);
CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_one_active_version
    ON documents(doc_key) WHERE active;

CREATE OR REPLACE FUNCTION claim_document(
    requested_doc_key TEXT,
    requested_sha256 TEXT,
    requested_filename TEXT,
    requested_doc_version INTEGER DEFAULT 1
)
RETURNS TABLE (doc_key TEXT, doc_version INTEGER)
LANGUAGE SQL
AS $$
    INSERT INTO documents (doc_key, sha256, filename, doc_version)
    VALUES (
        requested_doc_key,
        requested_sha256,
        requested_filename,
        requested_doc_version
    )
    ON CONFLICT DO NOTHING
    RETURNING documents.doc_key, documents.doc_version;
$$;
