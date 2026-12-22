# Deploy Find Point on Google Cloud

This guide uses Cloud Run for the frontend and backend, Cloud SQL for MySQL,
and a global external Application Load Balancer. The canonical website is
`https://www.findpointco.com`; the API is served at
`https://www.findpointco.com/api/v1/`. Serving both on the same origin allows
the operations dashboard's session and CSRF cookies to work.

These resources incur charges, including Cloud SQL and the load balancer even
when the website is idle. Set a budget and review the pricing calculator before
creating them. The steps below create real, public infrastructure only when
you run them; none has been created by this repository.

For the consolidated copy/paste command sequence, see
[Deployment Guide Commands](./DEPLOYMENT_GUIDE_COMMANDS.md).

## 1. Create a Google Cloud project

1. Sign in to the [Google Cloud Console](https://console.cloud.google.com/).
   Create a project and attach a billing account.
2. Select a region for both Cloud Run and Cloud SQL. Choose one near your users
   that supports the services you need.
3. In **APIs & Services > Library**, enable Cloud Run Admin, Cloud Build,
   Artifact Registry, Cloud SQL Admin, Secret Manager, and Compute Engine APIs.
4. In **Billing > Budgets & alerts**, create a budget and alerts. Budgets alert
   you but do not automatically cap spending.
5. Install and authenticate the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
   and Docker. Set your project:

   ```bash
   gcloud auth login
   gcloud config set project findpoint-516520
   ```

   This deployment uses project `findpoint-516520` and region `me-central1`.
   Create a Docker repository named `findpoint` in
   **Artifact Registry > Repositories**, in that region, then run:

   ```bash
   gcloud config set project findpoint-516520
   gcloud config set run/region me-central1
   gcloud auth configure-docker me-central1-docker.pkg.dev
   ```

## 2. Create MySQL and secrets

1. The existing instance is `findpoint1`, running `MYSQL_8_4` in
   `me-central1-b`. Confirm it and its connection name:

   ```bash
   gcloud sql instances describe findpoint1 \
     --project=findpoint-516520 \
     --format="table(name,databaseVersion,region,status,connectionName)"
   ```

   Create a database named `findpoint` if it does not already exist, and list
   the dedicated database user to use:

   ```bash
   gcloud sql databases list \
     --instance=findpoint1 \
     --project=findpoint-516520
   gcloud sql users list \
     --instance=findpoint1 \
     --project=findpoint-516520
   ```

2. The instance connection name is
   `findpoint-516520:me-central1:findpoint1`. For Cloud Run, use the Cloud SQL
   connection rather than the public IP. Its Unix socket is mounted at
   `/cloudsql/findpoint-516520:me-central1:findpoint1`.
3. In **Security > Secret Manager**, create `findpoint-django-secret` with a
   unique, random Django secret key, and `findpoint-database-url` with a URL:

   ```text
   mysql://DB_USER:URL_ENCODED_PASSWORD@localhost/findpoint?unix_socket=%2Fcloudsql%2Ffindpoint-516520%3Ame-central1%3Afindpoint1
   ```

   URL-encode special characters in the username and password. The existing
   `findpoint-django-secret` should remain only for `DJANGO_SECRET_KEY`. Create
   or update the separate database URL secret with the Secret Manager console
   or a secure shell prompt so that the password is not saved in command
   history:

   ```bash
   read -rsp "MySQL database URL: " FINDPOINT_DATABASE_URL; echo
   printf '%s' "$FINDPOINT_DATABASE_URL" | gcloud secrets create \
     findpoint-database-url \
     --project=findpoint-516520 \
     --replication-policy=automatic \
     --data-file=- &&
   unset FINDPOINT_DATABASE_URL
   ```

   If the secret already exists, add a version instead:

   ```bash
   read -rsp "MySQL database URL: " FINDPOINT_DATABASE_URL; echo
   printf '%s' "$FINDPOINT_DATABASE_URL" | gcloud secrets versions add \
     findpoint-database-url \
     --project=findpoint-516520 \
     --data-file=- &&
   unset FINDPOINT_DATABASE_URL
   ```

   Do not put the database URL in source control, `.env.example`, deployment
   arguments, or persistent shell history.
4. Create a dedicated service account for the backend and migration job. Grant
   it **Cloud SQL Client** and **Secret Manager Secret Accessor** on the
   required secrets. Set that identity on the backend service and migration job.
   See [Cloud Run and Cloud SQL](https://cloud.google.com/sql/docs/mysql/connect-run).

## 3. Build and deploy the backend

Run from the repository root. Replace the `SERVICE_ACCOUNT_EMAIL` placeholder.
The backend listens on port 8000.

```bash
gcloud builds submit backend \
  --project=findpoint-516520 \
  --tag me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest
gcloud run deploy findpoint-api \
  --project=findpoint-516520 \
  --image me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest \
  --region me-central1 \
  --port 8000 \
  --service-account SERVICE_ACCOUNT_EMAIL \
  --set-cloudsql-instances findpoint-516520:me-central1:findpoint1 \
  --set-env-vars "DJANGO_DEBUG=false,DJANGO_ALLOWED_HOSTS=findpointco.com,www.findpointco.com,findpoint-api-64556029925.me-central1.run.app,CORS_ALLOWED_ORIGINS=https://www.findpointco.com,CSRF_TRUSTED_ORIGINS=https://www.findpointco.com" \
  --set-secrets "DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest" \
  --allow-unauthenticated
```

Configure the production SMTP host, port, credentials, TLS mode and sender in
Cloud Run so staff password-reset emails can be delivered. Store SMTP
credentials in Secret Manager. For Gmail, `findpoint-smtp-password` must contain
a Google account app password, not the normal account password. Set
`STAFF_PASSWORD_RESET_URL` to the private
operations URL. Password reset links expire after one hour and work once.
Set `DJANGO_ADMIN_PATH` to the single path segment for Django Admin (for
example, `findpoint-admin-9e7c2d4a81b6f305c2a94e71`) and route that path and
its `/*` subpaths to the backend in the load balancer. The route is not a
replacement for staff authentication.

In Cloud Run, confirm the service's **Cloud SQL connections** includes the
instance. Production must use `DJANGO_DEBUG=false`: it will not fall back to
SQLite if MySQL is unavailable. Django serves collected admin static files
through WhiteNoise.

Create and execute a migration job using the same image, service account,
database connection and secrets. Run it before directing live traffic to a new
release:

```bash
gcloud run jobs create findpoint-migrate \
  --project=findpoint-516520 \
  --image me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest \
  --region me-central1 \
  --service-account SERVICE_ACCOUNT_EMAIL \
  --set-cloudsql-instances findpoint-516520:me-central1:findpoint1 \
  --set-env-vars "DJANGO_DEBUG=false" \
  --set-secrets "DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest" \
  --command python --args manage.py,migrate,--noinput
gcloud run jobs execute findpoint-migrate \
  --project=findpoint-516520 \
  --region me-central1 \
  --wait
```

On later releases, update the existing job's image and execute it again. Create
individual staff accounts through a secure administrative procedure. For an
initial account, create a separate Cloud Run job using the migration job's
image, database connection, service account and secrets. Set its command to
`python` and its arguments to `manage.py createsuperuser --noinput`. Set
`DJANGO_SUPERUSER_USERNAME` and `DJANGO_SUPERUSER_EMAIL` as environment
variables, and supply `DJANGO_SUPERUSER_PASSWORD` from a separate Secret Manager
secret. Execute the job once, verify the account, and remove that temporary
job and secret when no longer needed. Never put passwords in URLs, commands,
source control or image build arguments.

## 4. Build and deploy the frontend

The `NEXT_PUBLIC_*` values are embedded **when the image is built**, not when
Cloud Run starts. Pick a private, non-guessable operations route; the route is
not authentication and staff login remains required. This deployment uses
`/findpoint-ops-744111c5934cd4da99504b2b`. Supply a GA4 measurement ID
separately if you use Analytics.

```bash
docker build frontend \
  --build-arg NEXT_PUBLIC_API_URL=https://www.findpointco.com/api/v1 \
  --build-arg NEXT_PUBLIC_SITE_URL=https://www.findpointco.com \
  --build-arg NEXT_PUBLIC_WHATSAPP_NUMBER=97450419367 \
  --build-arg NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b \
  --tag me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest
docker push me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest
gcloud run deploy findpoint-web \
  --project=findpoint-516520 \
  --image me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest \
  --region me-central1 --port 3000 --allow-unauthenticated
```

Changing these public values requires rebuilding and redeploying the image.
The custom staff workspace is then available at
`https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b`;
`/operations` remains an internal rewrite destination rather than a public URL.

## 5. Connect your external DNS to Google Cloud

1. In Google Cloud, reserve a **global static external IPv4 address** in
   **VPC network > IP addresses**. Keep the assigned IP.
2. In **Network services > Load balancing**, create a **global external
   Application Load Balancer**. Create one serverless network endpoint group
   (NEG) for each Cloud Run service, in the same region as the service, and a
   backend service for each NEG.
3. Configure the host `www.findpointco.com` and route `/api/v1` and
   `/api/v1/*`, the configured `DJANGO_ADMIN_PATH` and its `/*` subpaths,
   `/customer/preorders` and `/customer/preorders/*`, `/preorders` and
   `/preorders/*` (legacy redirects), and `/static/*` to the backend.
   The Next.js service also proxies both pre-order namespaces server-side, so
   customers retain the canonical public hostname even before the URL-map
   path rules are updated.
   Route all other paths, including `/api/client-errors`, to the frontend.
4. Configure an HTTPS frontend on port 443 using the reserved IP and a
   Google-managed certificate for `www.findpointco.com`. Configure HTTP port
   80 to redirect to HTTPS. Google's
   [load balancer setup guide](https://cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless)
   has the current console steps. Cloud Run's direct domain mapping is a
   limited-availability preview and is not recommended by Google for production.
5. At the platform managing your domain's DNS, add or update the `www` **A**
   record to the reserved load-balancer IPv4 address. If an incompatible
   `www` CNAME or old A/AAAA records exist, coordinate their replacement with
   your DNS provider; an old AAAA record can break IPv6 validation. Do not
   remove your existing MX, SPF, DKIM, DMARC, or other email records.
   If you do not know the DNS provider, look up the domain's authoritative
   nameservers or ask your domain registrar.
6. Wait for DNS propagation and the certificate to become **Active**. Test
   `https://www.findpointco.com` and
   `https://www.findpointco.com/api/v1/`. The bare domain is not configured by
   these steps; if desired, configure a separate HTTPS redirect from
   `findpointco.com` to `www.findpointco.com`.
7. Once routing works, restrict both Cloud Run services' ingress to **internal
   and Cloud Load Balancing** to prevent bypassing the load balancer. Add a
   Cloud Armor rate-limit policy, particularly for `/api/client-errors`, before
   going live. Review the impact on any other integrations first.

Do not delete or overwrite DNS records blindly: changing website DNS can
interrupt existing services, and email depends on its own records.

## 6. Verify Google Search Console

1. Open [Google Search Console](https://search.google.com/search-console/) and
   add a **Domain** property for `findpointco.com` (without `www` or `https`).
2. Copy the `google-site-verification` TXT value Google provides. Add it at the
   DNS provider, normally with host `@` (some providers use a blank host).
   Keep existing TXT records; multiple TXT records can coexist.
3. Return to Search Console and click **Verify**. DNS propagation can take time;
   leave the verification record in place.
4. After the site is live, open **Sitemaps** and submit
   `https://www.findpointco.com/sitemap.xml`. Check the sitemap and
   `https://www.findpointco.com/robots.txt` in a browser first.
5. Use **URL inspection** on the homepage and request indexing. Google decides
   whether and when to index; submitting a sitemap does not guarantee inclusion.

See Google's [ownership verification instructions](https://support.google.com/webmasters/answer/9008080)
and [sitemap guidance](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap).

## 7. Check the release and logs

1. Test the website, enquiry submission, catalogue, staff login, staff changes,
   mobile layout, and HTTPS. Verify data in MySQL and restore-test backups.
2. In **Logging > Logs Explorer**, select the relevant Cloud Run service.
   Application entries with `event=django_request_error` record backend HTTP
   failures, `event=backend_error` records other Python logger errors, and
   `event=client_error` records browser error categories. Browser
   reporting is best-effort, limited per page session, and sends no exception
   text, request body, credentials, or URL. It cannot capture every error,
   including failures before JavaScript loads or a blocked reporting request.
3. Review access controls, retention, alerting and costs for Cloud Logging.
   Google Cloud request logs and other libraries may contain URLs or other
   details; review their settings separately. The current tracking API sends
   email in a query string, so protect access to request logs accordingly.
4. Enquiries are stored and assigned a routing address; that does not by itself
   send email. Configure and test a separate notification mechanism if needed.
5. Uploaded media needs persistent storage such as Cloud Storage; Cloud Run's
   container filesystem is not persistent. Create a private bucket for
   pre-order acceptance evidence, grant the backend runtime service account
   object access, and set `GS_BUCKET_NAME` on `findpoint-api`. The application
   then stores signed quotations and PO/LPO uploads with
   `GoogleCloudStorage`.

## 8. Upload the latest release to GitHub and redeploy

Run all commands from the repository root. Replace `Presell` below with the
branch connected to the production Cloud Build trigger if a different branch is
used.

### Step 1: Confirm the release branch and environment

```bash
git branch --show-current
git remote -v
gcloud config get-value project
gcloud config get-value run/region
```

Expected values:

- Branch: `Presell` (or the configured production deployment branch).
- Remote: `origin` pointing to `https://github.com/Lenson200/FindPoint`.
- Project: `findpoint-516520`.
- Region: `me-central1`.

If needed, select the project and region:

```bash
gcloud config set project findpoint-516520
gcloud config set run/region me-central1
```

### Step 2: Review the files and do not commit secrets

```bash
git status --short
git diff --check
git diff --stat
git diff
```

Confirm that real SMTP passwords, database URLs, service-account keys, access
tokens, downloaded credentials, and populated `.env` files are absent. Only
`.env.example` files may be committed. The SMTP password belongs in Secret
Manager, not in GitHub or `cloudbuild.yaml`.

### Step 3: Run the backend validation

```bash
cd backend
python manage.py test apps.preorders.tests.test_workflow -v 1
python manage.py check
cd ..
```

Both commands must finish successfully. The expected preorder result is all
tests passing with no Django system-check issues.

### Step 4: Build the frontend

```bash
cd frontend
npm ci
npm run build
cd ..
```

The build must complete without TypeScript or Next.js build errors.

### Step 5: Commit all intended release files

First review the file list again:

```bash
git status --short
```

Stage and commit the implementation, routing, configuration, test, and
documentation changes:

```bash
git add PROJECT_FEATURES.md backend cloudbuild.yaml docs frontend
git diff --cached --check
git diff --cached --stat
git commit \
  -m "Fix quotation delivery and canonical preorder routing" \
  -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

If Git reports that an existing local change is unrelated, remove only that
specific file from staging with `git restore --staged <path>` before committing.

### Step 6: Push the release to GitHub

```bash
git push origin Presell
```

If this branch is not the production trigger branch, replace `Presell` in the
push command. Push only a branch or pull request intended for production.

### Step 7: Confirm the Cloud Build deployment

If a GitHub push trigger is configured for the branch, open:

```text
https://console.cloud.google.com/cloud-build/builds?project=findpoint-516520
```

Wait for every `cloudbuild.yaml` step to succeed:

1. Build and push the backend and frontend images.
2. Update and execute the `findpoint-migrate` job.
3. Deploy `findpoint-api`.
4. Deploy `findpoint-web`.

If no push trigger is configured, submit the current commit manually:

```bash
RELEASE_SHA="$(git rev-parse HEAD)"
gcloud builds submit \
  --project=findpoint-516520 \
  --config=cloudbuild.yaml \
  --substitutions="COMMIT_SHA=${RELEASE_SHA}" \
  .
```

Do not run the trigger and the manual submission for the same commit unless a
second deployment is intentionally required.

The Cloud Build environment-variable argument uses `^|^` as gcloud's custom
delimiter. Do not replace `|` with commas because values such as
`DJANGO_ALLOWED_HOSTS` contain commas themselves.

The Cloud Build deployment intentionally does not recreate the SMTP secret
mapping because secret permission failures can block every revision. Create the
mapping once outside Cloud Build:

```bash
gcloud run services update findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --update-secrets=DJANGO_EMAIL_HOST_PASSWORD=findpoint-smtp-password:latest
```

Cloud Build preserves that secret mapping when it deploys later images. Confirm
that `findpoint-smtp-password` is active and that the Cloud Run runtime service
account can access it. The secret value must be a Gmail app password, not the
normal account password.

### Step 8: Verify the deployed revisions

```bash
gcloud run services describe findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format='yaml(status.latestReadyRevisionName,status.url)'

gcloud run services describe findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format='yaml(status.latestReadyRevisionName,status.url)'
```

Confirm that the displayed revisions are ready and correspond to the new
deployment.

### Step 9: Test every public preorder route

Run:

```bash
curl -I https://www.findpointco.com/customer/preorders/
curl -I https://www.findpointco.com/customer/preorders
curl -I https://www.findpointco.com/api/v1/categories/
curl -I https://www.findpointco.com/customer/preorders/operations/
curl -I https://www.findpointco.com/preorders/
```

Expected results:

- `/customer/preorders/` and `/customer/preorders` return the customer shipment
  page without a frontend `308` followed by a `404`.
- Nested paths such as `/customer/preorders/shipments/1/` return `200` directly.
  They must not enter a repeating redirect loop between the frontend proxy and
  Django.
- `/api/v1/categories/` returns the backend API response.
- `/customer/preorders/operations/` redirects to staff authentication when
  unauthenticated.
- `/preorders/` permanently redirects to `/customer/preorders/`.
- No customer URL or redirect contains the `run.app` hostname.

### Step 10: Test the complete customer workflow

1. Open `https://www.findpointco.com/customer/preorders/`.
2. Select an open shipment and create a test quotation.
3. Edit the quantities and confirm capacity decreases or increases correctly.
4. Generate the quotation PDF.
5. Confirm the quotation remains available if email delivery fails.
6. Confirm the generated email contains a
   `https://www.findpointco.com/customer/preorders/quotations/...` link.
7. Upload a signed quotation or PO and submit acceptance.
8. Sign in to operations and open the quotation.
9. Download the acceptance document and confirm it opens correctly.
10. Confirm all browser URLs remain under `www.findpointco.com`.

### Step 11: Check production logs

```bash
gcloud logging read \
  'resource.type="cloud_run_revision" AND resource.labels.service_name="findpoint-api"' \
  --project=findpoint-516520 \
  --limit=50 \
  --freshness=30m \
  --format='table(timestamp,severity,textPayload,jsonPayload.exception,jsonPayload.status)'
```

Check for new `DisallowedHost`, SMTP authentication, PDF-generation, Cloud
Storage permission, or missing-object errors. Existing events from before the
deployment do not indicate that the new revision is failing.

Browser-side failures are logged by `/api/client-errors` as structured
`client_error` events. Review them separately from backend failures:

```bash
gcloud logging read \
  'resource.type="cloud_run_revision" AND resource.labels.service_name="findpoint-web" AND jsonPayload.event="client_error"' \
  --project=findpoint-516520 \
  --limit=50 \
  --freshness=30m
```

For a failed Cloud Build, inspect the exact failed step before redeploying:

```bash
gcloud builds log BUILD_ID \
  --project=findpoint-516520
```

Replace `BUILD_ID` with the failed ID, for example
`ab6ece78-a4e6-4bd1-ac0a-346e4c2a40f8`. Correct the reported build/deploy step
first; do not repeatedly submit identical builds.

### Step 12: Complete the release

Record the Git commit, Cloud Build ID, both ready Cloud Run revisions, and the
date in the release notes. If all Step 9-11 tests pass, direct customers to:

```text
https://www.findpointco.com/customer/preorders/
```
