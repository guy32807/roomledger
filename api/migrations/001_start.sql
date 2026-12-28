-- citext compares text without caring about capitals. btree_gist lets one index mix "same room" with "times overlap".
CREATE EXTENSION citext;
CREATE EXTENSION btree_gist;

-- The app's own user. It can read and write rows, but it can't change tables or switch off security.
-- Users belong to the whole server, not to one database, so it may exist already.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'roomledger_app') THEN
    CREATE ROLE roomledger_app LOGIN;
  END IF;
END $$;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;  -- before version 15, everybody could make tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO roomledger_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO roomledger_app;
