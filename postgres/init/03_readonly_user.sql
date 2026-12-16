-- The application's database user: read-only, time-limited.
\getenv reader_password APP_READER_PASSWORD

CREATE ROLE app_reader LOGIN PASSWORD :'reader_password' CONNECTION LIMIT 10;

GRANT CONNECT ON DATABASE supply_chain TO app_reader;
GRANT USAGE ON SCHEMA public TO app_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_reader;   -- read, nothing else

ALTER ROLE app_reader SET default_transaction_read_only = on;  -- second lock
ALTER ROLE app_reader SET statement_timeout = '5s';             -- no runaway queries