
import sqlite3
from getpass import getpass

from config import DATABASE

email = input("Enter the registered admin email: ").strip().lower()
confirmation = getpass("Type MAKE ADMIN to confirm: ")

if confirmation != "MAKE ADMIN":
    print("Cancelled.")
else:
    with sqlite3.connect(DATABASE) as db:
        cursor = db.execute(
            "UPDATE users SET role = 'admin' WHERE email = ?",
            (email,)
        )

        if cursor.rowcount == 1:
            print("Admin role updated successfully.")
        else:
            print("No matching account found. Check the email.")
