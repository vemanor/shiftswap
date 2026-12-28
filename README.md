# Shift Swap

Student workers post shifts they can't make, coworkers claim them, and a manager approves.

> Work in progress. Login is a placeholder, so don't deploy it yet.

## Run it

You need Python 3.11+ and Docker Desktop.

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d             # wait a few seconds the first time
python -m app.seed
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try the API. Send a seeded user's id as `X-User-Id`.

## Test it

```
python -m pytest
```

New to any of this? Start with [LEARN.md](LEARN.md).

## Build order

- [x] Claim a request (worked example)
- [ ] Approve a request
- [ ] Cancel a request
- [ ] Deny a request
- [ ] Real login (replaces `X-User-Id`)
- [ ] Two screens: open swaps, my shifts
- [ ] Deploy
- [ ] Standout feature: suggest coworkers who are free

## Design decisions

_Write these yourself as you go. Start with: how do you stop two people claiming the same shift?_
