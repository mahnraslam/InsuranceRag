CREATE OR REPLACE FUNCTION requeue_document(
    requested_doc_key TEXT,
    requested_doc_version INTEGER,
    allow_stale_processing BOOLEAN DEFAULT FALSE,
    stale_after_seconds INTEGER DEFAULT 300
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE documents
       SET status = 'claimed',
           failure_reason = NULL,
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND doc_version = requested_doc_version
       AND (
           status = 'failed'
           OR (
               allow_stale_processing
               AND status = 'processing'
               AND updated_at <= NOW() - make_interval(secs => stale_after_seconds)
           )
       );
    RETURN FOUND;
END;
$$;

CREATE OR REPLACE FUNCTION restore_retry_claim(
    requested_doc_key TEXT,
    requested_doc_version INTEGER,
    previous_status TEXT,
    previous_failure_reason TEXT DEFAULT NULL
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    IF previous_status NOT IN ('failed', 'processing') THEN
        RETURN FALSE;
    END IF;

    UPDATE documents
       SET status = previous_status,
           failure_reason = CASE
               WHEN previous_status = 'failed' THEN LEFT(previous_failure_reason, 2000)
               ELSE NULL
           END,
           updated_at = NOW()
     WHERE doc_key = requested_doc_key
       AND doc_version = requested_doc_version
       AND status = 'claimed';
    RETURN FOUND;
END;
$$;
