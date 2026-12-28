"""Create the tables and add demo people. Run with: python -m app.seed"""
from app.db import connect, create_tables

PEOPLE = [
    ("Ana", "ana@example.com", "worker"),
    ("Ben", "ben@example.com", "worker"),
    ("Mia", "mia@example.com", "manager"),
]

if __name__ == "__main__":
    create_tables()
    with connect() as conn:
        for person in PEOPLE:
            conn.execute(
                "INSERT INTO users (name, email, role) VALUES (%s, %s, %s)"
                " ON CONFLICT (email) DO NOTHING",
                person,
            )
        for user in conn.execute("SELECT id, name, role FROM users ORDER BY id"):
            print(user)
