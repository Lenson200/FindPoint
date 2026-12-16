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
  --set-env-vars "DJANGO_DEBUG=false,DJANGO_ALLOWED_HOSTS=www.findpointco.com,CORS_ALLOWED_ORIGINS=https://www.findpointco.com,CSRF_TRUSTED_ORIGINS=https://www.findpointco.com" \
  --set-secrets "DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest" \
  --allow-unauthenticated
```

Configure the production SMTP host, port, credentials, TLS mode and sender in
Cloud Run so staff password-reset emails can be delivered. Store SMTP
credentials in Secret Manager. Set `STAFF_PASSWORD_RESET_URL` to the private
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
   `/preorders` and `/preorders/*`, and `/static/*` to the backend.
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
