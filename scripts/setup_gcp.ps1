# Setup GCS Bucket and 5 BigQuery Datasets in asia-southeast1
# Usage: .\scripts\setup_gcp.ps1 -ProjectId "your-gcp-project-id" -BucketName "your-ecom-dwh-raw-bucket"

param(
    [Parameter(Mandatory=$true)]
    [string]$ProjectId,

    [Parameter(Mandatory=$true)]
    [string]$BucketName,

    [string]$Region = "asia-southeast1"
)

$ErrorActionPreference = "Stop"

Write-Host "Setting active GCP project to $ProjectId..."
gcloud config set project $ProjectId

Write-Host "Creating GCS bucket gs://$BucketName in $Region..."
gcloud storage buckets create "gs://$BucketName" --location="$Region" --uniform-bucket-level-access

$datasets = @(
    "ecom_raw",
    "ecom_staging",
    "ecom_intermediate",
    "ecom_core",
    "ecom_marts"
)

foreach ($ds in $datasets) {
    Write-Host "Creating BigQuery dataset $ProjectId`:$ds in $Region..."
    bq --location="$Region" mk --dataset --description="Omnichannel E-commerce DWH - $ds" "$ProjectId`:$ds"
}

Write-Host "GCP infrastructure setup complete!"
