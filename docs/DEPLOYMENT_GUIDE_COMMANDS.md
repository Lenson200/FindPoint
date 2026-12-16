# FindPoint deployment commands

This is the command reference for the deployed FindPoint environment:

| Setting | Value |
| --- | --- |
| GCP project | `findpoint-516520` |
| Region | `me-central1` |
| Cloud SQL instance | `findpoint1` |
| Cloud SQL connection name | `findpoint-516520:me-central1:findpoint1` |
| Database | `findpoint` |
| Backend service | `findpoint-api` |
| Frontend service | `findpoint-web` |
| Runtime service account | `findpoint-runner@findpoint-516520.iam.gserviceaccount.com` |
| Artifact Registry repository | `me-central1-docker.pkg.dev/findpoint-516520/findpoint` |
| Domain | `www.findpointco.com` |
| Reserved IP | `8.232.15.52` |

Run the deployment commands from Cloud Shell unless a step says otherwise.
Commands containing `create` are for initial setup; use the corresponding
`update` command for later releases.

## 1. Connect the repository

```bash
cd ~
git clone https://github.com/Lenson200/FindPoint.git
cd FindPoint
git remote -v
git status
```

For an existing clone:

```bash
cd ~/FindPoint
DEPLOY_BRANCH=Presell
git fetch origin "$DEPLOY_BRANCH"
git switch "$DEPLOY_BRANCH"
git pull --ff-only origin "$DEPLOY_BRANCH"
```

Commit source changes from a development checkout before building them in Cloud
Shell:

```bash
cd /workspaces/FindPoint
DEPLOY_BRANCH=Presell
git add .
git commit -m "Configure production deployment"
git push origin "$DEPLOY_BRANCH"
```

Never commit `.env` files, database URLs, passwords, or other secrets.
Replace `Presell` with the exact GitHub branch that contains the update. Cloud
Shell will deploy only that branch; do not pull a different branch into it
before running the regular deployment procedure.

## 2. Select the project and authenticate

```bash
gcloud auth login
gcloud config set project findpoint-516520
gcloud config set run/region me-central1
gcloud auth configure-docker me-central1-docker.pkg.dev
```

Confirm the deployed Cloud SQL instance:

```bash
gcloud sql instances list --project=findpoint-516520

gcloud sql instances describe findpoint1 \
  --project=findpoint-516520 \
  --format="table(name,databaseVersion,region,status,connectionName)"

gcloud sql databases list \
  --instance=findpoint1 \
  --project=findpoint-516520

gcloud sql users list \
  --instance=findpoint1 \
  --project=findpoint-516520
```

The database already exists. Do not recreate it unless it has been deleted.

## 3. Create Artifact Registry and runtime identity

Create the repository once:

```bash
gcloud artifacts repositories create findpoint \
  --project=findpoint-516520 \
  --repository-format=docker \
  --location=me-central1
```

Create the service account once:

```bash
gcloud iam service-accounts create findpoint-runner \
  --project=findpoint-516520 \
  --display-name="FindPoint Cloud Run Runtime"
```

The deployed runtime account is:

```bash
BACKEND_SA=findpoint-runner@findpoint-516520.iam.gserviceaccount.com
```

Grant its runtime permissions:

```bash
gcloud projects add-iam-policy-binding findpoint-516520 \
  --member="serviceAccount:$BACKEND_SA" \
  --role="roles/cloudsql.client"

gcloud projects add-iam-policy-binding findpoint-516520 \
  --member="serviceAccount:$BACKEND_SA" \
  --role="roles/secretmanager.secretAccessor"
```

Allow the deploying account to use the service account:

```bash
gcloud iam service-accounts add-iam-policy-binding "$BACKEND_SA" \
  --project=findpoint-516520 \
  --member="user:findpointcotrading@gmail.com" \
  --role="roles/iam.serviceAccountUser"
```

Verify the permissions:

```bash
gcloud projects get-iam-policy findpoint-516520 \
  --flatten="bindings[].members" \
  --filter="bindings.members:$BACKEND_SA" \
  --format="table(bindings.role)"
```

## 4. Create secrets

List existing secrets:

```bash
gcloud secrets list --project=findpoint-516520
```

The Django secret is `findpoint-django-secret`. The MySQL connection secret is
`findpoint-database-url`.

Build and add the database URL without exposing the password in shell history:

