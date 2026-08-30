# Return Triage - Cloud Run deployment and redeployment guide

## Live deployment record

| Item | Verified value |
|---|---|
| Google Cloud project | `gen-lang-client-0056219981` (**Flipkart GRiD**) |
| Project number | `772989855507` |
| Region | `asia-south1` (Mumbai) |
| Cloud Run service | `return-triage` |
| Public URL | `https://return-triage-772989855507.asia-south1.run.app` |
| Current deployment shape | 2 vCPU, 4 GiB memory, concurrency 80, min instances 0, max instances 1, 300-second timeout |
| Runtime secret | `gemini-api-key`, currently version `1` |
| Cost alert | INR 1,000 Cloud Billing budget alert configured by the project owner |

The billing account has been upgraded to a full account with promotional
credits. Budget alerts warn but do **not** stop charges. Check the Billing
Overview page before any substantial scale or configuration change.

## What is deployed

The Cloud Run image contains only the Return Triage application and the assets
needed for a clone-and-run demo:

- Streamlit reviewer dashboard and adjudication pipeline
- SQLite demo database, trained XGBoost risk model, Chroma policy index, policy
  files, and demo images
- evaluation cache and scoreboard, so evaluation does not need to be re-run
- privacy-safe structured application logs
- `all-MiniLM-L6-v2`, the sentence-transformer used by Policy-RAG retrieval

It does **not** contain `.env`, a Gemini API key, local virtual environments,
node modules, or presentation artifacts.

## Why the Hugging Face model is bundled

The Policy-RAG agent uses `all-MiniLM-L6-v2` to embed a policy query and search
the local Chroma index. Sentence-transformers obtains this open-source model
from Hugging Face on its first download.

`Dockerfile` downloads the model during **Cloud Build**, stores it in the image,
and sets `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` for runtime. A live
analysis therefore must never contact Hugging Face. Do not remove these Docker
instructions unless the model packaging strategy is deliberately changed.

## Safe redeployment rules

1. Do not stop or delete the active Cloud Run revision before a redeploy.
   Cloud Run keeps it serving until the replacement revision is ready; it is the
   immediate rollback path if a build fails.
2. Keep `concurrency=80`. Streamlit loads many static assets in parallel;
   `concurrency=1` caused browser `429` errors during initial page load.
3. Keep `min-instances=0` for the demo. The service URL remains live while the
   container scales to zero, although the first request may be slower.
4. Never put the Gemini key into source, a ZIP archive, a shell command, or a
   chat message. Use Secret Manager only.
5. Do not run `python -m eval.harness --sample 200` just to deploy. The bundled
   cache and scoreboard preserve previous evaluation work. Re-run evaluation
   only when evaluation is intentionally required after an agent/data/policy
   change.

## First deployment prerequisites

Use Google Cloud **Cloud Shell** while signed in to the Flipkart GRiD project.
It avoids relying on a local Google Cloud CLI configuration.

```bash
gcloud config set project gen-lang-client-0056219981
gcloud auth list
```

The active account must be the project owner or an account with Cloud Run,
Cloud Build, Artifact Registry, Secret Manager, and Service Usage permissions.

Enable the needed APIs once:

```bash
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com
```

### Gemini secret setup

Create the secret only if it does not already exist:

```bash
gcloud secrets create gemini-api-key --replication-policy=automatic
```

Store a key without placing it in shell history:

```bash
read -s -p "Paste Gemini API key, then press Enter: " GEMINI_API_KEY
echo
printf '%s' "$GEMINI_API_KEY" | gcloud secrets versions add gemini-api-key --data-file=-
unset GEMINI_API_KEY
```

Grant the default Cloud Run service account permission to read the secret:

```bash
PROJECT_NUMBER=$(gcloud projects describe gen-lang-client-0056219981 --format='value(projectNumber)')
gcloud secrets add-iam-policy-binding gemini-api-key \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

When rotating the key later, add a new secret version, then change `:1` in the
deploy command to that exact new version number. Pinning the version prevents
an unreviewed secret change from silently affecting a live revision.

## Upload source to Cloud Shell

GitHub is not required. Upload a ZIP created from the local
`return-triage` folder through the Cloud Shell menu (**More > Upload**), then extract
it into a new, unique Cloud Shell directory. The ZIP must retain
`Dockerfile`, `.gcloudignore`, `data/`, `models/`, `chroma/`, `demo_assets/`,
`eval/cache/`, and `eval/latest_scoreboard.json`.

Example:

```bash
mkdir -p ~/return-triage-deploy-vNEXT
unzip -q -o ~/return-triage-cloud-run-vNEXT.zip -d ~/return-triage-deploy-vNEXT
cd ~/return-triage-deploy-vNEXT

