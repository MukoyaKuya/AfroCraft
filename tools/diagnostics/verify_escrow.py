
import os
from decimal import Decimal

import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.contrib.auth import get_user_model

from jobs.models import JobMilestone, Job
from payments.models import Wallet, WalletTransaction
from payments.services import EscrowService

User = get_user_model()

def verify_escrow_logic():
    print("Starting Escrow Logic Verification...\n")

    # 1. Setup Test Users
    client, _ = User.objects.get_or_create(username='test_client_escrow', email='client@test.com', role='CLIENT')
    creator, _ = User.objects.get_or_create(username='test_creator_escrow', email='creator@test.com', role='CREATOR')

    # 2. Setup Test Job
    job = Job.objects.create(
        client=client,
        title="Test Escrow Job",
        description="Testing escrow logic",
        status=Job.Status.IN_PROGRESS,
        assigned_to=creator,
        budget_min=1000,
        budget_max=5000
    )
    print(f"[OK] Created Job: {job.title}")

    # 3. Create Milestone
    milestone = JobMilestone.objects.create(
        job=job,
        title="Prototype",
        amount=Decimal('1000.00'),
        status=JobMilestone.Status.PENDING
    )
    print(f"[OK] Created Milestone: {milestone.title} (Status: {milestone.status})")

    # 4. Fund Milestone
    print("\nFunding Milestone...")
    EscrowService.fund_milestone(milestone, "REF_123")
    milestone.refresh_from_db()
    if milestone.status == JobMilestone.Status.FUNDED:
        print(f"[OK] Milestone Funded! Status: {milestone.status}")
    else:
        print(f"[FAIL] Funding Failed. Status: {milestone.status}")
        return

    # 5. Release Milestone
    print("\nReleasing Milestone...")
    try:
        EscrowService.release_milestone(milestone, client)
        milestone.refresh_from_db()
    except Exception as e:
        print(f"[FAIL] Release Failed: {e}")
        return

    # 6. Verify Results
    if milestone.status == JobMilestone.Status.RELEASED:
        print(f"[OK] Milestone Status Updated to: {milestone.status}")
    else:
        print(f"[FAIL] Status Update Failed: {milestone.status}")

    # Check Wallet
    wallet = Wallet.objects.get(user=creator)
    print(f"[OK] Creator Wallet Balance: {wallet.balance}")

    # Expected: 1000 - 10% = 900
    if wallet.balance == Decimal('900.00'):
        print("[OK] Balance Calculation Correct (10% Fee deducted)")
    else:
        print(f"[FAIL] Balance Incorrect. Expected 900.00, got {wallet.balance}")

    # Check Transaction
    txn = WalletTransaction.objects.filter(wallet=wallet).last()
    if txn:
        print(f"[OK] Transaction Record Found: {txn.amount} ({txn.transaction_type})")
    else:
        print("[FAIL] No Transaction Record Found")

    print("\nVerification Complete!")

if __name__ == '__main__':
    # Clean up previous runs
    try:
        User.objects.filter(username='test_client_escrow').delete()
        User.objects.filter(username='test_creator_escrow').delete()
    except Exception:
        pass

    verify_escrow_logic()
