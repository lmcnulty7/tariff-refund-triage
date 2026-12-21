#!/usr/bin/env bash
# Create or update the Azure deployment for this project. Idempotent: every step checks what exists first, so a
# rerun only fills gaps. Everything lives in one resource group; azure_down.sh deletes it.
#
#   bash scripts/azure_up.sh              all creation and load steps (does NOT trigger the ADF pipeline)
#   bash scripts/azure_up.sh run          trigger the ADF pipeline once, wait, record it, reconcile
#   bash scripts/azure_up.sh sql adf      only the named steps (providers group budget storage upload sql
#                                         sqlbuild adf deploy run reconcile)
#
# Secrets: the SQL admin password is generated once and kept in .env (gitignored, mode 600). ADF reaches Storage
# and Azure SQL with its system-assigned managed identity, so no key or password is stored in ADF.
# All entry-level data is synthetic.
set -euo pipefail
cd "$(dirname "$0")/.."

# The az launcher breaks on the space in this folder's path, so call the CLI module through its venv python.
# AZ is a command line (no spaces inside its parts), split on purpose.
AZ="${AZ:-./.azcli/bin/python -m azure.cli}"
az() { $AZ "$@"; }
PY="./.venv/bin/python"
export PYTHONPATH="src:."
export PYTHONUNBUFFERED=1

RG="rg-tariff-refund-triage"
LOC="westus2"
TAG="project=tariff-refund-triage"
SUB="$(az account show --query id -o tsv)"
SFX="$(printf '%s' "$SUB" | shasum -a 256 | cut -c1-6)"   # stable per subscription, so reruns find the same names
ST="sttrt${SFX}"
# SQL server name: the one already in the group, else sql-trt-<suffix>-<region> once step_sql picks a region
SQLSRV="$(az sql server list -g "$RG" --query "[0].name" -o tsv 2>/dev/null || true)"
DB="sqldb-tariff-refund"
ADF="adf-trt-${SFX}"
SQLADMIN="trtadmin"
ARM="https://management.azure.com/subscriptions/${SUB}/resourceGroups/${RG}"

log() { printf '\n== %s\n' "$*"; }

env_get() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }
env_set() {  # write or replace KEY=VALUE in .env without echoing the value
    touch .env && chmod 600 .env
    grep -vE "^$1=" .env > .env.tmp || true
    printf '%s=%s\n' "$1" "$2" >> .env.tmp && mv .env.tmp .env && chmod 600 .env
}

step_providers() {
    log "resource providers (subscription setting, no cost)"
    for ns in Microsoft.Storage Microsoft.Sql Microsoft.DataFactory; do
        state="$(az provider show -n "$ns" --query registrationState -o tsv)"
        [ "$state" = "Registered" ] || az provider register -n "$ns" --wait -o none
        echo "$ns registered"
    done
}

step_group() {
    log "resource group $RG ($LOC)"
    az group create -n "$RG" -l "$LOC" --tags "$TAG" -o none
}

step_budget() {
    log "budget: \$10 a month on the resource group, email at 50% and 100% actual, 100% forecast"
    local email body
    email="$(az account show --query user.name -o tsv)"
    body="$(mktemp)"
    cat > "$body" <<JSON
{"properties": {"category": "Cost", "amount": 10, "timeGrain": "Monthly",
  "timePeriod": {"startDate": "$(date -u +%Y-%m-01)T00:00:00Z"},
  "notifications": {
    "actual50":    {"enabled": true, "operator": "GreaterThanOrEqualTo", "threshold": 50,  "thresholdType": "Actual",     "contactEmails": ["${email}"]},
    "actual100":   {"enabled": true, "operator": "GreaterThanOrEqualTo", "threshold": 100, "thresholdType": "Actual",     "contactEmails": ["${email}"]},
    "forecast100": {"enabled": true, "operator": "GreaterThanOrEqualTo", "threshold": 100, "thresholdType": "Forecasted", "contactEmails": ["${email}"]}}}}
JSON
    if az rest --method get --url "${ARM}/providers/Microsoft.Consumption/budgets/budget-tariff-refund-triage?api-version=2023-11-01" -o none 2>/dev/null; then
        echo "budget exists"
    else
        az rest --method put --url "${ARM}/providers/Microsoft.Consumption/budgets/budget-tariff-refund-triage?api-version=2023-11-01" \
            --body "@${body}" -o none
        echo "budget created"
    fi
    rm -f "$body"
}

