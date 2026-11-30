
import sqlite3
from config import DATABASE

with sqlite3.connect(DATABASE) as db:
    db.row_factory = sqlite3.Row

    events = db.execute("""
        SELECT id, title, location, event_date, created_by
        FROM events
        ORDER BY id DESC
    """).fetchall()

    if not events:
        print("No events found in the database.")
    else:
        for event in events:
            print(dict(event))


with sqlite3.connect(DATABASE) as db:
    db.row_factory = sqlite3.Row

    notifications = db.execute("""
        SELECT user_id, title, message, is_read
        FROM notifications
        ORDER BY id DESC
    """).fetchall()

    for notification in notifications:
        print(dict(notification))

print("\n--- Notifications ---")

with sqlite3.connect(DATABASE) as db:
    db.row_factory = sqlite3.Row

    notifications = db.execute("""
        SELECT n.id, n.user_id, u.email,
               n.title, n.message, n.is_read, n.created_at
        FROM notifications n
        LEFT JOIN users u ON n.user_id = u.id
        ORDER BY n.id DESC
    """).fetchall()

    if not notifications:
        print("No notifications found.")
    else:
        for notification in notifications:
            print(dict(notification))
