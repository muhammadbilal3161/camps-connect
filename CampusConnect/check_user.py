
import sqlite3
from config import DATABASE

print("Database file:", DATABASE)

with sqlite3.connect(DATABASE) as db:
    db.row_factory = sqlite3.Row

    users = db.execute("""
        SELECT id, name, email, role
        FROM users
        ORDER BY id
    """).fetchall()

    for user in users:
        print(
            f"ID: {user['id']} | "
            f"Name: {user['name']} | "
            f"Email: {user['email']} | "
            f"Role: {user['role']}"
        )
