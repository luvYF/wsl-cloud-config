#!/usr/bin/env bash
# API-only Cloudflare Tunnel setup: avoids the Zero Trust dashboard payment-details step.
# Usage:
#   CF_ACCOUNT_ID=... CF_API_TOKEN=... CF_ZONE_ID=... CF_HOSTNAME=wsl.example.com \
#     LOCAL_SERVICE=http://127.0.0.1:8080 bash scripts/setup-cf-tunnel.sh
#   CF_API_TOKEN=... bash scripts/setup-cf-tunnel.sh --check   # token check only
set -euo pipefail

API="https://api.cloudflare.com/client/v4"

cf_call() {
  local out
  out=$(curl -sS "$@" -H "Authorization: Bearer $CF_API_TOKEN" -H "Content-Type: application/json")
  if ! printf '%s' "$out" | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("success") else 1)'; then
    echo "Cloudflare API error: $out" >&2
    return 1
  fi
  printf '%s' "$out"
}
cf_get()  { cf_call "$API$1"; }
cf_post() { cf_call -X POST -d "$2" "$API$1"; }
cf_put()  { cf_call -X PUT  -d "$2" "$API$1"; }

jget() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("result",{}).get(sys.argv[1],""))' "$1"; }

: "${CF_API_TOKEN:?Set CF_API_TOKEN (Account: Cloudflare Tunnel Edit + Zone: DNS Edit)}"

echo "[1/5] Verify API token..."
VERIFY=$(cf_get /user/tokens/verify)
printf '%s' "$VERIFY" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  token:", d.get("success"), d.get("messages"))'
[ "${1:-}" = "--check" ] && exit 0

: "${CF_ACCOUNT_ID:?Set CF_ACCOUNT_ID}"
: "${CF_ZONE_ID:?Set CF_ZONE_ID}"
: "${CF_HOSTNAME:?Set CF_HOSTNAME, e.g. wsl.example.com}"
: "${TUNNEL_NAME:=wsl-tunnel}"
: "${LOCAL_SERVICE:=http://127.0.0.1:8080}"

echo "[2/5] Create named tunnel..."
CREATE_JSON=$(cf_post "/accounts/$CF_ACCOUNT_ID/cfd_tunnel" "{\"name\":\"$TUNNEL_NAME\",\"config_src\":\"cloudflare\"}")
TUNNEL_ID=$(printf '%s' "$CREATE_JSON" | jget id)
TUNNEL_TOKEN=$(printf '%s' "$CREATE_JSON" | jget token)
[ -n "$TUNNEL_ID" ] && [ -n "$TUNNEL_TOKEN" ] || { echo "$CREATE_JSON"; exit 1; }
echo "  tunnel_id=$TUNNEL_ID"
printf '%s' "$TUNNEL_TOKEN" > /tmp/cf-tunnel-token
chmod 600 /tmp/cf-tunnel-token

echo "[3/5] Configure ingress ($CF_HOSTNAME -> $LOCAL_SERVICE)..."
cf_put "/accounts/$CF_ACCOUNT_ID/cfd_tunnel/$TUNNEL_ID/configurations" \
  "{\"config\":{\"ingress\":[{\"hostname\":\"$CF_HOSTNAME\",\"service\":\"$LOCAL_SERVICE\",\"originRequest\":{}},{\"service\":\"http_status:404\"}]}}" > /dev/null

echo "[4/5] Create proxied CNAME..."
cf_post "/zones/$CF_ZONE_ID/dns_records" \
  "{\"type\":\"CNAME\",\"proxied\":true,\"name\":\"$CF_HOSTNAME\",\"content\":\"$TUNNEL_ID.cfargotunnel.com\"}" > /dev/null

echo "[5/5] Install cloudflared service..."
sudo cloudflared service install "$TUNNEL_TOKEN"
sudo systemctl enable --now cloudflared || true
sleep 5
cf_get "/accounts/$CF_ACCOUNT_ID/cfd_tunnel/$TUNNEL_ID" | python3 -c 'import json,sys; d=json.load(sys.stdin)["result"]; print("  status:", d.get("status"), "connections:", len(d.get("connections",[])))'
echo "Done. Public URL: https://$CF_HOSTNAME"
