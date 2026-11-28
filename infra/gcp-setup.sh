#!/usr/bin/env bash
# One-time Google Cloud setup for parakh.ai. The owner runs it, after `gcloud auth login`:
#
#   bash infra/gcp-setup.sh PROJECT_ID [REGION]
#
# It creates billed resources in PROJECT_ID (Cloud SQL is most of it: about $10 a month).
# Re-running it is safe: every step skips what already exists. It asks for the Gemini key on
# the terminal; no secret goes on a command line or into the shell history.
# After it: upload data/ (see docs/ARCHITECTURE.md, "Deploy"), set the GitHub variables it
# prints, and merge to main. The deploy workflow then builds and deploys.
set -euo pipefail

PROJECT=${1:?usage: bash infra/gcp-setup.sh PROJECT_ID [REGION]}
REGION=${2:-asia-south1}  # Mumbai: next to the users and the filings
GITHUB_REPO=rirzoo/parakh.ai
SQL=parakh-db
BUCKET=$PROJECT-parakh-data
RUNTIME=parakh-run@$PROJECT.iam.gserviceaccount.com   # what the API and the ingest job run as
DEPLOYER=parakh-deploy@$PROJECT.iam.gserviceaccount.com  # what GitHub Actions deploys as
WEB=parakh-web@$PROJECT.iam.gserviceaccount.com        # what the web app runs as

gcloud config set project "$PROJECT"
quietly() { "$@" >/dev/null 2>&1; }

echo "== Turning on the APIs"
gcloud services enable run.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com \
  artifactregistry.googleapis.com iamcredentials.googleapis.com sts.googleapis.com \
  storage.googleapis.com

echo "== Artifact Registry: where the image goes"
quietly gcloud artifacts repositories describe parakh --location "$REGION" ||
  gcloud artifacts repositories create parakh --repository-format docker --location "$REGION"

echo "== Cloud Storage: filings and the embedding model, mounted at /data"
quietly gcloud storage buckets describe "gs://$BUCKET" ||
  gcloud storage buckets create "gs://$BUCKET" --location "$REGION" --uniform-bucket-level-access

echo "== Cloud SQL: Postgres 17 on the smallest machine (takes several minutes)"
quietly gcloud sql instances describe "$SQL" ||
  gcloud sql instances create "$SQL" --database-version POSTGRES_17 --edition ENTERPRISE \
    --tier db-f1-micro --region "$REGION" --storage-size 10 --storage-auto-increase
quietly gcloud sql databases describe parakh --instance "$SQL" ||
  gcloud sql databases create parakh --instance "$SQL"

echo "== Secret Manager: DATABASE_URL, GEMINI_API_KEY, JWT_SECRET"
new_secret() {  # name; the value comes on stdin
  quietly gcloud secrets describe "$1" || gcloud secrets create "$1" --data-file=-
}
if ! gcloud sql users list --instance "$SQL" --format 'value(name)' | grep -qx parakh; then
  password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
  gcloud sql users create parakh --instance "$SQL" --password "$password"
  # Cloud Run reaches Cloud SQL through a Unix socket under /cloudsql: no public IP, no TLS setup.
  printf 'postgresql+psycopg://parakh:%s@/parakh?host=/cloudsql/%s:%s:%s' \
    "$password" "$PROJECT" "$REGION" "$SQL" | new_secret DATABASE_URL
fi
if ! quietly gcloud secrets describe GEMINI_API_KEY; then
  if [ -t 0 ]; then
    read -rsp "Gemini API key (Google AI Studio): " key && echo
    printf '%s' "$key" | new_secret GEMINI_API_KEY
  else  # no terminal to type it into: say how, carry on, and re-run afterwards for its access
    echo "!! GEMINI_API_KEY is missing. Create it, then re-run this script:"
    echo "   printf '%s' 'YOUR_KEY' | gcloud secrets create GEMINI_API_KEY --data-file=-"
  fi
fi
python3 -c 'import secrets; print(secrets.token_urlsafe(48), end="")' | new_secret JWT_SECRET
# The web app signs in to the API as one guest user with this password (added below, "Done").
python3 -c 'import secrets; print(secrets.token_urlsafe(24), end="")' | new_secret GUEST_PASSWORD