```bash
read -rp "MySQL username: " DB_USER
read -rsp "MySQL password: " DB_PASSWORD; echo
export DB_USER DB_PASSWORD

FINDPOINT_DATABASE_URL=$(python3 -c \
  'import os, urllib.parse; print("mysql://" + urllib.parse.quote(os.environ["DB_USER"], safe="") + ":" + urllib.parse.quote(os.environ["DB_PASSWORD"], safe="") + "@/findpoint?unix_socket=/cloudsql/findpoint-516520:me-central1:findpoint1")')
```

If `findpoint-database-url` does not exist:

```bash
printf '%s' "$FINDPOINT_DATABASE_URL" | \
gcloud secrets create findpoint-database-url \
  --project=findpoint-516520 \
  --replication-policy=automatic \
  --data-file=-
```

If it already exists, add a new version:

```bash
printf '%s' "$FINDPOINT_DATABASE_URL" | \
gcloud secrets versions add findpoint-database-url \
  --project=findpoint-516520 \
  --data-file=-
```

Clear the secret variables:

```bash
unset FINDPOINT_DATABASE_URL DB_USER DB_PASSWORD
```

The resulting URL shape is:

```text
mysql://REAL_USER:URL_ENCODED_PASSWORD@/findpoint?unix_socket=/cloudsql/findpoint-516520:me-central1:findpoint1
```

Do not store literal placeholders such as `DB_USER` or `URL_ENCODED_PASSWORD`
in the secret. Do not add `localhost` when using the Cloud SQL Unix socket.

## 5. Build and deploy the backend

```bash
cd ~/FindPoint

gcloud builds submit backend \
  --project=findpoint-516520 \
  --tag me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest
```

Initial deployment:

```bash
BACKEND_SA=findpoint-runner@findpoint-516520.iam.gserviceaccount.com

gcloud run deploy findpoint-api \
  --project=findpoint-516520 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest \
  --region=me-central1 \
  --port=8000 \
  --service-account="$BACKEND_SA" \
  --add-cloudsql-instances=findpoint-516520:me-central1:findpoint1 \
  --set-env-vars="^|^DJANGO_DEBUG=false|DJANGO_ADMIN_PATH=findpoint-admin-9e7c2d4a81b6f305c2a94e71|DJANGO_ALLOWED_HOSTS=www.findpointco.com,findpoint-api-64556029925.me-central1.run.app|CORS_ALLOWED_ORIGINS=https://www.findpointco.com|CSRF_TRUSTED_ORIGINS=https://www.findpointco.com" \
  --set-secrets="DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest" \
  --allow-unauthenticated
```

## 6. Migrate MySQL

Create the migration job once:

```bash
BACKEND_SA=findpoint-runner@findpoint-516520.iam.gserviceaccount.com

gcloud run jobs create findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest \
  --service-account="$BACKEND_SA" \
  --set-cloudsql-instances=findpoint-516520:me-central1:findpoint1 \
  --set-env-vars="DJANGO_DEBUG=false" \
  --set-secrets="DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest" \
  --command=python \
  --args=manage.py,migrate,--noinput
```

After backend releases, update and execute the existing job:

```bash
gcloud run jobs update findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest \
  --service-account="$BACKEND_SA" \
  --set-cloudsql-instances=findpoint-516520:me-central1:findpoint1 \
  --set-env-vars="DJANGO_DEBUG=false" \
  --set-secrets="DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest" \
  --command=python \
  --args=manage.py,migrate,--noinput

gcloud run jobs execute findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --wait
```

Verify the API:

```bash
curl -i \
  https://findpoint-api-64556029925.me-central1.run.app/api/v1/categories/
```

An initialized empty catalogue returns:

```text
{"results":[]}
```

## 7. Build and deploy the frontend

During initial testing, build against the direct backend URL. For final
load-balancer use, use `https://www.findpointco.com/api/v1`.

```bash
cd ~/FindPoint

docker build frontend \
  --build-arg NEXT_PUBLIC_API_URL=https://www.findpointco.com/api/v1 \
  --build-arg NEXT_PUBLIC_SITE_URL=https://www.findpointco.com \
  --build-arg NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b \
  --tag me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest

docker push \
  me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest

gcloud run deploy findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest \
  --port=3000 \
  --allow-unauthenticated
```

Direct frontend URL:

```text
https://findpoint-web-64556029925.me-central1.run.app
```

`NEXT_PUBLIC_*` values are compiled into the frontend image. Rebuild and deploy
the image whenever they change.

