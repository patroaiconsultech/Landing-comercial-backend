-- R15 candidate. Apply only in a new, separately approved MULTI database.
-- Owner/provisioning account must be distinct from the runtime login.
-- The lab fixture supplies the runtime role; no cluster-global changes here.
BEGIN;
CREATE SCHEMA multi_ledger;
REVOKE ALL ON SCHEMA multi_ledger FROM PUBLIC;
CREATE TABLE multi_ledger.daily_budget (
    day date PRIMARY KEY,
    reserved_micro_usd bigint NOT NULL CHECK (reserved_micro_usd BETWEEN 0 AND 100000),
    request_count integer NOT NULL CHECK (request_count BETWEEN 0 AND 10),
    CHECK (reserved_micro_usd = request_count * 6385)
);
REVOKE ALL ON TABLE multi_ledger.daily_budget FROM PUBLIC;
CREATE FUNCTION multi_ledger.reserve_one() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE accepted integer;
BEGIN
    INSERT INTO multi_ledger.daily_budget AS q (day, reserved_micro_usd, request_count)
    VALUES ((pg_catalog.clock_timestamp() AT TIME ZONE 'UTC')::date, 6385, 1)
    ON CONFLICT (day) DO UPDATE SET
        reserved_micro_usd = q.reserved_micro_usd + 6385,
        request_count = q.request_count + 1
    WHERE q.request_count < 10 AND q.reserved_micro_usd + 6385 <= 100000
    RETURNING request_count INTO accepted;
    RETURN accepted IS NOT NULL;
END;
$$;
REVOKE ALL ON FUNCTION multi_ledger.reserve_one() FROM PUBLIC;
COMMIT;