echo "== Service accounts, each with only what it needs"
quietly gcloud iam service-accounts describe "$RUNTIME" ||
  gcloud iam service-accounts create parakh-run --display-name "parakh API and ingest job"
quietly gcloud iam service-accounts describe "$DEPLOYER" ||
  gcloud iam service-accounts create parakh-deploy --display-name "parakh GitHub deploys"
quietly gcloud iam service-accounts describe "$WEB" ||
  gcloud iam service-accounts create parakh-web --display-name "parakh web app"
bind() { gcloud projects add-iam-policy-binding "$PROJECT" --condition None --quiet \
  --member "serviceAccount:$1" --role "$2" >/dev/null; }
bind "$RUNTIME" roles/cloudsql.client
for s in DATABASE_URL GEMINI_API_KEY JWT_SECRET; do
  quietly gcloud secrets describe "$s" && gcloud secrets add-iam-policy-binding "$s" --quiet \
    --member "serviceAccount:$RUNTIME" --role roles/secretmanager.secretAccessor >/dev/null
done
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --quiet >/dev/null \
  --member "serviceAccount:$RUNTIME" --role roles/storage.objectViewer
bind "$DEPLOYER" roles/run.admin  # deploy, and allow unauthenticated calls (the app checks JWTs)
gcloud artifacts repositories add-iam-policy-binding parakh --location "$REGION" --quiet \
  --member "serviceAccount:$DEPLOYER" --role roles/artifactregistry.writer >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$RUNTIME" --quiet >/dev/null \
  --member "serviceAccount:$DEPLOYER" --role roles/iam.serviceAccountUser  # deploy *as* runtime
# The web app reads one secret, the guest's password, and nothing else: no database, no bucket.
gcloud secrets add-iam-policy-binding GUEST_PASSWORD --quiet >/dev/null \
  --member "serviceAccount:$WEB" --role roles/secretmanager.secretAccessor
gcloud iam service-accounts add-iam-policy-binding "$WEB" --quiet >/dev/null \
  --member "serviceAccount:$DEPLOYER" --role roles/iam.serviceAccountUser  # deploy *as* the web app

echo "== Workload Identity Federation: GitHub Actions logs in with no key file"
quietly gcloud iam workload-identity-pools describe github --location global ||
  gcloud iam workload-identity-pools create github --location global --display-name GitHub
# Only this repository's main branch may use it: other repos' and branches' tokens are refused.
quietly gcloud iam workload-identity-pools providers describe github --location global \
  --workload-identity-pool github ||
  gcloud iam workload-identity-pools providers create-oidc github --location global \
    --workload-identity-pool github --issuer-uri https://token.actions.githubusercontent.com \
    --attribute-mapping google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref \
    --attribute-condition "assertion.repository == '$GITHUB_REPO' && assertion.ref == 'refs/heads/main'"
number=$(gcloud projects describe "$PROJECT" --format 'value(projectNumber)')
pool=projects/$number/locations/global/workloadIdentityPools/github
gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER" --quiet >/dev/null \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/$pool/attribute.repository/$GITHUB_REPO"

cat <<EOF

Done. Next (docs/ARCHITECTURE.md, "Deploy"):
  gcloud storage rsync -r data/raw gs://$BUCKET/raw
  gcloud storage rsync -r data/models gs://$BUCKET/models
  gcloud storage cp data/manifest.csv gs://$BUCKET/manifest.csv
  gh variable set GCP_PROJECT --body $PROJECT
  gh variable set GCP_REGION --body $REGION
  gh variable set GCP_WIF_PROVIDER --body $pool/providers/github
  gh variable set GCP_DEPLOYER --body $DEPLOYER
Add the web app's guest user to the hosted database ("Deploy", step 6), with every company and
a daily budget: its password is the GUEST_PASSWORD secret (gcloud secrets versions access latest
--secret GUEST_PASSWORD), then: gh variable set WEB_ON_CLOUD_RUN --body true. Then merge to main:
the deploy workflow builds the images and deploys parakh-api, parakh-ingest and (with that variable)
parakh-web.
EOF
