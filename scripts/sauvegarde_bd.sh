#!/usr/bin/env bash
# Sauvegarde PostgreSQL chiffrée vers Cloudflare R2 (compatible S3).
# Variables obligatoires : DATABASE_URL, SAUVEGARDE_CLE,
# STORAGE_S3_BUCKET, STORAGE_S3_ENDPOINT_URL, STORAGE_S3_ACCESS_KEY_ID,
# STORAGE_S3_SECRET_ACCESS_KEY. Optionnelles : SAUVEGARDE_PREFIX
# (défaut : sauvegardes), SAUVEGARDE_RETENTION_JOURS (défaut : 30).
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL est obligatoire}"
: "${SAUVEGARDE_CLE:?SAUVEGARDE_CLE (phrase secrète de chiffrement) est obligatoire}"
: "${STORAGE_S3_BUCKET:?STORAGE_S3_BUCKET est obligatoire}"
: "${STORAGE_S3_ENDPOINT_URL:?STORAGE_S3_ENDPOINT_URL est obligatoire}"
: "${STORAGE_S3_ACCESS_KEY_ID:?STORAGE_S3_ACCESS_KEY_ID est obligatoire}"
: "${STORAGE_S3_SECRET_ACCESS_KEY:?STORAGE_S3_SECRET_ACCESS_KEY est obligatoire}"

PREFIX="${SAUVEGARDE_PREFIX:-sauvegardes}"
PREFIX="${PREFIX%/}"
RETENTION_JOURS="${SAUVEGARDE_RETENTION_JOURS:-30}"

for commande in pg_dump openssl aws; do
  if ! command -v "$commande" >/dev/null 2>&1; then
    echo "Commande introuvable : $commande" >&2
    exit 1
  fi
done

export AWS_ACCESS_KEY_ID="$STORAGE_S3_ACCESS_KEY_ID"
export AWS_SECRET_ACCESS_KEY="$STORAGE_S3_SECRET_ACCESS_KEY"
export AWS_DEFAULT_REGION="${STORAGE_S3_REGION:-auto}"

dossier_temporaire="$(mktemp -d)"
trap 'rm -rf "$dossier_temporaire"' EXIT

horodatage="$(date -u +%Y%m%d-%H%M%S)"
nom="wona-${horodatage}.dump.enc"
fichier="${dossier_temporaire}/${nom}"

pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" \
  | openssl enc -aes-256-cbc -salt -pbkdf2 -pass env:SAUVEGARDE_CLE \
  > "$fichier"

if [ ! -s "$fichier" ]; then
  echo "La sauvegarde produite est vide." >&2
  exit 1
fi

aws s3 cp "$fichier" "s3://${STORAGE_S3_BUCKET}/${PREFIX}/${nom}" \
  --endpoint-url "$STORAGE_S3_ENDPOINT_URL" --only-show-errors

echo "Sauvegarde envoyée : s3://${STORAGE_S3_BUCKET}/${PREFIX}/${nom}"

# Purge des sauvegardes plus anciennes que la durée de rétention.
date_limite="$(date -u -d "${RETENTION_JOURS} days ago" +%Y%m%d)"
cles="$(aws s3api list-objects-v2 \
  --bucket "$STORAGE_S3_BUCKET" \
  --prefix "${PREFIX}/" \
  --endpoint-url "$STORAGE_S3_ENDPOINT_URL" \
  --query 'Contents[].Key' --output text 2>/dev/null || true)"

for cle in $cles; do
  base="${cle##*/}"
  if [[ "$base" =~ ^wona-([0-9]{8})-[0-9]{6}\.dump\.enc$ ]]; then
    if [[ "${BASH_REMATCH[1]}" < "$date_limite" ]]; then
      aws s3 rm "s3://${STORAGE_S3_BUCKET}/${cle}" \
        --endpoint-url "$STORAGE_S3_ENDPOINT_URL" --only-show-errors
      echo "Ancienne sauvegarde supprimée : ${cle}"
    fi
  fi
done
