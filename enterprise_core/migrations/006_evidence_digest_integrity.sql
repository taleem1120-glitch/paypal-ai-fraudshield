-- PostgreSQL 16+ provides sha256(bytea) without extensions.
-- Reject mismatched bytes at the database trust boundary, not just in Python.
-- Existing invalid rows cause migration failure; never silently rewrite evidence.
BEGIN;
ALTER TABLE public.case_evidence
    ADD CONSTRAINT case_evidence_payload_sha256
    CHECK (digest = encode(sha256(payload), 'hex'));
COMMIT;