ls Dockerfile .gcloudignore models/risk_model.pkl data/mock_orders.db chroma/chroma.sqlite3 eval/latest_scoreboard.json
grep -n "all-MiniLM-L6-v2\|HF_HUB_OFFLINE" Dockerfile
```

Do not redeploy if either verification command cannot find its expected files.

## Deploy or redeploy

Run the following from the extracted Cloud Shell source directory. It builds a
new revision and moves traffic only after that revision is healthy.

```bash
gcloud run deploy return-triage \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --cpu 2 \
  --memory 4Gi \
  --concurrency 80 \
  --min-instances 0 \
  --max-instances 1 \
  --timeout 300 \
  --set-secrets=GEMINI_API_KEY=gemini-api-key:1 \
  --set-env-vars=GEMINI_MODEL=gemini-3.1-flash-lite,LOG_LEVEL=INFO
```

The first build can take longer because it downloads and packages the embedding
model. The service URL stays the same after a successful redeploy.

## Verify the live revision

```bash
curl -I https://return-triage-772989855507.asia-south1.run.app
```

Expect `HTTP/2 200`. Then open the URL in a browser, run an analysis (for
example `DEMO-003` or `R000073`), and verify the structured events:

```bash
gcloud logging read \
'resource.type="cloud_run_revision" AND resource.labels.service_name="return-triage" AND jsonPayload.event:*' \
--limit 20 \
--format='table(timestamp,jsonPayload.event,jsonPayload.return_id,jsonPayload.verdict,jsonPayload.latency_ms)'
```

Expected pairs include `adjudication_started` and `adjudication_completed`.
The completion event shows the verdict and latency; it does not expose the API
key, return reason text, image contents, or full request payload.

## Logs and troubleshooting

Read recent service logs:

```bash
gcloud run services logs read return-triage --region asia-south1 --limit 50
```

| Symptom | Meaning | Correct action |
|---|---|---|
| Browser asset requests return `429` | Cloud Run concurrency is too low for Streamlit's parallel asset loading. | Redeploy/update with `--concurrency 80`; do not use `1`. |
| `OSError` says it cannot connect to Hugging Face | The image lacks bundled sentence-transformer weights. | Verify the Dockerfile contains the model-download and offline-mode lines, then rebuild/redeploy. |
| `adjudication_failed` with Gemini error | Usually missing/invalid key, quota, or rate limit. | Check Secret Manager version/IAM and Gemini account credit; do not expose the key in logs. |
| `use_container_width` warning | Streamlit future deprecation warning. | Non-blocking; update the UI only during normal maintenance. |

## Temporarily stop public access

Cloud Run has no separate pause button. For this public demo, the safe temporary
stop is to remove the unauthenticated invoker permission. This does not delete
the service, image, secret, or configuration. New public requests receive
`403 Forbidden`; after any active request finishes, the service can scale to
zero because `min-instances=0`.

Run this in Cloud Shell to block public traffic:

```bash
gcloud run services remove-iam-policy-binding return-triage \
  --region asia-south1 \
  --member="allUsers" \
  --role="roles/run.invoker"
```

Run this to make the demo public again (no rebuild or redeploy is needed):

```bash
gcloud run services add-iam-policy-binding return-triage \
  --region asia-south1 \
  --member="allUsers" \
  --role="roles/run.invoker"
```

Verify the current public-access state:

```bash
curl -I https://return-triage-772989855507.asia-south1.run.app
```

Expect `HTTP/2 403` while public access is blocked and `HTTP/2 200` after it
is restored. This is preferable to deleting the service when the demo will be
needed again later.

## Rollback and shutdown

List revisions:

```bash
gcloud run revisions list --service return-triage --region asia-south1
```

Route all traffic back to a known healthy revision if needed:

```bash
gcloud run services update-traffic return-triage \
  --to-revisions=REVISION_NAME=100 \
  --region asia-south1
```

Delete the service only when the demo is finished and no rollback is needed:

```bash
gcloud run services delete return-triage --region asia-south1
```

Deleting the service stops runtime usage. Artifact Registry images are separate
and can be cleaned up later if desired.
