"""
The API: every URL the app responds to, and the rules behind each one.

HOW TO READ THIS FILE
  Read top to bottom. STEP comments say what the code does and why.
  INTERVIEW and ON THE JOB comments say where the idea comes up later.
  You write approve_swap and cancel_swap at the bottom. LEARN.md has the longer lessons.

THE LIFE OF ONE REQUEST
  browser -> uvicorn (web server) -> FastAPI picks the function by method + URL
  -> current_user finds who is asking -> your function runs its checks and SQL
  -> the transaction commits -> FastAPI turns the returned dict into JSON
"""
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import AwareDatetime, BaseModel, model_validator

from app.db import get_db

app = FastAPI(title="Shift Swap")

# DEPENDENCY INJECTION: a function that needs the database lists `db: DB` as a parameter,
# and FastAPI calls get_db() and passes the result in. The function never opens its own
# connection, which is why the tests can point the same code at a different database.
# Coming from Java: this is the idea behind Spring's @Autowired.
DB = Annotated[psycopg.Connection, Depends(get_db, scope="function")]


def current_user(db: DB, x_user_id: Annotated[int, Header()]):
    """TEMPORARY: trusts whatever id the caller sends. Replace with real login before deploying.

    INTERVIEW: authentication = who are you? (this function)
               authorization  = are you allowed to do this? (the 403 checks below)
    """
    # The %s is a PLACEHOLDER, not string formatting. The value travels separately from the
    # SQL, so input like "1; DROP TABLE users" is treated as data and never run as code.
    # Building SQL with f-strings instead is how SQL injection happens. Never do it.
    #
    # (x_user_id,) is a tuple with one item. The comma makes it a tuple.
    user = db.execute("SELECT * FROM users WHERE id = %s", (x_user_id,)).fetchone()
    if user is None:
        raise HTTPException(401, "Unknown user")
    return user


User = Annotated[dict, Depends(current_user)]


