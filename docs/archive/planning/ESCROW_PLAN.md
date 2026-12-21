# 🛡️ Escrow System Implementation Plan

## Objective

To build a secure **Milestone-based Escrow System** where clients fund work upfront, but money is only released to the advocate upon approval. This builds trust and ensures payment security for both parties.

## 1. Database Schema Changes (`core/models.py`)

### A. New Model: `JobMilestone`

Represents a chunk of work that needs to be funded and completed.

- `job`: ForeignKey to `LegalJob`
- `title`: CharField (e.g., "First Draft")
- `amount`: DecimalField
- `status`: Enum
  - `PENDING`: Created, not funded.
  - `FUNDED`: Client paid, money held by platform.
  - `SUBMITTED`: Advocate requested release.
  - `RELEASED`: Client approved, money sent to advocate.
  - `DISPUTED`: Issue raised.
- `created_at` / `updated_at`

### B. New Model: `EscrowTransaction` (Optional, or use `Payment`)

We will likely extend the existing `Payment` model to handle Escrow.

- Add `payment_type`: `APPOINTMENT` or `ESCROW_FUNDING`.
- Add `foreign key` to `JobMilestone`.

### C. New Model: `WalletTransaction`

To track the Advocate's balance within the system (Credit/Debit ledger).

- `user`: Advocate
- `amount`: +/- Decimal
- `description`: "Earnings from Job #123"
- `transaction_type`: `CREDIT` (Earnings), `DEBIT` (Withdrawal)

## 2. User Flows

### Phase 1: Creation & Funding

1. **Agreement**: When a Client accepts a Proposal, they can define Milestones (or 1 milestone for full amount).
2. **Funding**: Client views Job Dashboard -> Clicks "Fund Milestone".
3. **Processing**: M-Pesa STK Push -> Payment received -> Milestone status = `FUNDED`.
4. **Notification**: Advocate receives "Funds Secured" alert.

### Phase 2: Execution & Release

1. **Submission**: Advocate submits work (files/link) -> Clicks "Request Release".
2. **Review**: Client reviews work.
3. **Approval**: Client clicks "Release Funds".
4. **Settlement**:
   - Platform fee (e.g., 10%) is deducted.
   - Remaining 90% is credited to Advocate's `Wallet`.
   - Milestone status = `RELEASED`.

### Phase 3: Withdrawal

1. Advocate requests Payout from `Wallet`.
2. Admin approves (or auto-process) M-Pesa B2C to Advocate's number.

## 3. Implementation Steps

### Step 1: Models & Migrations

- Create `JobMilestone` and `Wallet` models.
- Run migrations.

### Step 2: Backend Logic

- Create `EscrowService` class to handle atomic transactions (Funding/Releasing).
- Ensure `transaction.atomic()` is used to prevent money loss.

### Step 3: UI Implementation

- **Client View**: Add "Milestones" tab to Job Details. Add "Fund" button.
- **Advocate View**: add "Request Release" button.

### Step 4: Integration

- Connect to existing M-Pesa logic.

## 4. Notifications

- "Milestone Funded" -> Email/In-app to Advocate.
- "Release Requested" -> Email/In-app to Client.
- "Funds Released" -> Email/In-app to Advocate.
