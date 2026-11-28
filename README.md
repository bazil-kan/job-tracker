# Job Application Tracker

A web app for keeping track of job applications: where you applied, what stage each one is at, and which ones need a follow-up.

Built with **Python, Flask, SQLite, Bootstrap and Chart.js**.

<!-- Add screenshots here once the app is running, e.g.:
![List view](docs/list.png)
![Kanban board](docs/board.png)
-->

## Features

- **Add, edit and delete applications:** company, role, status, date applied, posting link and notes.
- **Search and filter** by company, role, notes or status.
- **Kanban board:** drag cards between Wishlist → Applied → Interview → Offer → Rejected. Changes are saved instantly through a small JSON API.
- **Stats dashboard:** applications sent, interview rate, offers, and charts by status and by month.
- **Follow-up reminders:** applications with no update for 14 days are highlighted.
- **Input validation** on every form, and a **pytest test suite** covering the routes and API.

## Getting started

Requires Python 3.9 or newer.

```bash
git clone https://github.com/<your-username>/job-tracker.git
cd job-tracker
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5001. The database (`jobs.db`) is created automatically on first run.

## Running the tests

```bash
pytest
```

## Project structure

```
app.py              Flask app: routes, validation, database access
templates/          Jinja2 HTML templates (list, form, board, stats)
static/board.js     Drag-and-drop logic for the Kanban board
static/style.css    Custom styles
tests/test_app.py   Tests for pages, validation and the status API
```

## API

| Method | Endpoint | Body | Description |
|---|---|---|---|
| POST | `/api/jobs/<id>/status` | `{"status": "Interview"}` | Change an application's status |

## Deploying

The app runs on any host that supports Python, such as Render or Railway:

- **Start command:** `gunicorn "app:create_app()"`
- **Environment variables:** set `SECRET_KEY` to a long random string. Set `DATABASE` to a path on a persistent disk so your data survives restarts.

## Roadmap

- User accounts (Flask-Login) so each person sees only their own applications
- CSRF protection on forms (Flask-WTF)
- Interview dates with calendar reminders
- Export to CSV
- Touch-friendly drag and drop on mobile

## License

MIT. See [LICENSE](LICENSE).
