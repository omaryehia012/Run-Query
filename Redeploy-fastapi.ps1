# ==============================
# 3PL FastAPI Re-Deployment Script
# ==============================

# Config Variables
$ProjectId = "tamer-group-ai-project"
$Region = "us-central1"
$RepoName = "threepl-fastapi"
$ImageName = "threepl-answers-fastapi"
$ServiceName = "threepl-fastapi"
$ImageUri = "$Region-docker.pkg.dev/$ProjectId/$RepoName/$ImageName"

Write-Host ""
Write-Host "🚀 Starting redeployment of $ServiceName ..."

# Step 1: Build Docker image (latest code)
docker build -t $ImageUri .

# Step 2: Push Docker image to Artifact Registry
docker push $ImageUri

# Step 3: Deploy updated image to Cloud Run
gcloud run deploy $ServiceName `
  --image=$ImageUri `
  --port=8080 `
  --allow-unauthenticated `
  --region=$Region `
  --platform=managed `
  --project=$ProjectId

Write-Host ""
Write-Host "✅ Redeployment finished successfully."
Write-Host "Service URL:"
gcloud run services describe $ServiceName `
  --region=$Region `
  --format="value(status.url)" `
  --project=$ProjectId