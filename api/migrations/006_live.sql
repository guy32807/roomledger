-- PostgreSQL delivers the message only if the transaction succeeds, and only after it has.
CREATE FUNCTION announce_booking() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  PERFORM pg_notify('bookings', NEW.org_id::text);  -- says that something changed, and never what
  RETURN NULL;
END $$;

CREATE TRIGGER bookings_announce AFTER INSERT OR UPDATE ON bookings
  FOR EACH ROW EXECUTE FUNCTION announce_booking();
