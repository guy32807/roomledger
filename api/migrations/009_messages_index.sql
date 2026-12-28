-- For somebody with few or old messages, "my newest messages" read every message of every company. This index holds each
-- person's messages together, newest first, so PostgreSQL reads only theirs.
CREATE INDEX emails_mine ON emails (user_id, id DESC);
