# RoomLedger

Room booking for several companies, built on PostgreSQL. It's the app of the course "Build RoomLedger" in ParkCast. All data is invented.

**Stack:** PostgreSQL 14 or newer, Python 3.12, FastAPI, psycopg, Next.js 16, React 19, TypeScript

## Run it

    ./run.sh

Open http://localhost:3500. You need PostgreSQL (`brew install postgresql@17` on a Mac), Node and [uv](https://docs.astral.sh/uv/).

| Sign in as | Company | Role |
|---|---|---|
| ana@maple.test | Maple Works, New York | Manager |
| ben@maple.test, cy@maple.test | Maple Works, New York | Member |
| dina@harbor.test | Harbor Labs, Paris | Manager |
| eli@harbor.test | Harbor Labs, Paris | Member |

The password is `practice-only`.

The first start creates a PostgreSQL server for this project only. Its data is in `.postgres/`, and it listens on port 5544 of this computer. Ctrl+C stops the app, and the database keeps running until `./db.sh stop`.

## What PostgreSQL does here

| Promise | How | Code to study |
|---|---|---|
| A room is never booked twice | Exclusion constraint on room and time range | `api/migrations/004_bookings.sql` |
| Companies never see each other's data | Row-level security, and an app user with few rights | `003_row_security.sql`, `as_user()` in `api/app/db.py` |
| No message without a booking, or the other way round | Jobs saved in the same transaction, `SKIP LOCKED` | `api/app/jobs.py` |
| Open calendars stay true | Trigger, `LISTEN` and `NOTIFY`, server-sent events | `006_live.sql`, `api/app/live.py` |
| History can't be edited by the app | Trigger with its owner's rights | `007_history.sql` |
| Search knows word forms | Generated `tsvector` column with an index | `008_search.sql` |

## Useful commands

    ./db.sh psql                                 # look inside the database
    ./backup.sh                                  # save it, restore the copy and compare
    cd api && uv run python -m app.speed         # time queries with 200,000 rows
    cd api && uv run pytest                      # 36 tests; the database must be running
    cd web && npm test && npm run typecheck

To start again with fresh data, stop the app, run `./db.sh stop` and delete `.postgres/`. This deletes every booking.

## Known limits

- No limit on wrong passwords, no password reset and no way to add people or rooms in the app.
- The database has no password. That's acceptable only because it listens to this computer alone.
- Messages go to a table. With a real mail service, one could be sent twice after a crash.
- Reports count every Monday to Friday as open, including public holidays.
- `users`, `orgs`, `sessions` and `jobs` have no row security, because sign-in and the worker need all of them.