step_storage() {
    log "storage account $ST (ADLS Gen2, no shared keys) and containers raw, curated"
    if ! az storage account show -n "$ST" -g "$RG" -o none 2>/dev/null; then
        az storage account create -n "$ST" -g "$RG" -l "$LOC" --sku Standard_LRS --kind StorageV2 --hns true \
            --access-tier Hot --min-tls-version TLS1_2 --allow-blob-public-access false \
            --allow-shared-key-access false --tags "$TAG" -o none
    fi
    local st_id me
    st_id="$(az storage account show -n "$ST" -g "$RG" --query id -o tsv)"
    me="$(az ad signed-in-user show --query id -o tsv)"
    # data-plane access for the person running this script (uploads use Entra ID, not account keys)
    if [ "$(az role assignment list --assignee "$me" --scope "$st_id" --role "Storage Blob Data Contributor" --query 'length(@)' -o tsv)" = "0" ]; then
        az role assignment create --assignee-object-id "$me" --assignee-principal-type User \
            --role "Storage Blob Data Contributor" --scope "$st_id" -o none
    fi
    for c in raw curated; do
        for i in $(seq 1 30); do   # a new role assignment takes a few minutes to reach the data plane
            if [ "$(az storage fs exists -n "$c" --account-name "$ST" --auth-mode login --query exists -o tsv 2>/dev/null)" = "true" ]; then
                echo "container $c exists"; break
            fi
            az storage fs create -n "$c" --account-name "$ST" --auth-mode login -o none 2>/dev/null && { echo "container $c created"; break; }
            echo "waiting for role assignment to propagate ($i)"; sleep 20
        done
    done
}

step_upload() {
    log "upload synthetic entry data and reference files to raw"
    "$PY" -m azure_deploy.prepare
    az storage blob upload-batch -d raw -s outputs/azure/raw --account-name "$ST" --auth-mode login --overwrite -o none
    az storage blob list -c raw --account-name "$ST" --auth-mode login --query "[].{name:name,bytes:properties.contentLength}" -o table
}

step_sql() {
    log "Azure SQL server and free-offer database $DB"
    local pw me upn
    me="$(az ad signed-in-user show --query id -o tsv)"
    upn="$(az ad signed-in-user show --query userPrincipalName -o tsv)"
    pw="$(env_get AZURE_SQL_PASSWORD)"
    if [ -z "$pw" ]; then
        pw="$("$PY" -c 'import secrets, string; a = string.ascii_letters + string.digits; print("Tr" + "".join(secrets.choice(a) for _ in range(28)) + "9x")')"
        env_set AZURE_SQL_PASSWORD "$pw"
        echo "generated a new SQL admin password (stored in .env only)"
    fi
    env_set AZURE_SQL_DATABASE "$DB"
    env_set AZURE_SQL_USER "$SQLADMIN"
    if [ -z "$SQLSRV" ]; then
        # westus2 first; when a region refuses new SQL servers (RegionDoesNotAllowProvisioning, common on free
        # accounts) try the nearest US regions in turn. The resource group and other resources stay in westus2.
        local created="" err
        for sql_loc in $LOC westus3 westus centralus eastus2; do
            # a refused create still reserves the name in that region, so the region is part of the name
            if err="$(az sql server create -n "sql-trt-${SFX}-${sql_loc}" -g "$RG" -l "$sql_loc" \
                    --admin-user "$SQLADMIN" --admin-password "$pw" --minimal-tls-version 1.2 -o none 2>&1)"; then
                created="$sql_loc"; SQLSRV="sql-trt-${SFX}-${sql_loc}"; break
            fi
            echo "SQL server not created in $sql_loc: $(printf '%s' "$err" | grep -m1 -o '([A-Za-z]*)' || echo failed)"
        done
        [ -n "$created" ] || { echo "no region accepted the SQL server"; exit 1; }
        echo "SQL server created in $created"
        az resource tag --ids "$(az sql server show -n "$SQLSRV" -g "$RG" --query id -o tsv)" --tags "$TAG" -o none
    else
        echo "SQL server $SQLSRV exists"
        # keep the server password in step with .env (covers a lost or regenerated .env)
        az sql server update -n "$SQLSRV" -g "$RG" --admin-password "$pw" -o none
    fi
    env_set AZURE_SQL_SERVER "${SQLSRV}.database.windows.net"
    # Entra admin = the person deploying, so the portal Query editor works with Entra sign-in
    az sql server ad-admin create -g "$RG" -s "$SQLSRV" -u "$upn" -i "$me" -o none
    az sql server firewall-rule create -g "$RG" -s "$SQLSRV" -n AllowAzureServices \
        --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0 -o none
    if ! az sql db show -g "$RG" -s "$SQLSRV" -n "$DB" -o none 2>/dev/null; then
        az sql db create -g "$RG" -s "$SQLSRV" -n "$DB" --edition GeneralPurpose --family Gen5 --capacity 2 \
            --compute-model Serverless --use-free-limit true --free-limit-exhaustion-behavior AutoPause \
            --auto-pause-delay 60 --backup-storage-redundancy Local --tags "$TAG" -o none
    fi
    az sql db show -g "$RG" -s "$SQLSRV" -n "$DB" \
        --query "{name:name,sku:currentSku.name,free:useFreeLimit,onExhaustion:freeLimitExhaustionBehavior,autoPause:autoPauseDelay}" -o json
    # this machine's public IP, read from the SQL gateway's own rejection message (no third-party IP service)
    local ip
    ip="$("$PY" -m azure_deploy.client_ip)"
    if [ -n "$ip" ]; then
        az sql server firewall-rule create -g "$RG" -s "$SQLSRV" -n ClientIP --start-ip-address "$ip" \
            --end-ip-address "$ip" -o none
        echo "firewall rule ClientIP added"
    fi
}

