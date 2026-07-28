#!/usr/bin/env bash
#
# End-to-end smoke test: full Phase A + Phase B happy path via the live HTTP API.
#
# Prerequisites:
#   - Django dev server running on localhost:8000
#   - Catalog seeded (python manage.py setup_game --slug delta_force ...)
#   - jq installed
#
set -euo pipefail

BASE_URL="http://localhost:8000/api/v1"
WEBHOOK_SECRET="dev-fake-webhook-secret"
TS=$(date +%s)
SELLER_USER="smoke_seller_${TS}"
BUYER_USER="smoke_buyer_${TS}"
PASSWORD="SmokeTest123!Pass"

# -- Helpers ------------------------------------------------------------------

step() { printf '\n=== %s ===\n' "$1"; }
ok()   { printf '  [OK] %s\n' "$1"; }
fail() { printf '  [FAIL] %s\n' "$1"; exit 1; }

# GET <path> [token]
api_get() {
    local path=$1 token=${2:-}
    if [ -n "$token" ]; then
        curl -s "${BASE_URL}${path}" -H "Authorization: Bearer ${token}"
    else
        curl -s "${BASE_URL}${path}"
    fi
}

# POST <path> <json> [token] [secret]
api_post() {
    local path=$1 data=$2 token=${3:-} secret=${4:-}
    local args=(-s -X POST "${BASE_URL}${path}" -H "Content-Type: application/json")
    if [ -n "$token" ]; then
        args+=(-H "Authorization: Bearer ${token}")
    fi
    if [ -n "$secret" ]; then
        args+=(-H "X-Fake-Payment-Secret: ${secret}")
    fi
    if [ -n "$data" ]; then
        args+=(-d "$data")
    fi
    curl "${args[@]}"
}

# Assert a JSON field equals an expected value.
# assert_eq <json> <jq-expr> <expected> <label>
assert_eq() {
    local json=$1 expr=$2 expected=$3 label=$4
    local actual
    actual=$(printf '%s' "$json" | jq -r "$expr")
    if [ "$actual" = "$expected" ]; then
        ok "${label} = ${actual}"
    else
        fail "${label}: expected '${expected}', got '${actual}'"
    fi
}

# Assert a raw string equals an expected value (for non-JSON output).
assert_str() {
    local actual=$1 expected=$2 label=$3
    if [ "$actual" = "$expected" ]; then
        ok "${label} = ${actual}"
    else
        fail "${label}: expected '${expected}', got '${actual}'"
    fi
}

# -- 1. Health check ----------------------------------------------------------

step "1. Health check"
HEALTH=$(api_get /health/ | jq -r .status)
assert_str "$HEALTH" "ok" "Server health"

# -- 2. Register seller + buyer -----------------------------------------------

step "2. Register seller + buyer"
api_post /auth/register/ "{\"username\":\"${SELLER_USER}\",\"password\":\"${PASSWORD}\"}" >/dev/null
ok "Seller registered: ${SELLER_USER}"
api_post /auth/register/ "{\"username\":\"${BUYER_USER}\",\"password\":\"${PASSWORD}\"}" >/dev/null
ok "Buyer registered: ${BUYER_USER}"

# -- 3. Obtain JWT tokens -----------------------------------------------------

step "3. Obtain JWT tokens"
SELLER_TOKEN=$(api_post /auth/token/ "{\"username\":\"${SELLER_USER}\",\"password\":\"${PASSWORD}\"}" | jq -r .access)
[ -n "$SELLER_TOKEN" ] && [ "$SELLER_TOKEN" != "null" ] && ok "Seller token obtained" || fail "Failed to get seller token"
BUYER_TOKEN=$(api_post /auth/token/ "{\"username\":\"${BUYER_USER}\",\"password\":\"${PASSWORD}\"}" | jq -r .access)
[ -n "$BUYER_TOKEN" ] && [ "$BUYER_TOKEN" != "null" ] && ok "Buyer token obtained" || fail "Failed to get buyer token"

# -- 4. Get offering ID -------------------------------------------------------

step "4. Get offering"
OFFERINGS=$(api_get /offerings/)
OFFERING_ID=$(printf '%s' "$OFFERINGS" | jq '.[0].id')
OFFERING_NAME=$(printf '%s' "$OFFERINGS" | jq -r '.[0] | .game.name + " x " + .service_type.name')
ok "Offering ID: ${OFFERING_ID} (${OFFERING_NAME})"

# -- 5. Seller creates listing (pending_review) --------------------------------

step "5. Seller creates listing"
LISTING_JSON=$(api_post /listings/ \
    "{\"offering_id\":${OFFERING_ID},\"title\":\"Smoke Test Account\",\"description\":\"Low KD account\",\"rent\":\"10.00\",\"deposit\":\"20.00\",\"rental_days\":3}" \
    "$SELLER_TOKEN")
