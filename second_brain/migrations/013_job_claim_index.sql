-- Queue.claim() runs every 0.5 s inside BEGIN IMMEDIATE; without an index it
-- scanned the whole jobs table, which keeps every finished job.
CREATE INDEX IF NOT EXISTS jobs_claim_pending ON jobs(state, available_at);
CREATE INDEX IF NOT EXISTS jobs_claim_lease ON jobs(state, leased_until);
