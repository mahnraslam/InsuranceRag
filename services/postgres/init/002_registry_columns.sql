ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS chunk_count INTEGER,
    ADD COLUMN IF NOT EXISTS collection TEXT,
    ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS raw_path TEXT,
    ADD COLUMN IF NOT EXISTS doc_type TEXT;

DROP FUNCTION IF EXISTS claim_document(TEXT, TEXT, TEXT, INTEGER);

CREATE OR REPLACE FUNCTION claim_document(
    requested_doc_key TEXT,
    requested_sha256 TEXT,
    requested_filename TEXT,
    requested_doc_version INTEGER DEFAULT 1,
    requested_raw_path TEXT DEFAULT NULL,
    requested_doc_type TEXT DEFAULT NULL
)
RETURNS TABLE (doc_key TEXT, doc_version INTEGER)
LANGUAGE plpgsql
AS $$
DECLARE
    next_version INTEGER;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(requested_doc_key, 0));
    SELECT COALESCE(MAX(documents.doc_version), 0) + 1
      INTO next_version
      FROM documents
     WHERE documents.doc_key = requested_doc_key;

    next_version := GREATEST(next_version, requested_doc_version);

    RETURN QUERY
    INSERT INTO documents (
        doc_key,
        sha256,
        filename,
        doc_version,
        active,
        raw_path,
        doc_type
    )
    VALUES (
        requested_doc_key,
        requested_sha256,
        requested_filename,
        next_version,
        FALSE,
        requested_raw_path,
        requested_doc_type
    )
    ON CONFLICT DO NOTHING
    RETURNING documents.doc_key, documents.doc_version;
END;
$$;

CREATE OR REPLACE FUNCTION mark_processing(
    requested_doc_key TEXT,
    requested_doc_version INTEGER
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE documents
       SET status = 'processing',
           attempts = attempts + 1,
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND doc_version = requested_doc_version
       AND status IN ('claimed', 'processing');
    RETURN FOUND;
END;
$$;

CREATE OR REPLACE FUNCTION mark_indexed(
    requested_doc_key TEXT,
    requested_doc_version INTEGER,
    requested_chunk_count INTEGER,
    requested_collection TEXT
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE documents
       SET status = 'indexed',
           chunk_count = requested_chunk_count,
           collection = requested_collection,
           failure_reason = NULL,
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND doc_version = requested_doc_version
       AND status IN ('claimed', 'processing', 'indexed');
    RETURN FOUND;
END;
$$;

CREATE OR REPLACE FUNCTION mark_failed(
    requested_doc_key TEXT,
    requested_doc_version INTEGER,
    requested_reason TEXT
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE documents
       SET status = 'failed',
           failure_reason = LEFT(requested_reason, 2000),
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND doc_version = requested_doc_version
       AND status <> 'indexed';
    RETURN FOUND;
END;
$$;

CREATE OR REPLACE FUNCTION supersede_previous(
    requested_doc_key TEXT,
    requested_doc_version INTEGER
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
          FROM documents
         WHERE doc_key = requested_doc_key
           AND doc_version = requested_doc_version
           AND status = 'indexed'
    ) THEN
        RETURN FALSE;
    END IF;

    UPDATE documents
       SET active = FALSE,
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND active
       AND doc_version <> requested_doc_version;

    UPDATE documents
       SET active = TRUE,
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND doc_version = requested_doc_version;
    RETURN FOUND;
END;
$$;
