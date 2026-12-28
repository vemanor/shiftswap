-- The tables. Good table design makes bad data impossible to store.
--
--   users 1 ---- many shifts 1 ---- many swap_requests
--
-- PRIMARY KEY: the unique id of a row.
-- FOREIGN KEY (REFERENCES): this value must exist in the other table, so a shift can never
--   belong to a user who doesn't exist.
-- NORMALIZATION: store each fact once. A shift stores assignee_id, not the person's name,
--   so changing a name means updating one row.

CREATE TABLE IF NOT EXISTS users (
    id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name  text NOT NULL,
    email text NOT NULL UNIQUE,
    role  text NOT NULL DEFAULT 'worker' CHECK (role IN ('worker', 'manager'))
);

CREATE TABLE IF NOT EXISTS shifts (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    assignee_id bigint NOT NULL REFERENCES users(id),
    location    text NOT NULL,
    starts_at   timestamptz NOT NULL,   -- an exact moment in time, safe across time zones
    ends_at     timestamptz NOT NULL,
    CHECK (ends_at > starts_at)
);

-- STATE MACHINE: a request can only move along these arrows.
--
--   open    -> claimed    a coworker offers to take it
--   open    -> cancelled  the requester changes their mind
--   claimed -> approved   a manager says yes, and the shift changes hands
--   claimed -> denied     a manager says no
--   claimed -> cancelled  the requester changes their mind before a decision
--
-- INTERVIEW: drawing the states before coding is a strong way to start a design question.
CREATE TABLE IF NOT EXISTS swap_requests (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shift_id     bigint NOT NULL REFERENCES shifts(id),
    requested_by bigint NOT NULL REFERENCES users(id),
    claimed_by   bigint REFERENCES users(id),   -- NULL until someone claims it
    decided_by   bigint REFERENCES users(id),   -- NULL until a manager decides
    status       text NOT NULL DEFAULT 'open'
                 CHECK (status IN ('open', 'claimed', 'approved', 'denied', 'cancelled')),
    created_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (claimed_by <> requested_by)
);

-- INDEX: a sorted lookup structure (a B-tree), like the index of a book. Finding a row takes
--   about O(log n) steps instead of reading the whole table, O(n). The cost: each index
--   takes space and makes writes a little slower, so add them for queries you really run.
-- UNIQUE makes this one enforce a rule too. WHERE makes it PARTIAL: only active requests
--   count, so a shift can be requested again after a cancellation.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_request_per_shift
    ON swap_requests (shift_id) WHERE status IN ('open', 'claimed');