## 8. Create the load balancer

Reserve the global IPv4 address once:

```bash
gcloud compute addresses create findpoint-web-ip \
  --project=findpoint-516520 \
  --global \
  --ip-version=IPV4

gcloud compute addresses describe findpoint-web-ip \
  --project=findpoint-516520 \
  --global \
  --format="value(address)"
```

The reserved address for this deployment is `8.232.15.52`.

Create serverless NEGs:

```bash
gcloud compute network-endpoint-groups create findpoint-web-neg \
  --project=findpoint-516520 \
  --region=me-central1 \
  --network-endpoint-type=serverless \
  --cloud-run-service=findpoint-web

gcloud compute network-endpoint-groups create findpoint-api-neg \
  --project=findpoint-516520 \
  --region=me-central1 \
  --network-endpoint-type=serverless \
  --cloud-run-service=findpoint-api
```

Create backend services:

```bash
gcloud compute backend-services create findpoint-web-backend \
  --project=findpoint-516520 \
  --global \
  --load-balancing-scheme=EXTERNAL_MANAGED

gcloud compute backend-services add-backend findpoint-web-backend \
  --project=findpoint-516520 \
  --global \
  --network-endpoint-group=findpoint-web-neg \
  --network-endpoint-group-region=me-central1

gcloud compute backend-services create findpoint-api-backend \
  --project=findpoint-516520 \
  --global \
  --load-balancing-scheme=EXTERNAL_MANAGED

gcloud compute backend-services add-backend findpoint-api-backend \
  --project=findpoint-516520 \
  --global \
  --network-endpoint-group=findpoint-api-neg \
  --network-endpoint-group-region=me-central1
```

Create the HTTPS URL map:

```bash
gcloud compute url-maps import findpoint-url-map \
  --project=findpoint-516520 \
  --global \
  --source=- <<'EOF'
name: findpoint-url-map
defaultService: https://www.googleapis.com/compute/v1/projects/findpoint-516520/global/backendServices/findpoint-web-backend
hostRules:
- hosts:
  - www.findpointco.com
  pathMatcher: findpoint-paths
pathMatchers:
- name: findpoint-paths
  defaultService: https://www.googleapis.com/compute/v1/projects/findpoint-516520/global/backendServices/findpoint-web-backend
  pathRules:
  - paths:
    - /api/v1
    - /api/v1/*
    - /findpoint-admin-9e7c2d4a81b6f305c2a94e71
    - /findpoint-admin-9e7c2d4a81b6f305c2a94e71/*
    - /preorders
    - /preorders/*
    - /static
    - /static/*
    service: https://www.googleapis.com/compute/v1/projects/findpoint-516520/global/backendServices/findpoint-api-backend
EOF
```

Create the managed certificate, HTTPS proxy, and HTTPS forwarding rule:

```bash
gcloud compute ssl-certificates create findpoint-cert \
  --project=findpoint-516520 \
  --domains=www.findpointco.com \
  --global

gcloud compute target-https-proxies create findpoint-https-proxy \
  --project=findpoint-516520 \
  --url-map=findpoint-url-map \
  --ssl-certificates=findpoint-cert

gcloud compute forwarding-rules create findpoint-https-rule \
  --project=findpoint-516520 \
  --global \
  --address=findpoint-web-ip \
  --target-https-proxy=findpoint-https-proxy \
  --ports=443 \
  --load-balancing-scheme=EXTERNAL_MANAGED
```

Create the HTTP-to-HTTPS redirect:

```bash
gcloud compute url-maps import findpoint-http-redirect \
  --project=findpoint-516520 \
  --global \
  --source=- <<'EOF'
name: findpoint-http-redirect
defaultUrlRedirect:
  httpsRedirect: true
  redirectResponseCode: MOVED_PERMANENTLY_DEFAULT
  stripQuery: false
EOF

gcloud compute target-http-proxies create findpoint-http-proxy \
  --project=findpoint-516520 \
  --url-map=findpoint-http-redirect

gcloud compute forwarding-rules create findpoint-http-rule \
  --project=findpoint-516520 \
  --global \
  --address=findpoint-web-ip \
  --target-http-proxy=findpoint-http-proxy \
  --ports=80 \
  --load-balancing-scheme=EXTERNAL_MANAGED
```

## 9. Configure and verify DNS

At the DNS provider, create or update:

