"""Job Application Tracker: a small Flask app for keeping track of job applications."""

import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

STATUSES = ["Wishlist", "Applied", "Interview", "Offer", "Rejected"]
STATUS_COLORS = {
    "Wishlist": "secondary",
    "Applied": "primary",
    "Interview": "warning",
    "Offer": "success",
    "Rejected": "danger",
}
# Applications in these statuses are still waiting on a reply.
ACTIVE_STATUSES = ("Applied", "Interview")
FOLLOW_UP_DAYS = 14

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Applied',
    date_applied TEXT,
    link TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
)
"""


def today():
    return date.today().isoformat()


def needs_follow_up(job):
    """True if an active application has had no update for FOLLOW_UP_DAYS or more."""
    if job["status"] not in ACTIVE_STATUSES:
        return False
    last_update = date.fromisoformat(job["updated_at"])
    return last_update <= date.today() - timedelta(days=FOLLOW_UP_DAYS)


def create_app(database=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=database
        or os.environ.get("DATABASE")
        or str(Path(app.root_path) / "jobs.db"),
    )

    # ---------- database helpers ----------

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    with app.app_context():
        get_db().execute(SCHEMA)
        get_db().commit()

    def get_job(job_id):
        job = get_db().execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if job is None:
            abort(404)
        return job

    def read_form():
        """Read and validate the add/edit form. Returns (data, errors)."""
        form = request.form
        data = {
            "company": form.get("company", "").strip(),
            "role": form.get("role", "").strip(),
            "status": form.get("status", "Applied"),
            "date_applied": form.get("date_applied", "").strip(),
            "link": form.get("link", "").strip(),
            "notes": form.get("notes", "").strip(),
        }
        errors = []
        if not data["company"]:
            errors.append("Company is required.")
        if not data["role"]:
            errors.append("Role is required.")
        if data["status"] not in STATUSES:
            errors.append("Choose a valid status.")
        if data["date_applied"]:
            try:
                date.fromisoformat(data["date_applied"])
            except ValueError:
                errors.append("Date applied must be a valid date.")
        if data["link"] and not data["link"].startswith(("http://", "https://")):
            errors.append("Link must start with http:// or https://.")
        return data, errors

    def to_row(data):
        return {**data, "date_applied": data["date_applied"] or None, "updated_at": today()}

    @app.context_processor
    def template_globals():
        return {
            "statuses": STATUSES,
            "status_colors": STATUS_COLORS,
            "needs_follow_up": needs_follow_up,
            "follow_up_days": FOLLOW_UP_DAYS,
        }

    # ---------- pages ----------

    @app.route("/")
    def index():
        q = request.args.get("q", "").strip()
        status = request.args.get("status", "")
        sql = "SELECT * FROM jobs WHERE 1 = 1"
        params = []
        if q:
            like = f"%{q}%"
            sql += " AND (company LIKE ? OR role LIKE ? OR notes LIKE ?)"
            params += [like, like, like]
        if status in STATUSES:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY date_applied IS NULL, date_applied DESC, id DESC"
        jobs = get_db().execute(sql, params).fetchall()
        return render_template("index.html", jobs=jobs, q=q, status=status)

    @app.route("/add", methods=["GET", "POST"])
    def add():
        if request.method == "POST":
            data, errors = read_form()
            if not errors:
                db = get_db()
                db.execute(
                    """INSERT INTO jobs (company, role, status, date_applied, link, notes, updated_at)
                       VALUES (:company, :role, :status, :date_applied, :link, :notes, :updated_at)""",
                    to_row(data),
                )
                db.commit()
                flash(f"Added {data['role']} at {data['company']}.", "success")
                return redirect(url_for("index"))
            for error in errors:
                flash(error, "danger")
            return render_template("form.html", job=data, title="Add application"), 400

        blank = {"status": "Applied", "date_applied": today()}
        return render_template("form.html", job=blank, title="Add application")

    @app.route("/edit/<int:job_id>", methods=["GET", "POST"])
    def edit(job_id):
        job = get_job(job_id)
        if request.method == "POST":
            data, errors = read_form()
            if not errors:
                db = get_db()
                db.execute(
                    """UPDATE jobs SET company = :company, role = :role, status = :status,
                       date_applied = :date_applied, link = :link, notes = :notes,
                       updated_at = :updated_at
                       WHERE id = :id""",
                    {**to_row(data), "id": job_id},
                )
                db.commit()
                flash(f"Updated {data['role']} at {data['company']}.", "success")
                return redirect(url_for("index"))
            for error in errors:
                flash(error, "danger")
            return render_template("form.html", job=data, title="Edit application"), 400

        return render_template("form.html", job=job, title="Edit application")

    @app.route("/delete/<int:job_id>", methods=["POST"])
    def delete(job_id):
        job = get_job(job_id)
        db = get_db()
        db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        db.commit()
        flash(f"Deleted {job['role']} at {job['company']}.", "info")
        return redirect(url_for("index"))

    @app.route("/board")
    def board():
        columns = {status: [] for status in STATUSES}
        for job in get_db().execute("SELECT * FROM jobs ORDER BY updated_at DESC, id DESC"):
            columns.setdefault(job["status"], []).append(job)
        return render_template("board.html", columns=columns)

    @app.route("/stats")
    def stats():
        db = get_db()
        counts = {status: 0 for status in STATUSES}
        for row in db.execute("SELECT status, COUNT(*) AS n FROM jobs GROUP BY status"):
            counts[row["status"]] = row["n"]

        applied = sum(n for status, n in counts.items() if status != "Wishlist")
        reached_interview = counts["Interview"] + counts["Offer"]
        interview_rate = round(100 * reached_interview / applied) if applied else 0

        monthly = db.execute(
            """SELECT substr(date_applied, 1, 7) AS month, COUNT(*) AS n
               FROM jobs
               WHERE date_applied IS NOT NULL AND status != 'Wishlist'
               GROUP BY month ORDER BY month"""
        ).fetchall()

        active = db.execute(
            "SELECT * FROM jobs WHERE status IN (?, ?) ORDER BY updated_at",
            ACTIVE_STATUSES,
        ).fetchall()
        follow_ups = [job for job in active if needs_follow_up(job)]

        return render_template(
            "stats.html",
            status_counts=[counts[s] for s in STATUSES],
            applied=applied,
            interview_rate=interview_rate,
            offers=counts["Offer"],
            months=[row["month"] for row in monthly],
            month_counts=[row["n"] for row in monthly],
            follow_ups=follow_ups,
        )

    # ---------- JSON API (used by the board's drag and drop) ----------

    @app.route("/api/jobs/<int:job_id>/status", methods=["POST"])
    def update_status(job_id):
        get_job(job_id)
        payload = request.get_json(silent=True) or {}
        status = payload.get("status")
        if status not in STATUSES:
            return jsonify(error="Invalid status."), 400
        db = get_db()
        db.execute(
            "UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?",
            (status, today(), job_id),
        )
        db.commit()
        return jsonify(id=job_id, status=status)

    return app


if __name__ == "__main__":
    # Port 5000 is used by AirPlay Receiver on macOS, so default to 5001.
    create_app().run(debug=True, port=int(os.environ.get("PORT", 5001)))
