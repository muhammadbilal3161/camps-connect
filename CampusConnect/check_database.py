
import sqlite3
from config import DATABASE

connection = sqlite3.connect(str(DATABASE))
connection.row_factory = sqlite3.Row

# Show all tables
tables = connection.execute("""
    SELECT name FROM sqlite_master
    WHERE type = 'table'
""").fetchall()

print("\n--- DATABASE TABLES ---")
for table in tables:
    print(table["name"])

# Check announcements table
try:
    columns = connection.execute(
        "PRAGMA table_info(announcements)"
    ).fetchall()

    print("\n--- ANNOUNCEMENTS TABLE COLUMNS ---")
    for column in columns:
        print(column["name"])

    rows = connection.execute(
        "SELECT * FROM announcements"
    ).fetchall()

    print("\n--- ANNOUNCEMENT RECORDS ---")
    if not rows:
        print("No announcements found.")
    else:
        for row in rows:
            print(dict(row))

except sqlite3.Error as error:
    print("Database error:", error)

connection.close()
