CREATE TABLE orgs (
  id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name     text NOT NULL UNIQUE,
  timezone text NOT NULL
);

CREATE TABLE users (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id        uuid NOT NULL REFERENCES orgs,
  email         citext NOT NULL UNIQUE,
  name          text NOT NULL CHECK (name <> ''),
  role          text NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'manager')),
  password_hash text NOT NULL,
  UNIQUE (org_id, id)  -- lets other tables insist that a user belongs to the same company
);

-- Only a fingerprint of the token is stored. Someone who steals this table still can't sign in.
CREATE TABLE sessions (
  token_hash bytea PRIMARY KEY,
  user_id    uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);

CREATE TABLE rooms (
  id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id uuid NOT NULL REFERENCES orgs,
  name   text NOT NULL,
  seats  int  NOT NULL CHECK (seats > 0),
  opens  time NOT NULL DEFAULT '08:00',
  closes time NOT NULL DEFAULT '18:00',
  CHECK (opens < closes),
  UNIQUE (org_id, name),
  UNIQUE (org_id, id)
);
