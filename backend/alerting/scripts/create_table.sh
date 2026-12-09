#!/usr/bin/env bash
# Creates the Alerts DynamoDB table (run again after the sandbox account is reset).
# Usage (from backend/alerting):  bash scripts/create_table.sh
aws dynamodb create-table --table-name Alerts --attribute-definitions AttributeName=id,AttributeType=S --key-schema AttributeName=id,KeyType=HASH --billing-mode PAY_PER_REQUEST