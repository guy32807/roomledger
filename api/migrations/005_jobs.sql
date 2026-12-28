CREATE TABLE jobs (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  org_id     uuid NOT NULL REFERENCES orgs,
  kind       text NOT NULL,
  payload    jsonb NOT NULL,
  run_at     timestamptz NOT NULL DEFAULT now(),
  attempts   int NOT NULL DEFAULT 0,
  last_error text,
  done_at    timestamptz
);
-- The worker only ever looks for waiting jobs, so the index holds nothing else and stays small.
CREATE INDEX jobs_waiting ON jobs (run_at) WHERE done_at IS NULL;

-- A pretend mailbox, so that nothing is really sent.
CREATE TABLE emails (
  id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  org_id  uuid NOT NULL,
  user_id uuid NOT NULL,
  subject text NOT NULL,
  sent_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (org_id, user_id) REFERENCES users (org_id, id)
);

CREATE TABLE waitlist (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  org_id     uuid NOT NULL,
  room_id    uuid NOT NULL,
  user_id    uuid NOT NULL,
  title      text NOT NULL,
  during     tstzrange NOT NULL,
  booking_id uuid REFERENCES bookings,  -- filled in when a place is found
  FOREIGN KEY (org_id, room_id) REFERENCES rooms (org_id, id),
  FOREIGN KEY (org_id, user_id) REFERENCES users (org_id, id),
  UNIQUE (user_id, room_id, during)
);

ALTER TABLE emails ENABLE ROW LEVEL SECURITY;
ALTER TABLE waitlist ENABLE ROW LEVEL SECURITY;
CREATE POLICY same_org ON emails USING (org_id = app_org());
CREATE POLICY same_org ON waitlist USING (org_id = app_org());
-- jobs has no policy: the worker serves every company. It sets the company before it runs each job.