```text
Type: A
Host/Name: www
Value/Answer: 8.232.15.52
TTL: 600
```

Do not create conflicting CNAME, A, or AAAA records for `www`. Do not remove
MX, SPF, DKIM, DMARC, or other unrelated records.

Verify DNS:

```bash
dig +short www.findpointco.com A
```

Expected:

```text
8.232.15.52
```

Check the certificate:

```bash
gcloud compute ssl-certificates describe findpoint-cert \
  --project=findpoint-516520 \
  --global \
  --format="yaml(managed.status,managed.domainStatus)"
```

Wait until it reports `ACTIVE`, then verify:

```bash
curl -I http://www.findpointco.com
curl -i https://www.findpointco.com/
curl -i https://www.findpointco.com/api/v1/categories/
```

Expected behavior:

- HTTP redirects to HTTPS.
- `https://www.findpointco.com/` serves the frontend.
- `https://www.findpointco.com/api/v1/categories/` returns the backend JSON API.

## 10. Routine redeployment

Backend:

```bash
cd ~/FindPoint
DEPLOY_BRANCH=Presell
git fetch origin "$DEPLOY_BRANCH"
git switch "$DEPLOY_BRANCH"
git pull --ff-only origin "$DEPLOY_BRANCH"
test "$(git rev-parse HEAD)" = "$(git rev-parse "origin/$DEPLOY_BRANCH")"

gcloud builds submit backend \
  --project=findpoint-516520 \
  --tag me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest

gcloud run deploy findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest \
  --port=8000 \
  --service-account=findpoint-runner@findpoint-516520.iam.gserviceaccount.com \
  --add-cloudsql-instances=findpoint-516520:me-central1:findpoint1 \
  --update-env-vars="^|^DJANGO_DEBUG=false|DJANGO_ALLOWED_HOSTS=www.findpointco.com,findpoint-api-64556029925.me-central1.run.app" \
  --update-secrets="DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest"
```

Run migrations after backend deployment:

```bash
gcloud run jobs update findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:latest

gcloud run jobs execute findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --wait
```

Frontend:

```bash
docker build frontend \
  --build-arg NEXT_PUBLIC_API_URL=https://www.findpointco.com/api/v1 \
  --build-arg NEXT_PUBLIC_SITE_URL=https://www.findpointco.com \
  --build-arg NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b \
  --tag me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest

docker push \
  me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest

gcloud run deploy findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image=me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:latest \
  --port=3000 \
  --allow-unauthenticated
```

## 11. Troubleshooting

Check Cloud Run service revisions and logs:

```bash
gcloud run services describe findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format=yaml

gcloud logging read \
  'resource.type="cloud_run_revision" AND resource.labels.service_name="findpoint-api" AND severity>=ERROR' \
  --project=findpoint-516520 \
  --limit=30 \
  --freshness=1h \
  --format=json
```

Check migration logs:

```bash
gcloud logging read \
  'resource.type="cloud_run_job" AND resource.labels.job_name="findpoint-migrate"' \
  --project=findpoint-516520 \
  --limit=30 \
  --freshness=1h \
  --format=json
```

Common corrected errors:

- `Access denied for user 'DB_USER'`: replace the literal placeholder with the
  real MySQL username and add a new database URL secret version.
- `Can't create UNIX socket`: confirm the Cloud Run service/job includes the
  Cloud SQL instance connection and the URL has the correct socket path.
- `Secret ... was not found`: create the secret before deploying.
- `actAs denied`: grant the deploying user `roles/iam.serviceAccountUser` on
  the runtime service account.
- HTTP `400`: add the request hostname to `DJANGO_ALLOWED_HOSTS`.
- HTTP `500` after a successful connection: run the migration job.

For the pre-order application, create a private Cloud Storage bucket before
enabling production uploads:

```bash
UPLOAD_BUCKET=findpoint-preorder-uploads-findpoint-516520

gcloud storage buckets create "gs://$UPLOAD_BUCKET" \
  --project=findpoint-516520 \
  --location=me-central1 \
  --uniform-bucket-level-access

gcloud storage buckets add-iam-policy-binding "gs://$UPLOAD_BUCKET" \
  --member="serviceAccount:findpoint-runner@findpoint-516520.iam.gserviceaccount.com" \
  --role="roles/storage.objectAdmin"

gcloud iam service-accounts add-iam-policy-binding \
  findpoint-runner@findpoint-516520.iam.gserviceaccount.com \
  --project=findpoint-516520 \
  --member="serviceAccount:findpoint-runner@findpoint-516520.iam.gserviceaccount.com" \
  --role="roles/iam.serviceAccountTokenCreator"
```

