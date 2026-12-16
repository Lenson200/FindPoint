# FindPoint backend

Production-structured Django backend exposing a JSON REST-style API at `/api/v1/`.
It deliberately uses Django's built-in request handling rather than Django REST
Framework, keeping dependencies small.

## Setup

Python 3.11 or newer is recommended.

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Export the values from .env using your deployment's environment manager.
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The Django admin is available at `/findpoint-admin-9e7c2d4a81b6f305c2a94e71/`
by default. Set `DJANGO_ADMIN_PATH` to another single path segment to customize
it in each environment. This private-looking route is not an authentication
control; Django staff credentials are still required.

## Configuration

MySQL is the default (`mysql://localhost/findpoint`). Create the database and
a MySQL user for local development, or set `DATABASE_URL` to your MySQL
connection URL; `mysqlclient` is included. With `DJANGO_DEBUG=true`, if MySQL cannot
be reached at startup, a warning is logged and that process
uses `backend/db.sqlite3` until restarted. Different processes may therefore
use different databases. SQLite is a separate database: data
is not synchronized or migrated between it and MySQL. Run migrations
against the selected database. Connection failures after startup do not trigger
a switch. With `DJANGO_DEBUG=false`, MySQL connection errors are not
silently bypassed. Set `DATABASE_URL=sqlite:///db.sqlite3` to select SQLite
explicitly. Production should set a unique
`DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, exact `DJANGO_ALLOWED_HOSTS`,
`CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS`. HTTPS security headers and
secure cookies are enabled when debug mode is off. The supplied fallback secret
is for local development only.

The app does not read `.env` files itself; inject these variables with the
environment manager provided by your platform.

## JSON API

| Endpoint | Methods | Purpose |
| --- | --- | --- |
| `/api/v1/accounts/register/` | POST | Create customer account and session |
| `/api/v1/accounts/login/` | POST | Session login |
| `/api/v1/accounts/logout/` | POST | Session logout |
| `/api/v1/accounts/me/` | GET | Current customer profile |
| `/api/v1/categories/` | GET | Wholesale categories |
| `/api/v1/products/` | GET | Filter with `category`, `wholesale`, and `q` |
| `/api/v1/products/<slug>/` | GET | Product detail |
| `/api/v1/prices/mine/` | GET | Customer-specific active price tiers |
| `/api/v1/enquiries/` | POST | Unified public website enquiry with department routing |
| `/api/v1/contact/` | POST | General enquiry |
| `/api/v1/quotations/` | POST | Quotation request |
| `/api/v1/suppliers/` | POST | Supplier registration request |
| `/api/v1/enquiry-routes/` | GET | Current routing destinations |
| `/api/v1/events/` | POST | Event booking |
| `/api/v1/consultations/` | POST | Consultation appointment |
| `/api/v1/orders/` | GET | Authenticated customer's orders |
| `/api/v1/orders/<reference>/track/` | GET | Tracking by owner or guest email |

Write requests accept JSON. Dates use `YYYY-MM-DD`; appointment times accept
ISO-8601 values such as `2030-05-20T14:00:00Z`. Session-authenticated API writes
remain protected by Django CSRF middleware. Clients should first obtain a CSRF
token using their normal Django integration and send it as `X-CSRFToken`.

Enquiries are automatically assigned a reference and route. Routing defaults can
be overridden with the `ENQUIRY_ROUTES` Django setting (including
deployment-specific values loaded by a settings extension).

Orders, products, categories, customer price rules, enquiries, suppliers, event
bookings, and consultations are managed through the Django admin.

## Tests

```bash
python manage.py test
```

