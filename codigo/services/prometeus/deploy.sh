#!/usr/bin/env bash
# Deploy do Prometeus no Cloud Run — feito para rodar no CLOUD SHELL
# (console.cloud.google.com → ícone ">_" no topo), que já vem logado e com gcloud.
#
#   git clone https://github.com/aquarius-social/Aquarius-Rede-Social.git
#   cd Aquarius-Rede-Social/codigo/services/prometeus
#   bash deploy.sh
#
# Na 1ª vez o script pede a chave da Anthropic com `read -s` (não aparece na tela,
# não vai para o histórico) e a guarda no Secret Manager. Nas próximas, reaproveita.
# A chave NUNCA vai para variável de ambiente em texto, comando ou chat.
set -euo pipefail

PROJETO="${PROJETO:-aquarius-prometeus}"
REGIAO="${REGIAO:-southamerica-east1}"      # São Paulo
SERVICO="${SERVICO:-prometeus}"
SEGREDO="anthropic-api-key"

# Leitura só das views ouro, protegida por RLS/GRANT. A chave anon é PÚBLICA
# (já vai no bundle do app); não é a service key.
SUPABASE_URL="https://nqebfmyzchpkufsytvyf.supabase.co"
SUPABASE_ANON_KEY="${SUPABASE_ANON_KEY:-eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5xZWJmbXl6Y2hwa3Vmc3l0dnlmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODU0OTA5NTgsImV4cCI6MjEwMTA2Njk1OH0.M2X8uLEGGITDlH3XC9NY0CWP_GkuEOXWEZa_4GjONuk}"

gcloud config set project "$PROJETO" >/dev/null
echo ">> Ativando APIs (Run, Build, Artifact Registry, Secret Manager)…"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com >/dev/null

if ! gcloud secrets describe "$SEGREDO" >/dev/null 2>&1; then
  echo ">> Cole a chave da Anthropic (sk-ant-…) e tecle Enter (não aparece na tela):"
  read -rs CHAVE; echo
  [ -n "$CHAVE" ] || { echo "chave vazia — abortando"; exit 1; }
  printf '%s' "$CHAVE" | gcloud secrets create "$SEGREDO" --data-file=- >/dev/null
  unset CHAVE
  echo ">> Segredo '$SEGREDO' criado."
else
  echo ">> Segredo '$SEGREDO' já existe — reaproveitando."
fi

NUM=$(gcloud projects describe "$PROJETO" --format='value(projectNumber)')
gcloud secrets add-iam-policy-binding "$SEGREDO" \
  --member="serviceAccount:${NUM}-compute@developer.gserviceaccount.com" \
  --role=roles/secretmanager.secretAccessor >/dev/null

echo ">> Publicando (build a partir do código, ~3–5 min)…"
# max-instances baixo: o endpoint é público e cada pergunta custa crédito da
# Anthropic. O teto de GASTO de verdade fica no Console da Anthropic.
gcloud run deploy "$SERVICO" \
  --source . \
  --region "$REGIAO" \
  --allow-unauthenticated \
  --set-env-vars "SUPABASE_URL=${SUPABASE_URL},SUPABASE_ANON_KEY=${SUPABASE_ANON_KEY}" \
  --set-secrets "ANTHROPIC_API_KEY=${SEGREDO}:latest" \
  --max-instances 2 \
  --concurrency 10 \
  --memory 512Mi \
  --timeout 120

URL=$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format='value(status.url)')
echo ">> URL: $URL"
echo ">> Teste de saúde:"; curl -fsS "$URL/saude"; echo
echo ">> Pergunta real (gasta alguns centavos):"
curl -fsS -X POST "$URL/perguntar" -H 'Content-Type: application/json' \
  -d '{"pergunta":"Quanto a Câmara gastou com cota parlamentar em março de 2024?"}' | head -c 1500; echo
echo
echo ">> Próximo passo: na Vercel (projeto aquarius-rede-social-app), defina"
echo "   EXPO_PUBLIC_PROMETEUS_URL=$URL  e faça redeploy."