## 12. Current Cloud Shell release procedure

Use this complete sequence for the staff login, password reset, staff
registration and approval release. It uses Cloud Build for both images, unique
image tags and the exact frontend build values required for the private
operations route.

Run each section from Cloud Shell. Stop immediately if any command fails.

### Prepare the latest source

```bash
set -euo pipefail

cd ~/FindPoint
git pull --ff-only origin main

gcloud config set project findpoint-516520
gcloud config set run/region me-central1

grep -n "New staff? Request access" \
  frontend/src/app/operations/view.tsx
grep -n "ops/register/" backend/api/urls.py
```

### Build and deploy the backend

```bash
BACKEND_TAG="staff-release-$(date +%Y%m%d-%H%M%S)"
BACKEND_IMAGE="me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:${BACKEND_TAG}"

gcloud builds submit backend \
  --project=findpoint-516520 \
  --tag="$BACKEND_IMAGE"

gcloud run deploy findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image="$BACKEND_IMAGE" \
  --port=8000 \
  --service-account=findpoint-runner@findpoint-516520.iam.gserviceaccount.com \
  --add-cloudsql-instances=findpoint-516520:me-central1:findpoint1 \
  --update-env-vars="^|^DJANGO_DEBUG=false|DJANGO_ALLOWED_HOSTS=www.findpointco.com,findpoint-api-64556029925.me-central1.run.app|CORS_ALLOWED_ORIGINS=https://www.findpointco.com|CSRF_TRUSTED_ORIGINS=https://www.findpointco.com|DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend|DJANGO_EMAIL_HOST=smtp.gmail.com|DJANGO_EMAIL_PORT=587|DJANGO_EMAIL_HOST_USER=Findpointcotrading@gmail.com|DJANGO_EMAIL_USE_TLS=true|DJANGO_DEFAULT_FROM_EMAIL=FindPoint Operations <Findpointcotrading@gmail.com>|STAFF_PASSWORD_RESET_URL=https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b|GS_BUCKET_NAME=findpoint-preorder-uploads-findpoint-516520" \
  --update-secrets="DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest,DJANGO_EMAIL_HOST_PASSWORD=findpoint-smtp-password:latest" \
  --allow-unauthenticated
```

### Run database migrations

```bash
gcloud run jobs update findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image="$BACKEND_IMAGE"

gcloud run jobs execute findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --wait
```

### Build the frontend with Cloud Build

This version of the procedure writes the Cloud Build configuration to a file
instead of using `--config=-`, which is not supported by some Cloud Shell
`gcloud` versions.

```bash
FRONTEND_TAG="staff-release-$(date +%Y%m%d-%H%M%S)"
FRONTEND_IMAGE="me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:${FRONTEND_TAG}"

cat > cloudbuild-frontend.yaml <<EOF
steps:
  - name: gcr.io/cloud-builders/docker
    args:
      - build
      - --no-cache
      - --build-arg
      - NEXT_PUBLIC_API_URL=https://www.findpointco.com/api/v1
      - --build-arg
      - NEXT_PUBLIC_SITE_URL=https://www.findpointco.com
      - --build-arg
      - NEXT_PUBLIC_WHATSAPP_NUMBER=97450419367
      - --build-arg
      - NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b
      - -t
      - ${FRONTEND_IMAGE}
      - .
images:
  - ${FRONTEND_IMAGE}
EOF

gcloud builds submit frontend \
  --project=findpoint-516520 \
  --config=cloudbuild-frontend.yaml
```

### Deploy the frontend

```bash
gcloud run deploy findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image="$FRONTEND_IMAGE" \
  --port=3000 \
  --allow-unauthenticated

rm cloudbuild-frontend.yaml
```

### Verify both releases

```bash
echo "Backend image:"
gcloud run services describe findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format='value(spec.template.spec.containers[0].image)'

echo "Frontend image:"
gcloud run services describe findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format='value(spec.template.spec.containers[0].image)'

curl -sS -X POST \
  -H 'Content-Type: application/json' \
  -d '{}' \
  https://www.findpointco.com/api/v1/ops/register/

curl -sS \
  https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b |
grep -o 'New staff? Request access'

curl -I \
  https://www.findpointco.com/preorders/
```

