from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from payments.selectors import payments_for_client
from payments.services import wallet_for_user


def payment_history_view(request):
    return render(request, "payments/history.html", {"payments": payments_for_client(request.user)})


@login_required
def wallet_view(request):
    if not request.user.is_creator:
        messages.error(request, "Only creators have wallets.")
        return redirect("dashboard")

    wallet = wallet_for_user(request.user)
    transactions = wallet.transactions.all().order_by("-created_at")
    context = {
        "wallet": wallet,
        "transactions": transactions,
        "breadcrumbs": [
            {"name": "Home", "url": "/", "icon": True},
            {"name": "Dashboard", "url": "/dashboard/", "icon": False},
            {"name": "Wallet", "url": None},
        ],
    }
    return render(request, "dashboard/wallet.html", context)
