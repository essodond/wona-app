#!/usr/bin/env bash
# Restaure une sauvegarde PostgreSQL chiffrée.
# Usage :
#   CONFIRMER_RESTAURATION=oui DATABASE_URL=... SAUVEGARDE_CLE=... \
#     scripts/restauration_bd.sh /chemin/wona-20261217-030000.dump.enc
#   CONFIRMER_RESTAURATION=oui DATABASE_URL=... SAUVEGARDE_CLE=... \
#     STORAGE_S3_BUCKET=... STORAGE_S3_ENDPOINT_URL=... \
#     STORAGE_S3_ACCESS_KEY_ID=... STORAGE_S3_SECRET_ACCESS_KEY=... \
#     scripts/restauration_bd.sh --s3 sauvegardes/wona-20261217-030000.dump.enc
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL est obligatoire}"
: "${SAUVEGARDE_CLE:?SAUVEGARDE_CLE (phrase secrète de chiffrement) est obligatoire}"

if [ "${CONFIRMER_RESTAURATION:-}" != "oui" ]; then
  echo "Restauration refusée : définissez CONFIRMER_RESTAURATION=oui (écrase les données actuelles)." >&2
  exit 2
fi

if [ "$#" -lt 1 ]; then
  echo "Indiquez un fichier de sauvegarde ou --s3 <clé>." >&2
  exit 1
fi

for commande in openssl pg_restore; do
  if ! command -v "$commande" >/dev/null 2>&1; then
    echo "Commande introuvable : $commande" >&2
    exit 1
  fi
done

dossier_temporaire="$(mktemp -d)"
trap 'rm -rf "$dossier_temporaire"' EXIT

if [ "$1" = "--s3" ]; then
  if [ "$#" -lt 2 ]; then
    echo "Clé S3 manquante après --s3." >&2
    exit 1
  fi
  : "${STORAGE_S3_BUCKET:?STORAGE_S3_BUCKET est obligatoire pour --s3}"
  : "${STORAGE_S3_ENDPOINT_URL:?STORAGE_S3_ENDPOINT_URL est obligatoire pour --s3}"
  : "${STORAGE_S3_ACCESS_KEY_ID:?STORAGE_S3_ACCESS_KEY_ID est obligatoire pour --s3}"
  : "${STORAGE_S3_SECRET_ACCESS_KEY:?STORAGE_S3_SECRET_ACCESS_KEY est obligatoire pour --s3}"
  if ! command -v aws >/dev/null 2>&1; then
    echo "Commande introuvable : aws" >&2
    exit 1
  fi
  export AWS_ACCESS_KEY_ID="$STORAGE_S3_ACCESS_KEY_ID"
  export AWS_SECRET_ACCESS_KEY="$STORAGE_S3_SECRET_ACCESS_KEY"
  export AWS_DEFAULT_REGION="${STORAGE_S3_REGION:-auto}"
  fichier="${dossier_temporaire}/sauvegarde.dump.enc"
  aws s3 cp "s3://${STORAGE_S3_BUCKET}/$2" "$fichier" \
    --endpoint-url "$STORAGE_S3_ENDPOINT_URL" --only-show-errors
else
  fichier="$1"
fi

if [ ! -f "$fichier" ]; then
  echo "Fichier de sauvegarde introuvable : $fichier" >&2
  exit 1
fi

openssl enc -d -aes-256-cbc -pbkdf2 -pass env:SAUVEGARDE_CLE -in "$fichier" \
  | pg_restore --clean --if-exists --no-owner --no-acl \
      --single-transaction --exit-on-error --dbname="$DATABASE_URL"

echo "Restauration terminée. Relancez les migrations et vérifiez /api/health/."