class ShiftIn(BaseModel):
    """The JSON we accept when creating a shift. Bad input gets a 422 before our code runs.

    ON THE JOB: never trust the client. Check at the edge (here) for clear error messages,
    and again in the database (the CHECK in schema.sql) so no other code path can break it.
    """
    assignee_id: int
    location: str
    starts_at: AwareDatetime  # "aware" = must include a time zone, so 9:00 is never ambiguous
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def ends_after_start(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


# =====================================================================================
# PART 1: SIMPLE ENDPOINTS. Read these first.
# =====================================================================================

# The @ line is a DECORATOR. It registers the function below it as the handler for
# GET /shifts. It looks like a Java annotation, but it is an ordinary function call.
@app.get("/shifts")
def list_shifts(db: DB, user: User):
    # `user` is unused here, but asking for it means strangers get a 401.
    # ON THE JOB: with 100,000 shifts this would be slow. You would add LIMIT and a filter
    # by date. That is called PAGINATION and it is a common follow-up question.
    return db.execute("SELECT * FROM shifts ORDER BY starts_at").fetchall()


# POST creates something, so success is 201 Created instead of 200 OK.
@app.post("/shifts", status_code=201)
def create_shift(shift: ShiftIn, db: DB, user: User):
    if user["role"] != "manager":
        raise HTTPException(403, "Only managers can create shifts")
    if not db.execute("SELECT 1 FROM users WHERE id = %s", (shift.assignee_id,)).fetchone():
        raise HTTPException(404, "Assignee not found")
    # RETURNING * hands back the new row, including the id the database chose.
    return db.execute(
        "INSERT INTO shifts (assignee_id, location, starts_at, ends_at)"
        " VALUES (%s, %s, %s, %s) RETURNING *",
        (shift.assignee_id, shift.location, shift.starts_at, shift.ends_at),
    ).fetchone()


@app.post("/shifts/{shift_id}/swap-requests", status_code=201)
def request_swap(shift_id: int, db: DB, user: User):
    shift = db.execute("SELECT * FROM shifts WHERE id = %s", (shift_id,)).fetchone()
    if shift is None:
        raise HTTPException(404, "Shift not found")
    if shift["assignee_id"] != user["id"]:
        raise HTTPException(403, "You can only give up your own shift")

    # Why not SELECT first to see if a request exists? Because another request could be
    # inserted between our SELECT and our INSERT. Instead we just try, and let the unique
    # index in schema.sql reject a duplicate.
    # INTERVIEW: that gap is a RACE CONDITION called "check-then-act". Letting a database
    # constraint decide is the simplest fix when the rule fits in one.
    try:
        return db.execute(
            "INSERT INTO swap_requests (shift_id, requested_by) VALUES (%s, %s) RETURNING *",
            (shift_id, user["id"]),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "This shift already has an active request")


# =====================================================================================
# PART 2: HELPERS. claim_swap uses both, and so will your code.
# =====================================================================================

def lock_request(db, request_id):
    """Fetch a swap request and lock its row until this transaction ends.

    FOR UPDATE means "I am about to change this row". Anyone else who asks for the same row
    with FOR UPDATE waits here until we commit or roll back. Then they read the NEW version.
    """
    request = db.execute(
        "SELECT * FROM swap_requests WHERE id = %s FOR UPDATE", (request_id,)
    ).fetchone()
    if request is None:
        raise HTTPException(404, "Swap request not found")
    return request


def has_conflict(db, user_id, shift_id):
    """Does this user already work at any time during this shift?

    Two time ranges overlap when each one starts before the other ends:
        mine.starts_at < wanted.ends_at  AND  mine.ends_at > wanted.starts_at

        mine:    |-----9 to 12-----|
        wanted:               |-----11 to 14-----|      9 < 14 and 12 > 11 -> overlap
        wanted:                    |-----12 to 15-----| 9 < 15 but 12 > 12 is false -> fine

    INTERVIEW: this is the core of "meeting rooms" and "merge intervals". Memorize the rule.
    The query is a SELF JOIN: the shifts table appears twice, under two names.
    """
    row = db.execute(
        "SELECT 1 FROM shifts AS mine"
        " JOIN shifts AS wanted ON wanted.id = %s"
        " WHERE mine.assignee_id = %s"
        "   AND mine.starts_at < wanted.ends_at"
        "   AND mine.ends_at > wanted.starts_at",
        (shift_id, user_id),
    ).fetchone()
    return row is not None


# =====================================================================================
# PART 3: WORKED EXAMPLE. Study this, then delete the body and rewrite it from memory.
# =====================================================================================

@app.post("/swap-requests/{request_id}/claim")
def claim_swap(request_id: int, db: DB, user: User):
    """Offer to take someone's shift.

    THE PROBLEM: Ben and Cy press Claim at the same instant. Without a lock:
        Ben reads status = open
        Cy  reads status = open      (Ben has not written yet)
        Ben writes claimed_by = Ben
        Cy  writes claimed_by = Cy   (Ben's claim vanishes, yet Ben was told it worked)
    This is a LOST UPDATE. With the lock, Cy waits at STEP 1, then reads "claimed", gets a 409.
    """
    # STEP 1: Lock first, THEN check. If we checked before locking, the answer could be
    # out of date by the time we write.
    request = lock_request(db, request_id)

    # STEP 2: Is this person allowed? 403 = "I know who you are, and no."
    if request["requested_by"] == user["id"]:
        raise HTTPException(403, "You cannot claim your own request")

    # STEP 3: Is the request in the right state? 409 Conflict = "a fine request, but it
    # clashes with how things are right now".
    if request["status"] != "open":
        raise HTTPException(409, f"This request is already {request['status']}")

    # STEP 4: Does it break a business rule?
    if has_conflict(db, user["id"], request["shift_id"]):
        raise HTTPException(409, "You already work during this shift")

    # STEP 5: Every check passed, so write. The commit happens in get_db after we return,
    # and that commit releases the lock.
    return db.execute(
        "UPDATE swap_requests SET status = 'claimed', claimed_by = %s"
        " WHERE id = %s RETURNING *",
        (user["id"], request_id),
    ).fetchone()


# =====================================================================================
# PART 4: YOUR TURN. Same shape as claim_swap: lock, check permission, check state, write.
# Remove the @todo lines in tests/test_swaps.py one at a time as you go.
# =====================================================================================

@app.post("/swap-requests/{request_id}/approve")
def approve_swap(request_id: int, db: DB, user: User):
    """A manager says yes, and the shift changes hands.

    STEP 1: Only managers may approve. Which status code? (create_shift does this.)
    STEP 2: Lock the request.
    STEP 3: Only a "claimed" request can be approved. Which status code?
    STEP 4: Check for a conflict again, for the person who CLAIMED it, not the manager.
            Why again? Their schedule may have changed since they claimed.
    STEP 5: Update the shift's assignee_id.
    STEP 6: Update the request: status and decided_by. Return that row.

    INTERVIEW: steps 5 and 6 must both happen or neither. That is ATOMICITY, the A in ACID.
    You get it for free here, because one request is one transaction. Be able to say why.
    """
    raise HTTPException(501, "Not built yet")


@app.post("/swap-requests/{request_id}/cancel")
def cancel_swap(request_id: int, db: DB, user: User):
    """The person who asked changes their mind.

    STEP 1: Lock the request.
    STEP 2: Only the person who made it can cancel it.
    STEP 3: Which two statuses can still be cancelled? See the list of moves in schema.sql.
    STEP 4: Update the status and return the row.
    """
    raise HTTPException(501, "Not built yet")


# STRETCH: there is no "deny" endpoint. Add the route, write its tests first, then build it.
