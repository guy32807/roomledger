-- PostgreSQL keeps this column up to date by itself. "english" lets "planning" find "plan".
ALTER TABLE bookings ADD COLUMN search tsvector GENERATED ALWAYS AS (to_tsvector('english', title)) STORED;
CREATE INDEX bookings_search ON bookings USING gin (search);
