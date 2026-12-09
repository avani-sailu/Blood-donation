# BloodConnect – Blood Donation and Request Management System

**Donate • Help • Save Lives.**

BloodConnect is a web application that connects people who need blood with people who are
willing to donate. It follows a **Request and Accept** workflow:

> Requester creates a blood request → matching donors are notified → donors accept →
> requester selects a donor → both coordinate through messaging → request is marked completed.

Final Year Project – Web Application. Frontend: HTML5, CSS3, vanilla JavaScript.
Backend: Python Django with SQLite.

## Features

- **Accounts** – sign up, log in with email *or* phone number, "remember me", password reset by email,
  profile with picture, password change and donor availability toggle.
- **Blood requests** – create/edit requests with urgency levels, searchable and filterable feed
  (blood group, city, district, urgency, status), request details with contact privacy.
- **Donor acceptance and selection** – donors accept with an eligibility confirmation; the requester
  selects one donor, moves the request to In Progress and marks it Completed (recorded in the
  donor's donation history). Donors can withdraw; requesters can cancel.
- **Find Donors** – filter by blood group, state, district, city and availability, with a donor map
  and public donor profiles.
- **Donation availability posts** – donors publish when and where they can donate.
- **Notifications** – matching requests, donor accepted, donor selected, status changes, new messages,
  completion; read/unread, mark all read, delete.
- **Messaging** – conversations between requesters and donors with unread indicators and live updates.
- **Admin dashboard** – platform statistics, request status monitoring, donor and user management,
  and reported-content moderation.

## Quick start

Requires **Python 3.9 or newer**.

```bash
git clone https://github.com/avani-sailu/Blood-donation.git
cd Blood-donation

python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

cd backend
python manage.py migrate
python manage.py seed_demo          # optional: demo accounts and sample data
python manage.py runserver
```

Open http://127.0.0.1:8000/.

### Demo accounts

After `seed_demo`, every demo account uses the password **`Demo@1234`**:

| Email | Role |
| --- | --- |
| `john@example.com` | Requester and donor |
| `sarah@example.com` | Donor |
| `david@example.com`, `vikram@example.com` | Donors |
| `priya@example.com` | Requester |
| `admin@bloodconnect.org` | Administrator |

In development the login page also shows 1-click demo login buttons.
Run `python manage.py seed_demo --reset` to restore the demo data.

### Useful commands (from `backend/`)

| Command | Purpose |
| --- | --- |
| `python manage.py test` | Run the test suite |
| `python manage.py createsuperuser` | Create your own admin account |
| `python manage.py seed_demo --reset` | Recreate the demo accounts and data |

Password-reset emails are printed in the terminal running the server during development.

## Project structure

```
Blood-donation/
├── requirements.txt
├── README.md
├── blood PRD.pdf            # product requirements document
└── backend/                 # Django project
    ├── manage.py
    ├── bloodconnect/        # settings and root URLs
    ├── accounts/            # users, login/signup, profile
    ├── donors/              # donor profiles, donation history, availability posts
    ├── blood_requests/      # requests, acceptances, workflow rules (services.py)
    ├── notifications/       # in-site notifications
    ├── messaging/           # conversations and messages
    ├── adminpanel/          # admin dashboard and reports
    ├── templates/           # HTML templates
    └── static/              # CSS, JavaScript, images
```

See [`backend/README.md`](backend/README.md) for the full URL list, the request status rules and
production settings (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`).

## Technology

- Python 3.9+, Django 4.2 LTS, SQLite
- HTML5, CSS3 and vanilla JavaScript (no frontend frameworks)
- Pillow for profile picture uploads
