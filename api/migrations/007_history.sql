CREATE TABLE history (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  org_id     uuid NOT NULL,
  booking_id uuid NOT NULL,
  user_id    uuid,  -- empty when the worker did it
  action     text NOT NULL,
  at         timestamptz NOT NULL DEFAULT now(),
  details    jsonb NOT NULL
);
CREATE INDEX history_recent ON history (org_id, id DESC);

ALTER TABLE history ENABLE ROW LEVEL SECURITY;
CREATE POLICY same_org ON history USING (org_id = app_org());

-- The app can read history but can't write it. SECURITY DEFINER runs the function as its owner, who can.
REVOKE INSERT, UPDATE, DELETE ON history FROM roomledger_app;

CREATE FUNCTION record_booking() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  INSERT INTO history (org_id, booking_id, user_id, action, details)
  VALUES (NEW.org_id, NEW.id, app_user(),
          CASE WHEN TG_OP = 'INSERT' THEN 'booked' ELSE NEW.status END,
          to_jsonb(NEW) - 'request_key');
  RETURN NULL;
END $$;

CREATE TRIGGER bookings_record AFTER INSERT OR UPDATE ON bookings
  FOR EACH ROW EXECUTE FUNCTION record_booking();