step_sqlbuild() {
    log "run the T-SQL build in Azure SQL (raw load, ref, staging, marts, validation, analytics, triage)"
    "$PY" -m azure_deploy.sql_build
}

step_adf() {
    log "data factory $ADF with a system-assigned managed identity"
    az rest --method put --url "${ARM}/providers/Microsoft.DataFactory/factories/${ADF}?api-version=2018-06-01" \
        --body "{\"location\": \"${LOC}\", \"identity\": {\"type\": \"SystemAssigned\"}, \"tags\": {\"project\": \"tariff-refund-triage\"}}" -o none
    local pid app st_id
    pid="$(az rest --method get --url "${ARM}/providers/Microsoft.DataFactory/factories/${ADF}?api-version=2018-06-01" --query identity.principalId -o tsv)"
    st_id="$(az storage account show -n "$ST" -g "$RG" --query id -o tsv)"
    if [ "$(az role assignment list --assignee "$pid" --scope "$st_id" --role "Storage Blob Data Contributor" --query 'length(@)' -o tsv)" = "0" ]; then
        az role assignment create --assignee-object-id "$pid" --assignee-principal-type ServicePrincipal \
            --role "Storage Blob Data Contributor" --scope "$st_id" -o none
    fi
    echo "ADF identity has Storage Blob Data Contributor on $ST"
    # contained database user for the managed identity (created from its application id; see azure_deploy/sql_build)
    app="$(az ad sp show --id "$pid" --query appId -o tsv)"
    "$PY" -m azure_deploy.sql_build --adf-user "$ADF" "$app"
}

step_deploy() {
    log "deploy linked services, datasets, data flow and pipeline from handoff/adf_fabric"
    "$PY" -m azure_deploy.adf deploy --factory "$ADF" --rg "$RG" --sub "$SUB" --storage "$ST" \
        --sql-server "${SQLSRV}.database.windows.net" --database "$DB"
}

step_run() {
    log "trigger the ADF pipeline once and wait for it"
    "$PY" -m azure_deploy.adf run --factory "$ADF" --rg "$RG" --sub "$SUB"
}

step_reconcile() {
    log "reconcile Azure SQL with outputs/metrics.json"
    "$PY" -m azure_deploy.reconcile
}

STEPS=("$@")
[ ${#STEPS[@]} -eq 0 ] && STEPS=(providers group budget storage upload sql sqlbuild adf deploy reconcile)
"$PY" -m pip install -q -r requirements-azure.txt
for s in "${STEPS[@]}"; do "step_$s"; done
log "done: resource group $RG"