Expected results:

- The registration API returns `400` with validation details, not `404`.
- The portal HTML contains `New staff? Request access`.
- Staff registration accepts only `@findpointco.com` addresses.
- New staff accounts remain inactive until a superuser approves them from
  **Settings & access > Pending staff requests**.
- `/preorders/` returns `200` after `/preorders` and `/preorders/*` are routed
  to the backend service in the load balancer.

## 13. Verified regular deployment procedure

Use this shorter procedure for normal releases. It uses the Cloud Build and
Cloud Run commands verified during the successful pre-order release, while
using immutable image tags so a failed build cannot reuse or accidentally
replace a previously deployed image.

Run the commands from Cloud Shell. `set -euo pipefail` stops the procedure when
a command fails; do not deploy an image when its build or migration did not
complete successfully.

### 1. Prepare and identify the release

```bash
set -euo pipefail

cd ~/FindPoint
DEPLOY_BRANCH=Presell
git fetch origin "$DEPLOY_BRANCH"
git switch "$DEPLOY_BRANCH"
git pull --ff-only origin "$DEPLOY_BRANCH"
test "$(git rev-parse HEAD)" = "$(git rev-parse "origin/$DEPLOY_BRANCH")"

gcloud config set project findpoint-516520
gcloud config set run/region me-central1

RELEASE="$(date -u +%Y%m%d-%H%M%S)"
BACKEND_IMAGE="me-central1-docker.pkg.dev/findpoint-516520/findpoint/backend:${RELEASE}"
FRONTEND_IMAGE="me-central1-docker.pkg.dev/findpoint-516520/findpoint/frontend:${RELEASE}"

test -f backend/apps/preorders/__init__.py
printf 'Backend:  %s\nFrontend: %s\n' "$BACKEND_IMAGE" "$FRONTEND_IMAGE"
```

The file check prevents the original `ModuleNotFoundError: No module named
'apps.preorders'` release failure. `DEPLOY_BRANCH` must exactly match the
updated branch pushed to GitHub. This procedure builds only that branch:
neither local uncommitted files nor another branch are included. If another
branch is updated later, change `DEPLOY_BRANCH` before running the procedure.
The equality check confirms Cloud Shell and GitHub refer to the same commit.

### 2. Build the backend, migrate, then deploy

```bash
gcloud builds submit backend \
  --project=findpoint-516520 \
  --tag="$BACKEND_IMAGE"

gcloud run jobs update findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image="$BACKEND_IMAGE"

gcloud run jobs execute findpoint-migrate \
  --project=findpoint-516520 \
  --region=me-central1 \
  --wait
```

Migrations run against the newly built image before any live traffic is routed
to it. If either the job update or execution fails, stop and inspect the
`findpoint-migrate` job logs before deploying.

Deploy only after the migration job reports success:

```bash
gcloud run deploy findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image="$BACKEND_IMAGE" \
  --port=8000 \
  --service-account=findpoint-runner@findpoint-516520.iam.gserviceaccount.com \
  --add-cloudsql-instances=findpoint-516520:me-central1:findpoint1 \
  --update-env-vars="^|^DJANGO_DEBUG=false|DJANGO_ALLOWED_HOSTS=www.findpointco.com,findpoint-api-64556029925.me-central1.run.app|CORS_ALLOWED_ORIGINS=https://www.findpointco.com|CSRF_TRUSTED_ORIGINS=https://www.findpointco.com|DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend|DJANGO_EMAIL_HOST=smtp.gmail.com|DJANGO_EMAIL_PORT=587|DJANGO_EMAIL_HOST_USER=Findpointcotrading@gmail.com|DJANGO_EMAIL_USE_TLS=true|DJANGO_DEFAULT_FROM_EMAIL=FindPoint Operations <Findpointcotrading@gmail.com>|STAFF_PASSWORD_RESET_URL=https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b|GS_BUCKET_NAME=findpoint-preorder-uploads-findpoint-516520" \
  --update-secrets="DJANGO_SECRET_KEY=findpoint-django-secret:latest,DATABASE_URL=findpoint-database-url:latest,DJANGO_EMAIL_HOST_PASSWORD=findpoint-smtp-password:latest" \
  --allow-unauthenticated
```

### 3. Build and deploy the frontend

