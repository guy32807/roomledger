CREATE TABLE bookings (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id      uuid NOT NULL,
  room_id     uuid NOT NULL,
  user_id     uuid NOT NULL,
  title       text NOT NULL CHECK (length(title) BETWEEN 1 AND 80),
  during      tstzrange NOT NULL,
  status      text NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'cancelled')),
  request_key uuid NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  -- The room and the person must belong to the same company as the booking.
  FOREIGN KEY (org_id, room_id) REFERENCES rooms (org_id, id),
  FOREIGN KEY (org_id, user_id) REFERENCES users (org_id, id),
  -- '[)' includes the start but not the end, so 9 to 10 and 10 to 11 don't overlap.
  CHECK (lower_inc(during) AND NOT upper_inc(during)),
  CHECK (upper(during) - lower(during) BETWEEN interval '30 minutes' AND interval '8 hours'),
  -- The same click sent twice has the same key.
  UNIQUE (user_id, request_key),
  -- The heart of the app: no two confirmed bookings of one room may overlap, however many people click at once.
  CONSTRAINT no_double_booking EXCLUDE USING gist (room_id WITH =, during WITH &&) WHERE (status = 'confirmed')
);

ALTER TABLE bookings ENABLE ROW LEVEL SECURITY;
CREATE POLICY same_org ON bookings USING (org_id = app_org());
