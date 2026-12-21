#!/usr/bin/env bash
# Delete the whole Azure deployment: the resource group rg-tariff-refund-triage and everything in it (storage,
# Azure SQL, data factory, budget, role assignments scoped to it). Nothing outside the group is touched.
# Not part of make all. Run it when the demo is over:  make azure-down  (asks for confirmation)
set -euo pipefail
cd "$(dirname "$0")/.."
AZ="${AZ:-./.azcli/bin/python -m azure.cli}"
az() { $AZ "$@"; }
RG="rg-tariff-refund-triage"
if [ "$(az group exists -n "$RG")" != "true" ]; then echo "$RG does not exist"; exit 0; fi
az resource list -g "$RG" --query "[].{name:name,type:type}" -o table
read -r -p "Delete resource group $RG and everything above? Type the group name to confirm: " answer
[ "$answer" = "$RG" ] || { echo "not deleted"; exit 1; }
az group delete -n "$RG" --yes --no-wait
echo "deletion of $RG started (takes a few minutes); the SQL admin password in .env is now useless and can be removed"
