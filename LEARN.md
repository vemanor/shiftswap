# What this project teaches

Work through the lessons in order. Each one ends with something to do. The code comments cover the details; this file covers the bigger ideas and how to talk about them.

## Lesson 1: Run it and follow one request

**Do this**

1. Follow "Run it" in the README, then open http://localhost:8000/docs.
2. Create a shift as Mia (`X-User-Id: 3`), assigned to Ana (`1`).
3. Request a swap as Ana, then claim it as Ben (`2`).
4. Claim it again as Ben and read the 409 message.
5. Open `app/main.py` and find the line that produced it.

**What you're looking at:** a REST API. URLs name things (`/shifts`), and methods say what to do with them (`GET` reads, `POST` creates or acts).

| Code | Meaning | Example here |
| --- | --- | --- |
| 200 / 201 | Worked / created | Claimed a swap / created a shift |
| 401 | I don't know who you are | Unknown user id |
| 403 | I know you, but no | A worker tries to approve |
| 404 | Doesn't exist | Request 999 |
| 409 | Clashes with the current state | Already claimed |
| 422 | Badly formed input | Shift ends before it starts |
| 500 | Our bug | Any crash |

**Interview question:** *What happens when you type a URL and press Enter?*
Cover these in order: DNS turns the name into an address, the browser connects (TCP, then TLS for https), it sends an HTTP request, the server runs code and queries a database, and the browser renders the response.

## Lesson 2: Transactions and locks

This is the most valuable idea in the project. **See it happen** using two terminals. In each one, run:

```
docker compose exec db psql -U postgres shifts
```

You need one swap request in the table, from Lesson 1. Then:

| Step | Terminal A | Terminal B |
| --- | --- | --- |
| 1 | `BEGIN;` | `BEGIN;` |
| 2 | `SELECT * FROM swap_requests WHERE id = 1 FOR UPDATE;` | |
| 3 | | Run the same SELECT. It hangs, waiting for A |
| 4 | `UPDATE swap_requests SET status = 'cancelled' WHERE id = 1;` | |
| 5 | `COMMIT;` | B wakes up and sees `cancelled` |
| 6 | | `ROLLBACK;` |

**ACID in plain words**

- **Atomic:** all of it happens or none of it does.
- **Consistent:** the rules in the schema always hold.
- **Isolated:** transactions running together don't corrupt each other.
- **Durable:** once committed, it survives a crash.

**Interview question:** *Two users claim the same shift at once. What do you do?*

> "I lock the row with SELECT FOR UPDATE, then check that it's still open. The second request waits, sees it's claimed and gets a 409. For a single simple check I could also use one UPDATE with `WHERE status = 'open'` and see whether a row changed. I chose the lock because I run several checks before writing."

**Follow-up:** *What's the downside?* Waiting requests are slower, and two transactions that lock rows in opposite orders can block each other forever. That is a **deadlock**. PostgreSQL detects it and cancels one. The usual fix is to always lock in the same order.

## Lesson 3: Build approve and cancel

1. Make a branch: `git switch -c approve-swap`
2. Read the steps in `approve_swap`, then write what you'll do as comments.
3. Remove one `@todo` in `tests/test_swaps.py`. Watch it fail.
4. Write just enough code to pass. Repeat.
5. Commit, push and open a pull request to yourself. Read your own diff before merging.

**When you're stuck:** read the last line of the error first, then find the lowest line that mentions your own file. Print the value you're unsure of. Say out loud what you expected and what you got.

**On the job:** most of the work looks like this. You read existing code, make a small change, prove it with a test and explain it to a reviewer. Small pull requests get reviewed faster.

A useful commit message says what changed and why:

```
Recheck schedule conflicts when approving a swap

A worker can be scheduled between claiming and approval.
```

## Lesson 4: Rebuild claim from memory

`claim_swap` is a worked example, so it isn't your code yet. Delete its body, close every reference, and rewrite it until the claim tests pass. Do it again two days later. Until you can, don't present it as your own work.

## Lesson 5: Find the bug I left for you

There is still a race in this design. Suppose a manager approves two *different* swaps for Ben at the same moment, and the shifts overlap. Each approval locks its own request, so neither waits for the other. Both check Ben's schedule before either has written, so both can pass.

Think about it before you read on.

<details>
<summary>One solution</summary>

Let the database refuse overlapping shifts for the same person:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE shifts ADD CONSTRAINT no_overlapping_shifts
    EXCLUDE USING gist (assignee_id WITH =, tstzrange(starts_at, ends_at) WITH &&);
```

It reads: no two rows may have the same assignee and overlapping times. Your code then catches `psycopg.errors.ExclusionViolation` and returns a 409, just as `request_swap` does with `UniqueViolation`.

</details>

Finding a flaw in your own design and explaining the tradeoff is exactly what a strong interview answer sounds like.

## Lesson 6: What comes next

| Step | Learn these words | Be able to explain |
| --- | --- | --- |
| Login | hashing, salt, session, cookie | Why we never store the password itself |
| Screens | HTML, fetch, DOM, XSS | Why user text must be escaped before display |
| Deploy | environment variable, HTTPS, logs | How you'd find out why production is broken |
| Suggest free coworkers | `NOT EXISTS`, `EXPLAIN ANALYZE` | How you know an index helped |

## Questions to practice out loud

Answer each in under two minutes, without notes.

1. Tell me about this project. (The problem, who uses it, the hardest part, what you'd change.)
2. Why PostgreSQL? (Related data, strict rules, transactions.)
3. What's an index, and what does it cost?
4. What's the difference between 401 and 403?
5. How do you prevent SQL injection?
6. How would this change with 100,000 users? (Measure first. Then add indexes, pagination, a connection pool, more app servers.)
7. How do you know your code works?
8. Tell me about a bug you fixed. (Write one down each time it happens.)

**Be upfront about the start:** "I started from a starter template with the basic endpoints and one worked example. I built approval, cancellation, denial, login and the screens myself." Say only what is true when you say it.
