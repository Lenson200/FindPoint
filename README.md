# Find Point Trading & Services

A bilingual digital business platform for a Qatar-based diversified company spanning wholesale trading, strategic sourcing, events and management consultancy.

## Platform

- **Frontend:** Next.js 15, React 19 and TypeScript
- **Backend:** Django
- **Development database:** MySQL, with a separate SQLite fallback if unavailable at startup
- **Production database path:** MySQL via `DATABASE_URL`
- **Target hosting:** Google Cloud Platform

## Quick start

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`.

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The API starts at `http://localhost:8000/api/` and Django admin at `http://localhost:8000/admin/`.

## Operations dashboard

The staff-only operations workspace is served at the route set by
`NEXT_PUBLIC_ADMIN_ROUTE`. The production portal is available at
`https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b`. It always
requires Django staff credentials and does not place passwords in URLs. Create
an account with `python manage.py createsuperuser`, or assign the staff flag and
permissions to an approved employee. Do not use Django Admin as a substitute
for the custom operations workspace.

## Project areas

- `frontend/` — bilingual corporate site, service pages, wholesale catalogue, portals, forms and SEO
- `backend/` — enquiry routing, catalogues, pricing, accounts, order tracking and administration
- `PROJECT_FEATURES.md` — living feature, functionality and release ledger

## Production configuration

Replace all `.env.example` placeholders before publishing. Production must configure:

- Official company phone, WhatsApp number, email and map pin
- `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_GA_ID`
- Django `SECRET_KEY`, trusted domains, CORS/CSRF origins and allowed hosts
- A MySQL `DATABASE_URL` and automated backups
- Google Search Console domain verification

See the release and deployment checklists in [PROJECT_FEATURES.md](./PROJECT_FEATURES.md).
