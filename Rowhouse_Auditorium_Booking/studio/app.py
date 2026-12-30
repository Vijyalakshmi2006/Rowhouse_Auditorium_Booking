"""Local multi-user app. Start with python app.py."""

import os, secrets, sqlite3, re, time, io, csv
from datetime import datetime
from pathlib import Path
from flask import (
    Flask,
    g,
    session,
    request,
    render_template,
    abort,
    redirect,
    flash,
    Response,
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
root = Path(__file__).parent
key = root / ".session-key"
if not key.exists():
    key.write_text(secrets.token_hex(32))
app.config.update(
    SECRET_KEY=key.read_text(),
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=65000,
    DATABASE=root / "local.sqlite3",
)


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"], timeout=8)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close(error):
    if "db" in g:
        g.db.close()


def init():
    with app.app_context():
        db().executescript(
            "CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT UNIQUE COLLATE NOCASE,password TEXT,staff INTEGER);"
            + SCHEMA
        )


def query(sql, *args):
    return db().execute(sql, args)


def one(sql, *args):
    return query(sql, *args).fetchone()


def field(name, limit=100):
    value = request.form.get(name, "").strip()
    if not 0 < len(value) <= limit:
        abort(400)
    return value


def back(message, url="/"):
    flash(message)
    return redirect(url)


@app.before_request
def protect():
    if request.endpoint == "static":
        return
    g.token = session.setdefault("csrf", secrets.token_urlsafe())
    if request.method == "POST" and not secrets.compare_digest(
        request.form.get("csrf", "").encode(), g.token.encode()
    ):
        abort(403)
    g.user = one("SELECT id,name,staff FROM users WHERE id=?", session.get("id"))
    if not g.user and request.endpoint not in ("auth", "join"):
        return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def auth():
    if request.method == "GET":
        return render_template("login.html", title=TITLE)
    name = field("name", 32)
    password = request.form.get("password", "")
    if not re.fullmatch("[A-Za-z0-9._-]{3,32}", name):
        return back(
            "Use 3–32 letters, numbers, dots, underscores or hyphens.", "/login"
        )
    if request.form.get("mode") == "register":
        if not 8 <= len(password) <= 128:
            return back("Choose a password of 8–128 characters.", "/login")
        digest = generate_password_hash(password)
        try:
            with db():
                query(
                    "INSERT INTO users(name,password,staff) SELECT ?,?,NOT EXISTS(SELECT 1 FROM users)",
                    name,
                    digest,
                )
        except sqlite3.IntegrityError:
            return back("Username already in use.", "/login")
    user = one("SELECT * FROM users WHERE name=?", name)
    if not user or not check_password_hash(user["password"], password):
        return back("Check your username and password.", "/login")
    dest = session.get("dest", "/")
    session.clear()
    session["id"] = user["id"]
    return redirect(dest)


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/login")


def export(rows):
    out = io.StringIO()
    writer = csv.writer(out)
    for row in rows:
        writer.writerow(
            [
                (
                    "'" + v
                    if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                    else v
                )
                for v in row
            ]
        )
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="report.csv"'},
    )


TITLE = "Rowhouse"
SCHEMA = """
CREATE TABLE IF NOT EXISTS shows(id INTEGER PRIMARY KEY,title TEXT,starts TEXT,venue TEXT);
CREATE TABLE IF NOT EXISTS tickets(show INTEGER REFERENCES shows,seat TEXT,person INTEGER REFERENCES users,receipt TEXT,PRIMARY KEY(show,seat));
"""
SEATS = [r + str(i) for r in "ABCDEFGHIJ" for i in range(1, 11)]


@app.get("/")
def home():
    shows = query("SELECT * FROM shows ORDER BY starts").fetchall()
    current = one(
        "SELECT * FROM shows WHERE id=?",
        request.args.get("show", shows[0]["id"] if shows else 0),
    )
    taken = (
        {
            x["seat"]
            for x in query("SELECT seat FROM tickets WHERE show=?", current["id"])
        }
        if current
        else set()
    )
    tickets = query(
        'SELECT title,starts,venue,receipt,group_concat(seat,", ") seats FROM tickets JOIN shows ON shows.id=show WHERE person=? GROUP BY receipt ORDER BY starts',
        g.user["id"],
    ).fetchall()
    return render_template(
        "home.html",
        title=TITLE,
        shows=shows,
        current=current,
        taken=taken,
        tickets=tickets,
        seats=SEATS,
        now=datetime.now().isoformat(),
    )


@app.post("/show")
def create():
    if not g.user["staff"]:
        abort(403)
    starts = field("starts")
    try:
        if datetime.fromisoformat(starts) <= datetime.now():
            raise ValueError
    except (ValueError, TypeError):
        return back("Pick a future show time.")
    with db():
        i = query(
            "INSERT INTO shows(title,starts,venue) VALUES(?,?,?)",
            field("title"),
            starts,
            field("venue"),
        ).lastrowid
    return redirect("/?show=" + str(i))


@app.post("/book/<int:i>")
def book(i):
    chosen = request.form.getlist("seat")
    if not 1 <= len(chosen) <= 6 or not set(chosen) <= set(SEATS):
        return back("Choose 1 to 6 seats.")
    receipt = secrets.token_hex(6).upper()
    try:
        with db():
            query("BEGIN IMMEDIATE")
            if not one(
                "SELECT id FROM shows WHERE id=? AND starts>?",
                i,
                datetime.now().isoformat(),
            ):
                return back("Show unavailable.")
            for seat in chosen:
                query(
                    "INSERT INTO tickets VALUES(?,?,?,?)",
                    i,
                    seat,
                    g.user["id"],
                    receipt,
                )
    except sqlite3.IntegrityError:
        return back("A seat was just booked. Choose again.", "/?show=" + str(i))
    return back("Booking confirmed · " + receipt, "/?show=" + str(i))


@app.post("/cancel/<receipt>")
def cancel(receipt):
    with db():
        if not query(
            "DELETE FROM tickets WHERE receipt=? AND person=? AND show IN (SELECT id FROM shows WHERE starts>?)",
            receipt,
            g.user["id"],
            datetime.now().isoformat(),
        ).rowcount:
            abort(403)
    return back("Booking cancelled.")


if __name__ == "__main__":
    init()
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=5012)
