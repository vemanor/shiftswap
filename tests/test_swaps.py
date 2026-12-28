"""
The rules for swaps, written as tests.

HOW TO USE THIS: delete one @todo line, run `python -m pytest`, and watch that test FAIL.
Then write just enough code to pass it, and move on. This loop is TEST-DRIVEN DEVELOPMENT:
red (fails), green (passes), refactor (tidy up while the tests protect you).

Each test has three parts: ARRANGE the situation, ACT once, ASSERT what should be true.
Arguments such as `swap` and `post` are FIXTURES: setup code from conftest.py that pytest
runs for you because the names match.

INTERVIEW: "How would you test this?" Cover the normal case, bad input, permissions, edges
(back-to-back shifts) and concurrency. This file has an example of each.
"""
from concurrent.futures import ThreadPoolExecutor

import pytest

todo = pytest.mark.skip(reason="not built yet")


# ----- claim: already built, so these pass -----

def test_claim_open_request(swap, post, people):
    r = post("ben", f"/swap-requests/{swap['id']}/claim")
    assert r.status_code == 200
    assert r.json()["status"] == "claimed"
    assert r.json()["claimed_by"] == people["ben"]


def test_claim_missing_request(post):
    assert post("ben", "/swap-requests/999/claim").status_code == 404


def test_cannot_claim_own_request(swap, post):
    assert post("ana", f"/swap-requests/{swap['id']}/claim").status_code == 403


def test_cannot_claim_when_already_working(swap, make_shift, post):
    make_shift("ben", start=11, end=14)
    assert post("ben", f"/swap-requests/{swap['id']}/claim").status_code == 409


def test_back_to_back_shifts_are_fine(swap, make_shift, post):
    make_shift("ben", start=12, end=15)
    assert post("ben", f"/swap-requests/{swap['id']}/claim").status_code == 200


def test_two_people_claim_at_once(swap, post):
    # Two threads send a claim at nearly the same time. Exactly one may win.
    # Tests like this can pass by luck, so also be able to explain WHY the lock works.
    with ThreadPoolExecutor(2) as pool:
        results = pool.map(lambda who: post(who, f"/swap-requests/{swap['id']}/claim"), ["ben", "cy"])
    assert sorted(r.status_code for r in results) == [200, 409]


# ----- approve: yours -----

@todo
def test_approve_moves_the_shift(swap, post, get, people):
    post("ben", f"/swap-requests/{swap['id']}/claim")
    r = post("mia", f"/swap-requests/{swap['id']}/approve")
    assert r.status_code == 200
    assert r.json()["status"] == "approved"
    assert r.json()["decided_by"] == people["mia"]
    assert get("mia", "/shifts").json()[0]["assignee_id"] == people["ben"]


@todo
def test_worker_cannot_approve(swap, post):
    post("ben", f"/swap-requests/{swap['id']}/claim")
    assert post("ben", f"/swap-requests/{swap['id']}/approve").status_code == 403


@todo
def test_cannot_approve_unclaimed_request(swap, post):
    assert post("mia", f"/swap-requests/{swap['id']}/approve").status_code == 409


@todo
def test_approve_rechecks_for_conflicts(swap, make_shift, post):
    post("ben", f"/swap-requests/{swap['id']}/claim")
    make_shift("ben", start=10, end=11)  # scheduled after he claimed
    assert post("mia", f"/swap-requests/{swap['id']}/approve").status_code == 409


# ----- cancel: yours -----

@todo
def test_cancel_then_ask_again(swap, post):
    assert post("ana", f"/swap-requests/{swap['id']}/cancel").json()["status"] == "cancelled"
    assert post("ana", f"/shifts/{swap['shift_id']}/swap-requests").status_code == 201


@todo
def test_only_requester_can_cancel(swap, post):
    assert post("ben", f"/swap-requests/{swap['id']}/cancel").status_code == 403


@todo
def test_cannot_cancel_after_approval(swap, post):
    post("ben", f"/swap-requests/{swap['id']}/claim")
    post("mia", f"/swap-requests/{swap['id']}/approve")
    assert post("ana", f"/swap-requests/{swap['id']}/cancel").status_code == 409
