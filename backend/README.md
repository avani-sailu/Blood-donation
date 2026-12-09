# BloodConnect – Django backend

The BloodConnect prototype (static HTML + `localStorage`) served by Django, with a real
database, authentication and the full **Request → Accept → Select donor → Message → Complete**
workflow from the PRD.

## Run it

Requires Python 3.9+ (Django 4.2 LTS).

```bash
cd backend
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python manage.py migrate
./venv/bin/python manage.py seed_demo          # six demo accounts, password Demo@1234
./venv/bin/python manage.py runserver          # http://127.0.0.1:8000/
```

| Command | What it does |
| --- | --- |
| `manage.py seed_demo` | Creates the prototype's demo accounts with requests, chats, notifications and donation history (skips if they exist). |
| `manage.py seed_demo --reset` | Deletes the demo accounts (and everything they own) and recreates them. Other accounts are untouched. |
| `manage.py test` | Runs the test suite (88 tests). |
| `manage.py createsuperuser` | Creates an admin account (email + full name + password). |

Demo accounts (all `Demo@1234`): `john@example.com` (requester + donor), `sarah@example.com`,
`david@example.com`, `vikram@example.com` (donors), `priya@example.com` (requester),
`admin@bloodconnect.org` (administrator). With `DEBUG` on, the login page has 1-click demo buttons.

Password-reset emails are printed to the `runserver` console in development.

### Settings via environment

| Variable | Default | Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | dev key | **Set in production.** |
| `DJANGO_DEBUG` | `1` | `0` in production (also hides demo buttons and "Reset Demo Database"). |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated. |
| `DJANGO_EMAIL_BACKEND` | console backend | e.g. `django.core.mail.backends.smtp.EmailBackend` plus the usual `EMAIL_*` settings. |

## Layout

| Path | Contents |
| --- | --- |
| `bloodconnect/` | Settings, root URLs, shared choices (`BloodGroup`), nav-badge context processor, test factories. |
| `accounts/` | Custom `User` (email login, phone, blood group, location, role, avatar), email-**or-phone** auth backend, signup/login/logout/profile, `seed_demo` command. |
| `donors/` | `DonorProfile` (availability, totals), `DonationHistory`, `DonationInterest`; Find Donors, donor profile, availability posts. |
| `blood_requests/` | `BloodRequest`, `Acceptance`; landing page, dashboard, feed, detail, my/accepted requests. **`services.py` holds every workflow rule**; `sample_data.py` the demo data. |
| `notifications/` | `Notification` + `notify()` helper; list, mark read, mark all, delete. |
| `messaging/` | `Conversation`, `Message`; inbox, start chat, send (JSON or form), poll. `services.py` holds who-may-chat rules. |
| `adminpanel/` | `Report`; admin dashboard (stats, status override, donor availability, user removal, reports). |
| `templates/` | `base.html`, `app_base.html` (sidebar pages), `container_base.html` (top-nav pages), one folder per app. |
| `static/` | The prototype's CSS/images unchanged, plus `css/app.css`; JS reduced to UI behaviour. |

## Pages and URLs

| URL | Page (prototype file) | PRD module |
| --- | --- | --- |
| `/` | Landing (`index.html`) – live statistics | 1 |
| `/accounts/signup/` | Registration (`signup.html`) | 2 |
| `/accounts/login/` | Login by email or phone (`login.html`) | 3 |
| `/password-reset/` … | Forgot password (`forgot-password.html`) – real emailed reset link | 4 |
| `/dashboard/` | User dashboard (`dashboard.html`) | 5 |
| `/requests/new/`, `/requests/<id>/edit/` | Create / edit request (`create-request.html`) | 6 |
| `/requests/` | Blood request feed with search + filters (`blood-requests.html`) | 7 |
| `/requests/<id>/` | Details, accept popup, donor selection, report (`request-details.html`) | 8, 11 |
| `/requests/mine/` | My requests with status tabs (`my-requests.html`) | 9 |
| `/requests/accepted/` | Requests I accepted + donation records (`accepted-requests.html`) | 10 |
| `/donors/` | Find donors + map (`find-donors.html`) | 12 |
| `/donors/<id>/` | Donor profile (`donor-profile.html`) | 12 |
| `/donors/availability/` | Donation interest posts (`donation-interest.html`) | 13 |
| `/notifications/` | Notifications (`notifications.html`) | 14 |
| `/messages/` | Messaging (`messages.html`) | 15 |
| `/accounts/profile/` | Profile, availability, password (`profile.html`) | 16 |
| `/admin-dashboard/` | Admin dashboard (`admin-dashboard.html`) | 17 |
| `/django-admin/` | Django's built-in admin | – |

## Request status rules (PRD §5)

| Action | Who | Allowed when | Result |
| --- | --- | --- | --- |
| Create | any user | – | `Open`; available same-group donors in the same city are notified |
| Accept | registered donor, not the requester, once | `Open` / `Donor Interested`, eligibility ticked | `Donor Interested`; requester notified |
| Withdraw | that donor | acceptance Interested/Selected, request not closed | back to `Donor Interested`/`Open`; requester notified |
| Select donor | requester | `Donor Interested` / `Donor Selected` | `Donor Selected`; chosen and other donors notified |
| Mark In Progress | requester | `Donor Selected` | `In Progress` |
| Mark Completed | requester | not closed | `Completed`; donation recorded in the selected donor's history |
| Cancel | requester | not closed | `Cancelled`; interested donors notified |
| Edit | requester | `Open` / `Donor Interested` | – |
| Override status | admin | any | requester notified |

Messaging opens between a requester and a donor once the donor has accepted the request;
anyone can start a direct chat with a registered donor ("Contact Donor").
