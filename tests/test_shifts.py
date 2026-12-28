def test_manager_creates_shift(make_shift, get):
    assert make_shift("ana").status_code == 201
    assert len(get("ana", "/shifts").json()) == 1


def test_worker_cannot_create_shift(post, people):
    body = {"assignee_id": people["ana"], "location": "Gym",
            "starts_at": "2027-02-01T09:00:00Z", "ends_at": "2027-02-01T12:00:00Z"}
    assert post("ana", "/shifts", json=body).status_code == 403


def test_shift_must_end_after_it_starts(make_shift):
    assert make_shift("ana", start=12, end=9).status_code == 422


def test_cannot_give_up_someone_elses_shift(make_shift, post):
    shift = make_shift("ana").json()
    assert post("ben", f"/shifts/{shift['id']}/swap-requests").status_code == 403


def test_one_active_request_per_shift(swap, post):
    assert post("ana", f"/shifts/{swap['shift_id']}/swap-requests").status_code == 409
