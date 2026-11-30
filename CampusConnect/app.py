import sqlite3
import re
import os
from contextlib import contextmanager
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import (
    generate_password_hash, check_password_hash
)

from config import DATABASE, SECRET_KEY


# --------------------------------------------------
# Flask application and CSRF protection
# --------------------------------------------------

app = Flask(__name__)

app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.environ.get("FLASK_ENV") == "production"
    )
)

csrf = CSRFProtect(app)


# --------------------------------------------------
# Database connection
# --------------------------------------------------

@contextmanager
def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")

    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# --------------------------------------------------
# Database tables
# --------------------------------------------------

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student'
                    CHECK(role IN ('student', 'faculty', 'admin')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                location TEXT NOT NULL,
                event_date TEXT NOT NULL,
                created_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users(id)
                    ON DELETE SET NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                posted_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (posted_by) REFERENCES users(id)
                    ON DELETE SET NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)


# --------------------------------------------------
# Authentication and role decorators
# --------------------------------------------------

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "info")
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapped_view


def role_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "info")
                return redirect(url_for("login"))

            with get_db() as db:
                user = db.execute(
                    "SELECT role FROM users WHERE id = ?",
                    (session["user_id"],)
                ).fetchone()

            if user is None:
                session.clear()
                return redirect(url_for("login"))

            if user["role"] not in allowed_roles:
                flash(
                    "You do not have permission to perform this action.",
                    "error"
                )
                return redirect(url_for("events"))

            return view(*args, **kwargs)

        return wrapped_view

    return decorator


# --------------------------------------------------
# Home
# --------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# --------------------------------------------------
# Registration
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
            return render_template("register.html")

        if len(name) > 100:
            flash("Name must be 100 characters or fewer.", "error")
            return render_template("register.html")

        email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

        if not re.fullmatch(email_pattern, email):
            flash("Please enter a valid email address.", "error")
            return render_template("register.html")

        if len(email) > 254:
            flash("Email address is too long.", "error")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return render_template("register.html")

        if len(password) > 128:
            flash("Password must be 128 characters or fewer.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        password_hash = generate_password_hash(password)

        try:
            with get_db() as db:
                cursor = db.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role)
                    VALUES (?, ?, ?, 'student')
                    """,
                    (name, email, password_hash)
                )
                user_id = cursor.lastrowid

            session.clear()
            session["user_id"] = user_id

            flash("Account created successfully!", "success")
            return redirect(url_for("dashboard"))

        except sqlite3.IntegrityError:
            flash(
                "This email is already registered. Please log in.",
                "error"
            )

    return render_template("register.html")


# --------------------------------------------------
# Login
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        with get_db() as db:
            user = db.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


# --------------------------------------------------
# Dashboard
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as db:
        user = db.execute(
            """
            SELECT id, name, email, role
            FROM users
            WHERE id = ?
            """,
            (session["user_id"],)
        ).fetchone()

        if user is None:
            session.clear()
            flash("Please log in again.", "info")
            return redirect(url_for("login"))

        unread_count = db.execute(
            """
            SELECT COUNT(*)
            FROM notifications
            WHERE user_id = ? AND is_read = 0
            """,
            (session["user_id"],)
        ).fetchone()[0]

    return render_template(
        "dashboard.html",
        user=user,
        unread_count=unread_count
    )


# --------------------------------------------------
# Profile
# --------------------------------------------------

@app.route("/profile")
@login_required
def profile():
    with get_db() as db:
        user = db.execute(
            """
            SELECT id, name, email, role
            FROM users
            WHERE id = ?
            """,
            (session["user_id"],)
        ).fetchone()

    if user is None:
        session.clear()
        flash("Please log in again.", "info")
        return redirect(url_for("login"))

    return render_template("profile.html", user=user)


# --------------------------------------------------
# Events
# --------------------------------------------------

@app.route("/events")
@login_required
def events():
    with get_db() as db:
        current_user = db.execute(
            """
            SELECT id, name, email, role
            FROM users
            WHERE id = ?
            """,
            (session["user_id"],)
        ).fetchone()

        if current_user is None:
            session.clear()
            flash("Please log in again.", "info")
            return redirect(url_for("login"))

        event_list = db.execute("""
            SELECT events.*, users.name AS creator_name
            FROM events
            LEFT JOIN users ON events.created_by = users.id
            ORDER BY events.event_date ASC
        """).fetchall()

    return render_template(
        "events.html",
        events=event_list,
        current_user=current_user
    )


# --------------------------------------------------
# Community
# --------------------------------------------------

@app.route("/community")
@login_required
def community():
    return render_template("community.html")


# --------------------------------------------------
# Projects
# --------------------------------------------------

@app.route("/projects")
@login_required
def projects():
    return render_template("projects.html")


# --------------------------------------------------
# Create event (admin and faculty)
# --------------------------------------------------

@app.route("/events/create", methods=["GET", "POST"])
@login_required
@role_required("admin", "faculty")
def create_event():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        event_date = request.form.get("event_date", "").strip()

        if not all([title, description, location, event_date]):
            flash("Please fill in all event fields.", "error")
            return render_template("create_event.html")

        try:
            with get_db() as db:
                db.execute(
                    """
                    INSERT INTO events
                        (title, description, location, event_date, created_by)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        title,
                        description,
                        location,
                        event_date,
                        session["user_id"]
                    )
                )

                db.execute("""
                    INSERT INTO notifications (user_id, title, message)
                    SELECT id, ?, ?
                    FROM users
                    WHERE id != ?
                """, (
                    "New campus event",
                    f"{title} has been added to CampusConnect events.",
                    session["user_id"]
                ))

            flash("Event created successfully!", "success")
            return redirect(url_for("events"))

        except sqlite3.Error:
            app.logger.exception("Could not create campus event.")
            flash("Could not save the event. Please try again.", "error")

    return render_template("create_event.html")


