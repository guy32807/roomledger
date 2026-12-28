-- Who is asking? The app sets these at the start of each transaction. When they are missing, the answer is NULL,
-- and "org_id = NULL" matches nothing. Forgetting to set them shows no rows, never someone else's.
CREATE FUNCTION app_org() RETURNS uuid LANGUAGE sql STABLE
  AS $$ SELECT nullif(current_setting('app.org_id', true), '')::uuid $$;
CREATE FUNCTION app_user() RETURNS uuid LANGUAGE sql STABLE
  AS $$ SELECT nullif(current_setting('app.user_id', true), '')::uuid $$;

ALTER TABLE rooms ENABLE ROW LEVEL SECURITY;
CREATE POLICY same_org ON rooms USING (org_id = app_org());  -- also checks new and changed rows
