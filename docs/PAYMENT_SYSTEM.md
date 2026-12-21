# Ujuzi.Space Payment System

All money movement uses M-Pesa (Safaricom Daraja STK Push). Payments are
initiated from server-rendered views; there are no payment endpoints in the
REST API. Amounts are in KES and stored as `Decimal`.

---

## Components

| Component | Location |
|---|---|
| Daraja client (`MpesaService`: token, STK push, STK query) and callback helpers | `payments/providers/mpesa.py` |
| Appointment callback processing | `payments/callbacks.py` |
| Wallet credit and escrow transitions (`AppointmentPaymentService`, `EscrowService`) | `payments/services.py` |
| Reconciliation task | `payments/tasks.py` (`reconcile_pending_mpesa_payments`, every 10 min) |
| Asset purchase reconciliation | `marketplace.tasks.reconcile_pending_asset_purchases` (every 10 min) |

Models: `payments.Payment` (appointment payments), `Wallet`,
`WalletTransaction` (DEPOSIT, WITHDRAWAL, EARNING, REFUND, FEE), `Payout`
(PENDING, PROCESSED, REJECTED); plus `profiles.Sponsorship`,
`marketplace.TemplatePurchase`, `retainers.RetainerSubscription`, and
`jobs.JobMilestone`.

---

## What can be paid for

| Flow | Initiated from | Callback |
|---|---|---|
| Booked session with a creator | `/appointments/<id>/checkout/` | `/webhooks/mpesa/appointment/` |
| Profile promotion (weekly / monthly boost) | `/creator/promote/pay/` | `/webhooks/mpesa/sponsorship/` |
| Marketplace asset | `/marketplace/<id>/purchase/` | `/webhooks/mpesa/asset-purchase/` |
| Retainer subscription | `/retainer/<plan_id>/subscribe/` | none (see note) |
| Job milestone (escrow) | `/milestones/<id>/fund/` | none (see note) |

Note: retainer subscriptions are created ACTIVE as soon as Daraja accepts the
STK push (the `CheckoutRequestID` is stored as `payment_reference`); there is no
dedicated callback route. Milestone funding sends an STK push, but no callback
route currently moves a milestone to FUNDED (`EscrowService.fund_milestone`
exists for that transition).

### Callback verification

Daraja callbacks carry no signature header. `_verify_mpesa_callback` reads the
`CheckoutRequestID` from the payload and confirms the result with an
authenticated `stk_push_query` against Daraja before any local settlement:

- verification fails -> `403`;
- Daraja unreachable -> `503` so the callback can be retried;
- in `DEBUG` with `MPESA_MOCK_ENABLED` (default on) verification is skipped
  for local simulation (`/dev/simulate-callback/`).

Callbacks are also checked for amount match and processed idempotently
(row locks; a payment already COMPLETED/FAILED is not settled twice).

### Appointment payments

1. Client checks out; STK push sent; `Payment` created as PENDING.
2. Verified callback marks the payment COMPLETED and the appointment confirmed.
3. `AppointmentPaymentService.credit_creator_wallet` credits the creator's
   wallet with the amount minus `PLATFORM_COMMISSION_RATE` (0.07) and records
   an EARNING transaction. Duplicate callbacks do not double-credit.
4. Payments with no callback after 5 minutes (up to 24 hours) are reconciled by
   querying Daraja.

### Marketplace asset purchases

Purchase completion locks the `TemplatePurchase`, then commits the buyer's
entitlement, the template `sales_count`, and the seller notification in one
transaction. Purchased assets appear in `/marketplace/library/`.

---

## Escrow milestones

`jobs.JobMilestone` status: PENDING -> FUNDED -> SUBMITTED -> RELEASED
(or DISPUTED, set by staff).

| Step | Who | Route |
|---|---|---|
| Create milestones | Client | `/jobs/<job_id>/milestones/` |
| Fund (STK push) | Client | `/milestones/<id>/fund/` |
| Request release (submit work) | Assigned creator | `/milestones/<id>/request-release/` |
| Release | Client | `/milestones/<id>/release/` |

On release, `EscrowService.release_milestone` credits the creator's wallet with
the milestone amount minus the platform fee and records an EARNING
transaction. Staff can monitor milestones, send reminders, mark work
submitted, or flag disputes in `/portal/admin/escrow/`.

Funding, release and payout views require sensitive-action protection
(MFA + recent re-authentication in production).

---

## Wallet and payouts

- Creators see their wallet at `/dashboard/wallet/` and earnings at
  `/creator/earnings/`.
- `/creator/payout/request/` creates a PENDING `Payout` for the full available
  balance to the creator profile phone number, if the balance is at least
  `MIN_PAYOUT_AMOUNT` (KES 50). Extra checks: login within the last 24 hours,
  and no profile change in the last 2 hours since the last login.
- Staff approve (PROCESSED) or reject payouts at `/portal/admin/payouts/`;
  disbursement itself is handled outside the application.

---

## Configuration

| Variable | Purpose |
|---|---|
| `MPESA_ENVIRONMENT` | `sandbox` or `production` |
| `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET` | Daraja app credentials |
| `MPESA_SHORTCODE`, `MPESA_PASSKEY` | STK push shortcode and passkey |
| `MPESA_CALLBACK_URL` | Public callback base URL |
| `MPESA_REQUEST_TIMEOUT` | Daraja HTTP timeout in seconds (default 15) |
| `MPESA_MOCK_ENABLED` | Mock Daraja in `DEBUG` only (default on) |

`PLATFORM_COMMISSION_RATE` (0.07) and `MIN_PAYOUT_AMOUNT` (50) are settings in
`config/settings/components/third_party.py`.

---

## Related Documentation

- [Feature Catalog](FEATURE_CATALOG.md)
- [Configuration Reference](CONFIGURATION_REFERENCE.md)
- [Product Transition](PRODUCT_TRANSITION.md) (payment copy rules)