# --------------------------------------------------
# Announcements
# --------------------------------------------------

@app.route("/announcements")
@login_required
def announcements():
    with get_db() as db:
        current_user = db.execute(
            """
            SELECT id, name, email, role
            FROM users
            WHERE id = ?
            """,
            (session["user_id"],)
        ).fetchone()

        announcement_list = db.execute("""
            SELECT announcements.*, users.name AS author_name
            FROM announcements
            LEFT JOIN users ON announcements.posted_by = users.id
            ORDER BY announcements.created_at DESC
        """).fetchall()

    if current_user is None:
        session.clear()
        flash("Please log in again.", "info")
        return redirect(url_for("login"))

    return render_template(
        "announcements.html",
        current_user=current_user,
        announcements=announcement_list
    )


# --------------------------------------------------
# Create announcement (admin and faculty)
# --------------------------------------------------

@app.route("/announcements/create", methods=["GET", "POST"])
@login_required
@role_required("admin", "faculty")
def create_announcement():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()

        if not title or not content:
            flash("Please fill in all announcement fields.", "error")
            return render_template("create_announcement.html")

        try:
            with get_db() as db:
                db.execute(
                    """
                    INSERT INTO announcements (title, content, posted_by)
                    VALUES (?, ?, ?)
                    """,
                    (title, content, session["user_id"])
                )

                db.execute("""
                    INSERT INTO notifications (user_id, title, message)
                    SELECT id, ?, ?
                    FROM users
                    WHERE id != ?
                """, (
                    "New campus announcement",
                    title,
                    session["user_id"]
                ))

            flash("Announcement published successfully!", "success")
            return redirect(url_for("announcements"))

        except sqlite3.Error:
            app.logger.exception("Could not publish announcement.")
            flash(
                "Could not publish the announcement. Please try again.",
                "error"
            )

    return render_template("create_announcement.html")


# --------------------------------------------------
# Notifications
# --------------------------------------------------

@app.route("/notifications")
@login_required
def notifications():
    with get_db() as db:
        notification_list = db.execute("""
            SELECT id, title, message, is_read, created_at
            FROM notifications
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
        """, (session["user_id"],)).fetchall()

    return render_template(
        "notifications.html",
        notifications=notification_list
    )


@app.route("/notifications/read/<int:notification_id>", methods=["POST"])
@login_required
def mark_notification_read(notification_id):
    with get_db() as db:
        db.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE id = ? AND user_id = ?
        """, (notification_id, session["user_id"]))

    flash("Notification marked as read.", "success")
    return redirect(url_for("notifications"))


# --------------------------------------------------
# Logout
# --------------------------------------------------

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have logged out successfully.", "success")
    return redirect(url_for("home"))


# --------------------------------------------------
# Database test route
# --------------------------------------------------

@app.route("/test-db")
def test_db():
    with get_db() as db:
        rows = db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()

    return {
        "status": "success",
        "database": DATABASE.name,
        "tables": [row["name"] for row in rows]
    }


# --------------------------------------------------
# Start application
# --------------------------------------------------

init_db()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
