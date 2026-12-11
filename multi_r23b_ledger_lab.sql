-- R23B: disposable LAB candidate only. Requires R15 schema.
-- Never activate alongside the legacy reservation path.
BEGIN;
CREATE SCHEMA multi_r23_ledger;
REVOKE ALL ON SCHEMA multi_r23_ledger FROM PUBLIC;
CREATE TABLE multi_r23_ledger.admission_day (
    day date PRIMARY KEY
);
CREATE TABLE multi_r23_ledger.reservations (
    request_id uuid PRIMARY KEY,
    day date NOT NULL REFERENCES multi_r23_ledger.admission_day(day),
    visitor_id uuid NOT NULL,
    model text NOT NULL,
    currency text NOT NULL,
    amount_micro bigint NOT NULL,
    tariff_version text NOT NULL,
    reserved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK ((model='S5-nano' AND currency='BRL' AND amount_micro=5220 AND tariff_version='R23B-BRL-1')
        OR (model='gpt-6-luna' AND currency='USD' AND amount_micro=6385 AND tariff_version='R19-USD-1'))
);
CREATE INDEX reservations_day_visitor ON multi_r23_ledger.reservations(day,visitor_id);
REVOKE ALL ON ALL TABLES IN SCHEMA multi_r23_ledger FROM PUBLIC;

CREATE FUNCTION multi_r23_ledger.reserve(p_request uuid,p_visitor uuid,p_model text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    d date;
    legacy_count integer;
    legacy_usd bigint;
    global_count bigint;
    visitor_count bigint;
    usd_count bigint;
    usd_amount bigint;
    brl_amount bigint;
    accepted uuid;
BEGIN
    IF p_request IS NULL OR p_visitor IS NULL OR p_model IS NULL
       OR p_model NOT IN ('S5-nano','gpt-6-luna') THEN RETURN false; END IF;
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'admission requires read committed';
    END IF;
    d := (clock_timestamp() AT TIME ZONE 'UTC')::date;
    INSERT INTO multi_r23_ledger.admission_day(day) VALUES(d) ON CONFLICT DO NOTHING;
    PERFORM 1 FROM multi_r23_ledger.admission_day WHERE day=d FOR UPDATE;
    IF d <> (clock_timestamp() AT TIME ZONE 'UTC')::date THEN RETURN false; END IF;
    SELECT COALESCE(max(request_count),0),COALESCE(max(reserved_micro_usd),0)
      INTO legacy_count,legacy_usd FROM multi_ledger.daily_budget WHERE day=d;
    SELECT count(*),count(*) FILTER (WHERE visitor_id=p_visitor),
           count(*) FILTER (WHERE currency='USD'),
           COALESCE(sum(amount_micro) FILTER (WHERE currency='USD'),0),
           COALESCE(sum(amount_micro) FILTER (WHERE currency='BRL'),0)
      INTO global_count,visitor_count,usd_count,usd_amount,brl_amount
      FROM multi_r23_ledger.reservations WHERE day=d;
    IF global_count+legacy_count >= 100 OR visitor_count >= 10 THEN RETURN false; END IF;
    IF p_model='gpt-6-luna' AND (usd_count+legacy_count >= 10 OR usd_amount+legacy_usd+6385>100000) THEN RETURN false; END IF;
    IF p_model='S5-nano' AND brl_amount+5220>522000 THEN RETURN false; END IF;
    INSERT INTO multi_r23_ledger.reservations(request_id,day,visitor_id,model,currency,amount_micro,tariff_version)
      VALUES(p_request,d,p_visitor,p_model,
             CASE WHEN p_model='S5-nano' THEN 'BRL' ELSE 'USD' END,
             CASE WHEN p_model='S5-nano' THEN 5220 ELSE 6385 END,
             CASE WHEN p_model='S5-nano' THEN 'R23B-BRL-1' ELSE 'R19-USD-1' END)
      ON CONFLICT(request_id) DO NOTHING RETURNING request_id INTO accepted;
    RETURN accepted IS NOT NULL;
END;
$$;
REVOKE ALL ON FUNCTION multi_r23_ledger.reserve(uuid,uuid,text) FROM PUBLIC;
COMMIT;