The frontend uses build-time `NEXT_PUBLIC_*` values, so changing Cloud Run
environment variables alone will not update them. Generate a Cloud Build file
to avoid Cloud Shell versions that reject inline `--config=-`, then build in
Cloud Build:

```bash
cat > cloudbuild-frontend.yaml <<EOF
steps:
  - name: gcr.io/cloud-builders/docker
    args:
      - build
      - --no-cache
      - --build-arg
      - NEXT_PUBLIC_API_URL=https://www.findpointco.com/api/v1
      - --build-arg
      - NEXT_PUBLIC_SITE_URL=https://www.findpointco.com
      - --build-arg
      - NEXT_PUBLIC_WHATSAPP_NUMBER=97450419367
      - --build-arg
      - NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b
      - -t
      - ${FRONTEND_IMAGE}
      - .
images:
  - ${FRONTEND_IMAGE}
EOF

gcloud builds submit frontend \
  --project=findpoint-516520 \
  --config=cloudbuild-frontend.yaml

rm cloudbuild-frontend.yaml
```

Deploy only after `gcloud builds submit` reports `SUCCESS`:

```bash
gcloud run deploy findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --image="$FRONTEND_IMAGE" \
  --port=3000 \
  --allow-unauthenticated
```

### 4. Verify the release

```bash
gcloud run services describe findpoint-api \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format='value(spec.template.spec.containers[0].image)'

gcloud run services describe findpoint-web \
  --project=findpoint-516520 \
  --region=me-central1 \
  --format='value(spec.template.spec.containers[0].image)'

curl --fail --show-error --silent \
  https://findpoint-api-64556029925.me-central1.run.app/preorders/ \
  >/dev/null

curl --fail --show-error --silent \
  https://www.findpointco.com/ \
  >/dev/null

curl --fail --show-error --silent \
  https://www.findpointco.com/api/v1/categories/ \
  >/dev/null
```

The described backend and frontend image names should match the release
variables printed above. The three `curl` commands should finish without an
HTTP error; `/preorders/` must return `200`. A root-path `404` on the backend's
direct `run.app` URL is expected because Django has no `/` route. Always use
the `/preorders/` backend URL and `/` frontend URL for these checks.

## 14. Deploy frontend and backend automatically on branch push

The repository-root [`cloudbuild.yaml`](../cloudbuild.yaml) is the build file
used by a GitHub push trigger. It:

1. builds `backend/Dockerfile` and `frontend/Dockerfile`;
2. pushes immutable images tagged with the Git commit SHA;
3. updates and executes the existing `findpoint-migrate` job;
4. deploys `findpoint-api`; and
5. deploys `findpoint-web` only after the backend, migration and frontend image
   are ready.

The YAML cannot select a Git branch by itself. Configure the Cloud Build
trigger to listen to pushes to `Presell` and to read
`cloudbuild.yaml` from the repository. For the existing trigger, open
**Cloud Build > Triggers**, edit the trigger, and set:

| Trigger setting | Value |
| --- | --- |
| Event | Push to a branch |
| Repository | `Lenson200/FindPoint` |
| Branch | `^Presell$` |
| Configuration | Cloud Build configuration file |
| Location | Repository |
| Cloud Build configuration file | `/cloudbuild.yaml` |
| Region | `global` (matching the existing trigger) |

Save the trigger, then commit and push `cloudbuild.yaml` to `Presell`. The
trigger will read the file from the commit that caused the build.

To create a separate correctly configured trigger from the command line:

```bash
gcloud builds triggers create github \
  --project=findpoint-516520 \
  --name=findpoint-deploy-presell \
  --repo-owner=Lenson200 \
  --repo-name=FindPoint \
  --branch-pattern='^Presell$' \
  --build-config=cloudbuild.yaml \
  --region=global
```

Do not create this second trigger while the existing trigger is enabled,
otherwise one push starts two deployments. Either update/delete the old
trigger or disable it first.

The Cloud Build service account must have permission to:

- write Artifact Registry images;
- deploy the two Cloud Run services and update/execute the migration job;
- access the `findpoint-runner` service account; and
- use the Cloud SQL and Secret Manager configuration already attached to the
  services and migration job.

When a build fails, inspect the failed step in **Cloud Build > History**. The
step IDs are `build-backend`, `build-frontend`, `run-migrations`,
`deploy-backend` and `deploy-frontend`, which identify the exact failure point.

Use `Ctrl+Shift+R` in the browser after deployment to clear cached frontend
assets.

