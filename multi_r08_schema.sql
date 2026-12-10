-- Apply only to a verified isolated MULTI database after approval; never auto-run.
CREATE TABLE public.multi_daily_budget (
    day date PRIMARY KEY,
    reserved_micro_usd bigint NOT NULL CHECK (reserved_micro_usd >= 0),
    request_count integer NOT NULL CHECK (request_count >= 0)
);
