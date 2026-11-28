#!/usr/bin/env bash
# deploy.sh [SERVICE]: deploy the current checkout to Cloud Run and print the URL.
# Reads GOOGLE_CLOUD_PROJECT, GOOGLE_CLOUD_LOCATION, LIVE_MODEL, TOOL_MODEL, HOME_LOCATION
# and GOOGLE_MAPS_API_KEY from .env. The service runs as the project's default compute
# service account, which needs the Vertex AI User role for live mode.
# Note: the service is public (--allow-unauthenticated) and SESSIONS_DB lives in the
# instance's /tmp, so history is lost when the instance restarts.
set -euo pipefail
cd "$(dirname "$0")/.."
svc=${1:-live-ai-concierge}
env_of() { sed -n "s/^$1=//p" .env | tail -1; }
project=$(env_of GOOGLE_CLOUD_PROJECT); region=$(env_of GOOGLE_CLOUD_LOCATION)
vars="^@^GOOGLE_GENAI_USE_VERTEXAI=TRUE@GOOGLE_CLOUD_PROJECT=$project@GOOGLE_CLOUD_LOCATION=$region"
for k in LIVE_MODEL TOOL_MODEL HOME_LOCATION GOOGLE_MAPS_API_KEY; do v=$(env_of $k); [ -n "$v" ] && vars="$vars@$k=$v"; done
gcloud run deploy "$svc" --source . --project "$project" --region "$region" \
  --allow-unauthenticated --min-instances 1 --max-instances 3 --cpu 2 --memory 2Gi \
  --no-cpu-throttling --session-affinity --timeout 3600 --set-env-vars "$vars" --quiet
gcloud run services describe "$svc" --project "$project" --region "$region" --format 'value(status.url)'