LISTING_ID=$(printf '%s' "$LISTING_JSON" | jq -r .id)
assert_eq "$LISTING_JSON" .status pending_review "Listing status"
ok "Listing ID: ${LISTING_ID}"

# -- 6. Manager approves listing (shell) --------------------------------------

step "6. Manager approves listing (shell)"
APPROVE_OUT=$(python manage.py shell -c "
from apps.listings.services.lifecycle import approve_listing
from apps.listings.models import Listing
l = Listing.objects.get(pk=${LISTING_ID})
approve_listing(listing=l)
print(l.status)
" 2>&1 | tail -1)
assert_str "$APPROVE_OUT" active "Listing status after approve"

# Verify listing is now publicly visible
PUB=$(api_get /listings/)
PUB_COUNT=$(printf '%s' "$PUB" | jq "[.[] | select(.id == ${LISTING_ID})] | length")
[ "$PUB_COUNT" = "1" ] && ok "Listing visible in public list" || fail "Listing not in public list"

# -- 7. Buyer places order ----------------------------------------------------

step "7. Buyer places order"
ORDER_JSON=$(api_post /orders/ "{\"listing_id\":${LISTING_ID}}" "$BUYER_TOKEN")
ORDER_ID=$(printf '%s' "$ORDER_JSON" | jq -r .id)
assert_eq "$ORDER_JSON" .status pending "Order status"
assert_eq "$ORDER_JSON" .rent 10.00 "Order rent snapshot"
assert_eq "$ORDER_JSON" .deposit 20.00 "Order deposit snapshot"
ok "Order ID: ${ORDER_ID}"

# -- 8. Buyer starts checkout (Phase B gateway) --------------------------------

step "8. Buyer starts checkout"
PAYMENT_JSON=$(api_post "/orders/${ORDER_ID}/payments/" "" "$BUYER_TOKEN")
PAYMENT_ID=$(printf '%s' "$PAYMENT_JSON" | jq -r .id)
assert_eq "$PAYMENT_JSON" .provider fake "Payment provider"
assert_eq "$PAYMENT_JSON" .status created "Payment status"
assert_eq "$PAYMENT_JSON" .amount 30.00 "Payment amount (rent+deposit)"
ok "Payment ID: ${PAYMENT_ID}"

# -- 9. Simulate payment success (fake webhook) --------------------------------

step "9. Fake webhook -- mark payment succeeded"
WEBHOOK_JSON=$(api_post /payments/fake/webhook/ "{\"payment_id\":${PAYMENT_ID}}" "" "$WEBHOOK_SECRET")
assert_eq "$WEBHOOK_JSON" .status succeeded "Payment status after webhook"
ok "Payment succeeded via webhook"

# -- 10. Verify Phase A side effects ------------------------------------------

step "10. Verify Phase A side effects"
ORDER_JSON=$(api_get "/orders/${ORDER_ID}/" "$BUYER_TOKEN")
assert_eq "$ORDER_JSON" .status paid "Order status"
PAID_AT=$(printf '%s' "$ORDER_JSON" | jq -r .paid_at)
ENDS_AT=$(printf '%s' "$ORDER_JSON" | jq -r .ends_at)
[ "$PAID_AT" != "null" ] && ok "paid_at is set" || fail "paid_at is null"
[ "$ENDS_AT" != "null" ] && ok "ends_at is set" || fail "ends_at is null"

# Check listing is rented (via seller /mine/ -- public detail hides non-active)
MINE_JSON=$(api_get /listings/mine/ "$SELLER_TOKEN")
LISTING_STATUS=$(printf '%s' "$MINE_JSON" | jq -r ".[] | select(.id == ${LISTING_ID}) | .status")
assert_str "$LISTING_STATUS" rented "Listing status (via /mine/)"

# -- 11. Dual confirm login -> active -----------------------------------------

step "11. Dual confirm login"
api_post "/orders/${ORDER_ID}/confirm-login/" "" "$BUYER_TOKEN" >/dev/null
ok "Buyer confirmed login"
api_post "/orders/${ORDER_ID}/confirm-login/" "" "$SELLER_TOKEN" >/dev/null
ok "Seller confirmed login"
ORDER_JSON=$(api_get "/orders/${ORDER_ID}/" "$BUYER_TOKEN")
assert_eq "$ORDER_JSON" .status active "Order status after dual confirm"

# -- 12. Complete the rental (advance time + run command) ----------------------

step "12. Complete the rental"
BACKDATE_OUT=$(python manage.py shell -c "
from django.utils import timezone
from datetime import timedelta
from apps.orders.models import Order
o = Order.objects.get(pk=${ORDER_ID})
o.ends_at = timezone.now() - timedelta(minutes=1)
o.save(update_fields=['ends_at', 'updated_at'])
print('backdated')
" 2>&1 | tail -1)
assert_str "$BACKDATE_OUT" backdated "ends_at backdated"

COMPLETED=$(python manage.py complete_expired_orders 2>&1 | tail -1)
ok "complete_expired_orders: ${COMPLETED}"

ORDER_JSON=$(api_get "/orders/${ORDER_ID}/" "$BUYER_TOKEN")
assert_eq "$ORDER_JSON" .status completed "Order status after complete"

# Verify listing returned to active
MINE_JSON=$(api_get /listings/mine/ "$SELLER_TOKEN")
LISTING_STATUS=$(printf '%s' "$MINE_JSON" | jq -r ".[] | select(.id == ${LISTING_ID}) | .status")
assert_str "$LISTING_STATUS" active "Listing status (back to active)"

# -- 13. Verify disbursements auto-created (Phase B signals) -------------------

step "13. Verify disbursements auto-created"
DISB=$(python manage.py shell -c "
import json
from apps.payments.models import Disbursement
qs = Disbursement.objects.filter(order_id=${ORDER_ID}).order_by('type')
print(json.dumps([{'type': d.type, 'status': d.status, 'amount': str(d.amount)} for d in qs]))
" 2>&1 | tail -1)
DISB_COUNT=$(printf '%s' "$DISB" | jq length)
[ "$DISB_COUNT" = "2" ] && ok "2 disbursements created" || fail "Expected 2 disbursements, got ${DISB_COUNT}: ${DISB}"

DR_STATUS=$(printf '%s' "$DISB" | jq -r '.[] | select(.type == "deposit_refund") | .status')
SP_STATUS=$(printf '%s' "$DISB" | jq -r '.[] | select(.type == "seller_payout") | .status')
assert_str "$DR_STATUS" pending_approval "Deposit refund status"
assert_str "$SP_STATUS" pending_approval "Seller payout status"

DR_AMT=$(printf '%s' "$DISB" | jq -r '.[] | select(.type == "deposit_refund") | .amount')
SP_AMT=$(printf '%s' "$DISB" | jq -r '.[] | select(.type == "seller_payout") | .amount')
assert_str "$DR_AMT" 20.00 "Deposit refund amount"
assert_str "$SP_AMT" 10.00 "Seller payout amount"

# -- 14. Manager approves + executes disbursements ----------------------------

step "14. Manager approves + executes disbursements"
EXEC_OUT=$(python manage.py shell -c "
from apps.payments.services.execute_disbursement import approve_and_execute_disbursement
from apps.payments.models import Disbursement
results = []
for d in Disbursement.objects.filter(order_id=${ORDER_ID}, status='pending_approval'):
    d = approve_and_execute_disbursement(disbursement=d)
    results.append(d.type + '=' + d.status)
print(','.join(results))
" 2>&1 | tail -1)
echo "$EXEC_OUT" | grep -q 'deposit_refund=executed' && ok "Deposit refund executed (gateway refund)" || fail "Deposit refund not executed: ${EXEC_OUT}"
echo "$EXEC_OUT" | grep -q 'seller_payout=executed' && ok "Seller payout executed (wallet credit)" || fail "Seller payout not executed: ${EXEC_OUT}"

# -- 15. Verify seller wallet balance + personal summary ----------------------

step "15. Verify seller wallet + personal summary"
BALANCE=$(python manage.py shell -c "
from apps.users.models import UserProfile
from django.contrib.auth import get_user_model
User = get_user_model()
u = User.objects.get(username='${SELLER_USER}')
p, _ = UserProfile.objects.get_or_create(user=u)
print(p.balance)
" 2>&1 | tail -1)
assert_str "$BALANCE" 10.00 "Seller wallet balance (rent amount)"

SUMMARY=$(api_get /personal/summary/ "$SELLER_TOKEN")
assert_eq "$SUMMARY" .balance 10.00 "Personal summary balance"
assert_eq "$SUMMARY" .active_listings_count 1 "Personal summary active listings"
ok "Personal summary reflects payout"

# -- Done ---------------------------------------------------------------------

step "SMOKE TEST PASSED"
echo "  Order #${ORDER_ID}: pending -> paid -> active -> completed"
echo "  Listing #${LISTING_ID}: pending_review -> active -> rented -> active"
echo "  Payment #${PAYMENT_ID}: created -> succeeded (fake gateway)"
echo "  Disbursements: deposit_refund + seller_payout -> executed"
echo "  Seller wallet: 10.00 CNY credited"
