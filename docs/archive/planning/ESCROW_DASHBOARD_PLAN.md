# Escrow Dashboard Plan - Comprehensive Admin Financial Oversight

## Executive Summary

The Escrow Dashboard will provide WakiliPlus administrators with real-time visibility into the escrow system's financial health, transaction volume, and system integrity. It tracks funds in holding, fee revenue, completion metrics, and identifies issues (disputes, overdue milestones) for proactive management.

**Benefits:**
- 🎯 **Financial Transparency** - See all funds in escrow at a glance
- 💰 **Revenue Tracking** - Monitor platform fee collection (10% per transaction)
- ⚖️ **Risk Management** - Identify disputed milestones and overdue deliverables
- 📊 **Performance Metrics** - Track job completion rates and advocate reliability
- 🔍 **Audit Trail** - Complete transaction history for compliance

---

## 1. Dashboard Overview & Layout

### 1.1 Navigation Integration
- **URL Route**: `/portal/admin/escrow-dashboard/`
- **Menu Item**: Add "Escrow" link in admin sidebar/navigation (after current admin links)
- **Access**: Admin-only (superuser required via `is_admin()` decorator)
- **Breadcrumb**: Dashboard → Escrow → Financial Overview

### 1.2 Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│ HEADER: "Escrow & Financial Management Dashboard"              │
│ Subtitle: "Real-time escrow tracking and revenue insights"      │
│ Date Range Filter: [From] [To] [Apply] | Last 30 Days (default)│
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SECTION 1: KEY FINANCIAL METRICS (4-Column Grid)                │
│ ┌─────────────────┬──────────────────┬──────────┬─────────────┐  │
│ │Total in Escrow  │ Fee Revenue      │ Released │ Disputed    │  │
│ │KES 1,234,567   │ KES 45,678       │ 89       │ 2           │  │
│ └─────────────────┴──────────────────┴──────────┴─────────────┘  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SECTION 2: MILESTONE STATUS BREAKDOWN (3-Column Grid)           │
│ ┌──────────────┬──────────────┬──────────────┐                   │
│ │ Pending (3)  │ Funded (12)   │ Submitted (5)│                   │
│ │ Need Funding │ In Escrow     │ Awaiting OK  │                   │
│ └──────────────┴──────────────┴──────────────┘                   │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SECTION 3: ACTIVE MILESTONES TABLE                              │
│ Columns: Job | Advocate | Amount | Due | Status | % Complete    │
│ Sorting: By Due Date (closest first) | Filtering by Status       │
│ Pagination: 20 per page                                          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SECTION 4: TRANSACTION HISTORY                                  │
│ Columns: Date | Type | Amount | Wallet | Reference | Status     │
│ Quick Filters: [EARNING] [DEPOSIT] [FEE] [REFUND] [All]        │
│ Pagination: 15 per page, most recent first                       │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SECTION 5: ADVOCATES PERFORMANCE & EARNINGS                     │
│ Columns: Advocate | Completed Jobs | Total Earned | Avg Rating   │
│ Sorting: By Total Earned (descending) | Completed Jobs          │
│ Pagination: 10 per page                                          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SECTION 6: ALERTS & ISSUES (Color-coded)                        │
│ 🔴 Disputed Milestones (2) - Click to view details              │
│ 🟡 Overdue by >7 days (3) - Click to notify parties              │
│ 🟠 Pending >14 days (5) - Click to send reminder                │
│ 🟢 All systems healthy                                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Real-time Metrics & KPIs

### 2.1 Financial Metrics Card
**Card Title**: "Financial Overview"

| Metric | Calculation | Display | Purpose |
|--------|------------|---------|---------|
| **Total in Escrow** | `JobMilestone.objects.filter(status__in=['FUNDED', 'SUBMITTED']).aggregate(Sum('amount'))` | KES X,XXX,XXX | Capital held on platform |
| **Platform Fee Revenue** | `WalletTransaction.objects.filter(transaction_type='FEE').aggregate(Sum('amount'))` | KES XX,XXX | Cumulative fees earned |
| **Released This Month** | `JobMilestone.objects.filter(status='RELEASED', updated_at__month=now.month).count()` | 89 milestones | Month-to-date releases |
| **Disputed Count** | `JobMilestone.objects.filter(status='DISPUTED').count()` | 2 active | Need resolution |

**Data Refresh**: Real-time (no caching for financial accuracy)

### 2.2 Milestone Status Breakdown
**Card Title**: "Milestone Pipeline"

| Status | Filter | Color | Count Method |
|--------|--------|-------|--------------|
| **Pending Funding** | `status='PENDING'` | Yellow 🟡 | `JobMilestone.objects.filter(status='PENDING').count()` |
| **Funded (Escrow)** | `status='FUNDED'` | Blue 🔵 | `JobMilestone.objects.filter(status='FUNDED').count()` |
| **Work Submitted** | `status='SUBMITTED'` | Purple 🟣 | `JobMilestone.objects.filter(status='SUBMITTED').count()` |
| **Funds Released** | `status='RELEASED'` | Green 🟢 | `JobMilestone.objects.filter(status='RELEASED').count()` |
| **Disputed** | `status='DISPUTED'` | Red 🔴 | `JobMilestone.objects.filter(status='DISPUTED').count()` |

**Clickable**: Each status card shows a tooltip with % of total milestones

### 2.3 Completion & Health Metrics
**Card Title**: "System Health"

| Metric | Calculation | Target | Display |
|--------|------------|--------|---------|
| **Completion Rate %** | (RELEASED / (RELEASED + PENDING + FUNDED)) * 100 | >70% | Gauge chart |
| **Avg Release Time** | Average days from FUNDED → RELEASED | <7 days | KPI indicator |
| **Fee Collection %** | Total Fees / Total Released Amount | 10% | Status bar |
| **Dispute Rate %** | DISPUTED / RELEASED * 100 | <2% | Gauge chart |

---

## 3. Dashboard Sections & Views

### 3.1 Section 1: Top Metrics (4-Column Grid)
**Component**: `EscrowStatsCard` (reusable)
```
Each card shows:
- Icon (SVG)
- Label (gray, small)
- Large number (bold)
- Subtext: comparison or % change from previous period
- Click action: navigates to related list/table
```

**Cards**:
1. Total in Escrow (Blue) → Link to Active Milestones
2. Platform Fee Revenue (Green) → Link to Fee Report
3. Milestones Released (Purple) → Link to Completed Jobs
4. Active Disputes (Red) → Link to Dispute Queue

### 3.2 Section 2: Milestone Status Pipeline (3-Column Grid)
**Component**: `MilestoneStatusCard` (clickable status cards)
```
Each card shows:
- Status label
- Count
- Percentage of total
- Action: Click to filter main table by status
```

### 3.3 Section 3: Active Milestones Table
**Component**: `ActiveMilestonesTable`
```
Columns (sortable):
1. Job Title (link to job detail)
2. Advocate Name (link to profile)
3. Amount (currency formatted)
4. Due Date (relative: "Due in 3 days")
5. Status Badge (color-coded)
6. Days Pending (numeric, highlights if >14 days)
7. Actions: [View Details] [Mark Submitted] [Admin Action]
```

**Filters**:
- Dropdown: Status (All, Pending, Funded, Submitted)
- Dropdown: Advocate (All, or specific name)
- Dropdown: Date Range (Last 7, 30, 90 days, Custom)
- Search: Job title

**Sorting**: Default by Due Date (ascending); user can click column headers

**Pagination**: 20 items per page with "Load More" or numbered pagination

**Row Actions**:
- **View Details**: Expand row or modal with full milestone details
- **Send Reminder**: Notify advocate or client (status-dependent)
- **Mark as Submitted**: Quick action if not auto-updated
- **Flag for Review**: Mark for manual inspection

### 3.4 Section 4: Transaction History
**Component**: `TransactionHistoryTable`
```
Columns (sortable):
1. Date (descending default)
2. Transaction Type Badge (EARNING/DEPOSIT/FEE/REFUND/WITHDRAWAL)
3. Amount (formatted currency, color: green +, red -)
4. Wallet Owner (User name, link to profile)
5. Reference (Milestone ID, Job ID, etc.)
6. Status (✓ Complete, ⏳ Pending)
```

**Filters**:
- Quick Filter Buttons: [All] [EARNING] [DEPOSIT] [FEE] [REFUND] [WITHDRAWAL]
- Date Range Picker: (from the dashboard-level filter)
- Wallet Search: Find by user name

**Sorting**: Date (most recent first), Amount

**Pagination**: 15 items per page

**Analytics**:
- Show running total balance at top
- Summary: "Total Earnings: KES X | Total Fees: KES Y | Net: KES Z"

### 3.5 Section 5: Advocate Performance & Earnings
**Component**: `AdvocatePerformanceTable`
```
Columns:
1. Advocate Name (link to profile)
2. Completed Jobs (count)
3. Total Earned (KES, sum of all released funds)
4. Avg. Rating (1-5 stars, from JobReview model)
5. Active Milestones (count of non-RELEASED)
6. Last Completed (date of most recent RELEASED milestone)
```

**Sorting**:
- Total Earned (descending)
- Completed Jobs (descending)
- Avg Rating (descending)
- Last Completed (recent first)

**Pagination**: 10 per page

**Actions**:
- Click advocate name → View profile
- Click earnings → See breakdown of all their released milestones
- Flag button → Report concern to support

**Insights**:
- Badge: "🏆 Top Performer" (highest earner)
- Badge: "⭐ Highest Rated"
- Badge: "📈 Trending" (most completed this month)

### 3.6 Section 6: Alerts & Issues (Dashboard Widget)
**Component**: `AlertsWidget` (sticky/always visible)
```
Color-coded severity levels:
🔴 CRITICAL (Red) - Disputes, missed deadlines >21 days
🟠 WARNING (Orange) - Overdue by 7-21 days
🟡 CAUTION (Yellow) - Pending >14 days without funding
🟢 HEALTHY (Green) - All systems operating normally

Each alert is clickable:
- Disputed: "2 Disputes Pending" → Link to Dispute Queue View
- Overdue: "3 Overdue >7 days" → Link to Overdue Milestones
- Pending: "5 Pending >14 days" → Link to At-Risk Milestones

Actions available per alert:
- [View All] - See detailed list
- [Send Notification] - Notify relevant party
- [Resolve] - Mark as addressed
```

---

## 4. Data Aggregation Queries

### 4.1 Financial Metrics Queries

**Query 1: Total in Escrow (FUNDED + SUBMITTED statuses)**
```python
from django.db.models import Sum, Q
total_escrow = JobMilestone.objects.filter(
    status__in=['FUNDED', 'SUBMITTED']
).aggregate(total=Sum('amount'))['total'] or Decimal('0')
```

**Query 2: Platform Fee Revenue (all FEE type transactions)**
```python
total_fees = WalletTransaction.objects.filter(
    transaction_type='FEE'
).aggregate(total=Sum('amount'))['total'] or Decimal('0')
```

**Query 3: Released This Period (by date range)**
```python
released_this_month = JobMilestone.objects.filter(
    status='RELEASED',
    updated_at__gte=start_date,
    updated_at__lte=end_date
).count()
```

**Query 4: Active Disputes**
```python
active_disputes = JobMilestone.objects.filter(
    status='DISPUTED'
).count()
```

### 4.2 Milestone Status Breakdown Queries

**Query: Status Counts**
```python
from django.db.models import Count
status_breakdown = JobMilestone.objects.values('status').annotate(
    count=Count('id')
).order_by('status')
# Returns: [{'status': 'PENDING', 'count': 3}, ...]
```

**Query: Status with Amounts (for financial view)**
```python
status_financial = JobMilestone.objects.values('status').annotate(
    count=Count('id'),
    total_amount=Sum('amount')
).order_by('status')
```

### 4.3 Active Milestones Table Query

**Query: Active Milestones with Related Data**
```python
active_milestones = JobMilestone.objects.filter(
    status__in=['PENDING', 'FUNDED', 'SUBMITTED']
).select_related(
    'job__client',
    'job__assigned_to'
).order_by(
    '-due_date'  # Closest deadlines first
).values(
    'id', 'job__title', 'job__id',
    'job__assigned_to__get_full_name',
    'title', 'amount', 'due_date', 'status',
    'created_at'
)
```

**Query: Add Days Pending (calculated in Python/template)**
```python
for milestone in active_milestones:
    days_pending = (now() - milestone['created_at']).days
    milestone['days_pending'] = days_pending
    milestone['is_overdue'] = milestone['due_date'] < now().date() if milestone['due_date'] else False
```

### 4.4 Transaction History Query

**Query: All Transactions (paginated, filtered)**
```python
transactions = WalletTransaction.objects.filter(
    created_at__gte=start_date,
    created_at__lte=end_date
).select_related(
    'wallet__user'
).order_by(
    '-created_at'  # Most recent first
).values(
    'id', 'created_at', 'transaction_type', 'amount',
    'wallet__user__get_full_name', 'reference', 'wallet__id'
)
```

**Query: Transaction Summary Stats**
```python
transaction_summary = WalletTransaction.objects.filter(
    created_at__gte=start_date,
    created_at__lte=end_date
).aggregate(
    total_earnings=Sum('amount', filter=Q(transaction_type='EARNING')),
    total_deposits=Sum('amount', filter=Q(transaction_type='DEPOSIT')),
    total_fees=Sum('amount', filter=Q(transaction_type='FEE')),
    total_refunds=Sum('amount', filter=Q(transaction_type='REFUND')),
    total_withdrawals=Sum('amount', filter=Q(transaction_type='WITHDRAWAL')),
)
```

### 4.5 Advocate Performance Query

**Query: Advocate Stats with Earnings and Ratings**
```python
from django.db.models import F, Avg, Count, Sum

advocate_stats = User.objects.filter(
    role='ADVOCATE'
).annotate(
    completed_jobs=Count(
        'assigned_jobs__milestones',
        filter=Q(assigned_jobs__milestones__status='RELEASED')
    ),
    total_earned=Sum(
        'wallet__transactions__amount',
        filter=Q(wallet__transactions__transaction_type='EARNING')
    ),
    avg_rating=Avg('assigned_jobs__reviews__rating'),
    active_milestones=Count(
        'assigned_jobs__milestones',
        filter=~Q(assigned_jobs__milestones__status__in=['RELEASED', 'DISPUTED'])
    ),
    last_completed=Count(  # Get date via separate query
        'assigned_jobs__milestones',
        filter=Q(assigned_jobs__milestones__status='RELEASED')
    )
).order_by('-total_earned')
```

**Query: Advocate Last Completed Date (requires separate query per advocate)**
```python
def get_advocate_stats_with_dates():
    advocates = User.objects.filter(role='ADVOCATE')
    stats = []
    for advocate in advocates:
        last_released = advocate.assigned_jobs.filter(
            milestones__status='RELEASED'
        ).latest('milestones__updated_at', default=None)
        # Build stats dict...
    return stats
```

### 4.6 Alerts & Issues Queries

**Query: Disputed Milestones**
```python
disputes = JobMilestone.objects.filter(
    status='DISPUTED'
).select_related('job__client', 'job__assigned_to').count()
```

**Query: Overdue Milestones (>7 days)**
```python
overdue_7 = JobMilestone.objects.filter(
    status__in=['PENDING', 'FUNDED', 'SUBMITTED'],
    created_at__lte=now() - timedelta(days=7)
).count()
```

**Query: Overdue by >14 days (at risk)**
```python
overdue_14 = JobMilestone.objects.filter(
    status__in=['PENDING', 'FUNDED', 'SUBMITTED'],
    created_at__lte=now() - timedelta(days=14)
).count()
```

**Query: Pending Funding >14 days**
```python
pending_old = JobMilestone.objects.filter(
    status='PENDING',
    created_at__lte=now() - timedelta(days=14)
).count()
```

---

## 5. Template Layout & Components

### 5.1 Base Template Structure
**File**: `templates/admin/escrow_dashboard.html`
**Extends**: `templates/admin/base_admin.html` (consistent with existing admin design)

```html
{% extends 'admin/base_admin.html' %}
{% load humanize %}

{% block content %}
<!-- Header with filters -->
<div class="flex justify-between items-start mb-8">
    <div>
        <h1 class="text-2xl font-bold">Escrow & Financial Dashboard</h1>
        <p class="text-gray-500 text-sm">Real-time tracking and insights</p>
    </div>
    <div class="flex gap-2">
        <!-- Date Range Selector -->
        <select id="dateRange" class="px-3 py-2 border rounded">
            <option value="7">Last 7 Days</option>
            <option value="30" selected>Last 30 Days</option>
            <option value="90">Last 90 Days</option>
            <option value="custom">Custom Range</option>
        </select>
        <!-- Export Button -->
        <button onclick="exportDashboard()" class="px-4 py-2 bg-blue-600 text-white rounded">
            Export Report
        </button>
    </div>
</div>

<!-- Financial Metrics Grid (1) -->
{% include 'admin/components/escrow_metrics.html' %}

<!-- Milestone Status Pipeline (2) -->
{% include 'admin/components/milestone_status.html' %}

<!-- Active Milestones Table (3) -->
{% include 'admin/components/active_milestones_table.html' %}

<!-- Transaction History (4) -->
{% include 'admin/components/transaction_history.html' %}

<!-- Advocate Performance (5) -->
{% include 'admin/components/advocate_performance.html' %}

<!-- Alerts Widget (6) -->
{% include 'admin/components/escrow_alerts.html' %}

{% endblock %}

{% block scripts %}
<script src="{% static 'js/escrow_dashboard.js' %}"></script>
{% endblock %}
```

### 5.2 Component Templates

**Component 1**: `escrow_metrics.html` (Financial Overview Cards)
```html
<div class="grid grid-cols-4 gap-4 mb-8">
    {% for metric in metrics %}
    <div class="bg-white rounded-lg p-5 border border-gray-200 shadow-sm hover:shadow-md cursor-pointer"
         onclick="navigateToView('{{ metric.link }}')">
        <div class="flex items-center justify-between mb-3">
            <span class="text-gray-500 text-sm font-medium">{{ metric.label }}</span>
            <svg class="w-5 h-5 text-{{ metric.color }}-500">{{ metric.icon }}</svg>
        </div>
        <div class="text-3xl font-bold text-gray-900">{{ metric.value }}</div>
        <div class="text-xs text-gray-400 mt-2">{{ metric.subtext }}</div>
    </div>
    {% endfor %}
</div>
```

**Component 2**: `milestone_status.html` (Status Pipeline)
```html
<div class="grid grid-cols-5 gap-4 mb-8">
    {% for status in statuses %}
    <a href="?status={{ status.key }}" class="bg-white rounded-lg p-4 border-2 border-{{ status.color }}-200
             hover:border-{{ status.color }}-500 transition-colors">
        <div class="flex items-center gap-2 mb-2">
            <span class="w-3 h-3 rounded-full bg-{{ status.color }}-500"></span>
            <span class="text-sm font-medium text-gray-700">{{ status.label }}</span>
        </div>
        <div class="text-2xl font-bold text-gray-900">{{ status.count }}</div>
        <div class="text-xs text-gray-400">{{ status.percentage }}% of total</div>
    </a>
    {% endfor %}
</div>
```

**Component 3**: `active_milestones_table.html` (Main data table)
```html
<div class="bg-white rounded-lg border border-gray-200 shadow-sm mb-8">
    <div class="px-6 py-4 border-b border-gray-200 flex justify-between items-center">
        <h3 class="font-semibold">Active Milestones</h3>
        <div class="flex gap-2">
            <!-- Filters -->
            <select name="status" class="px-3 py-1 border rounded text-sm">
                <option value="">All Status</option>
                <option value="PENDING">Pending</option>
                <option value="FUNDED">Funded</option>
                <option value="SUBMITTED">Submitted</option>
            </select>
        </div>
    </div>

    <table class="w-full">
        <thead class="bg-gray-50 border-b border-gray-200">
            <tr>
                <th class="px-6 py-3 text-left text-xs font-semibold text-gray-600">Job</th>
                <th class="px-6 py-3 text-left text-xs font-semibold text-gray-600">Advocate</th>
                <th class="px-6 py-3 text-right text-xs font-semibold text-gray-600">Amount</th>
                <th class="px-6 py-3 text-center text-xs font-semibold text-gray-600">Due</th>
                <th class="px-6 py-3 text-center text-xs font-semibold text-gray-600">Status</th>
                <th class="px-6 py-3 text-center text-xs font-semibold text-gray-600">Days Pending</th>
                <th class="px-6 py-3 text-center text-xs font-semibold text-gray-600">Actions</th>
            </tr>
        </thead>
        <tbody class="divide-y divide-gray-200">
            {% for milestone in milestones %}
            <tr class="hover:bg-gray-50 transition-colors">
                <td class="px-6 py-4"><a href="{% url 'job_detail' milestone.job.id %}" class="text-blue-600 hover:underline">{{ milestone.job.title }}</a></td>
                <td class="px-6 py-4">{{ milestone.job.assigned_to.get_full_name }}</td>
                <td class="px-6 py-4 text-right">KES {{ milestone.amount|floatformat:2 }}</td>
                <td class="px-6 py-4 text-center text-sm">{% if milestone.due_date %}{{ milestone.due_date|date:'M d' }}{% else %}—{% endif %}</td>
                <td class="px-6 py-4 text-center">
                    <span class="px-2 py-1 rounded-full text-xs font-medium bg-{{ milestone.status|lower }}-100 text-{{ milestone.status|lower }}-800">
                        {{ milestone.get_status_display }}
                    </span>
                </td>
                <td class="px-6 py-4 text-center">
                    <span class="{% if milestone.days_pending > 14 %}text-red-600 font-semibold{% elif milestone.days_pending > 7 %}text-orange-600{% else %}text-gray-600{% endif %}">
                        {{ milestone.days_pending }}d
                    </span>
                </td>
                <td class="px-6 py-4 text-center text-sm">
                    <button class="text-blue-600 hover:underline">Details</button>
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>

    <!-- Pagination -->
    <div class="px-6 py-4 border-t border-gray-200 flex justify-between items-center text-sm">
        <span class="text-gray-600">Showing {{ milestones|length }} of {{ total_milestones }}</span>
        <div class="space-x-2">
            {% if page_obj.has_previous %}<a href="?page=1" class="px-2 py-1 rounded border">←</a>{% endif %}
            <span class="px-2 py-1">Page {{ page_obj.number }} of {{ page_obj.paginator.num_pages }}</span>
            {% if page_obj.has_next %}<a href="?page={{ page_obj.next_page_number }}" class="px-2 py-1 rounded border">→</a>{% endif %}
        </div>
    </div>
</div>
```

**Component 4**: `transaction_history.html` (Transaction table)
```html
<div class="bg-white rounded-lg border border-gray-200 shadow-sm mb-8">
    <div class="px-6 py-4 border-b border-gray-200 flex justify-between">
        <h3 class="font-semibold">Transaction History</h3>
        <div class="space-x-1">
            <button class="px-2 py-1 text-xs bg-blue-100 text-blue-800 rounded">All</button>
            <button class="px-2 py-1 text-xs bg-green-100 text-green-800 rounded">Earnings</button>
            <button class="px-2 py-1 text-xs bg-orange-100 text-orange-800 rounded">Fees</button>
            <button class="px-2 py-1 text-xs bg-red-100 text-red-800 rounded">Refunds</button>
        </div>
    </div>

    <!-- Summary stats -->
    <div class="px-6 py-3 bg-gray-50 border-b border-gray-200 flex justify-around text-sm">
        <div>
            <span class="text-gray-600">Total Earnings:</span>
            <span class="font-semibold text-green-600">KES {{ summary.total_earnings|floatformat:2 }}</span>
        </div>
        <div>
            <span class="text-gray-600">Total Fees:</span>
            <span class="font-semibold text-orange-600">KES {{ summary.total_fees|floatformat:2 }}</span>
        </div>
        <div>
            <span class="text-gray-600">Net Income:</span>
            <span class="font-semibold">KES {{ summary.net|floatformat:2 }}</span>
        </div>
    </div>

    <table class="w-full">
        <!-- Similar structure to milestones table -->
    </table>
</div>
```

**Component 5**: `advocate_performance.html` (Performance rankings)
```html
<div class="bg-white rounded-lg border border-gray-200 shadow-sm mb-8">
    <div class="px-6 py-4 border-b">
        <h3 class="font-semibold">Advocate Performance & Earnings</h3>
    </div>

    <table class="w-full">
        <thead class="bg-gray-50 border-b">
            <tr>
                <th class="px-6 py-3 text-left text-xs font-semibold">Advocate</th>
                <th class="px-6 py-3 text-center text-xs font-semibold">Completed Jobs</th>
                <th class="px-6 py-3 text-right text-xs font-semibold">Total Earned</th>
                <th class="px-6 py-3 text-center text-xs font-semibold">Avg Rating</th>
                <th class="px-6 py-3 text-center text-xs font-semibold">Active</th>
            </tr>
        </thead>
        <tbody class="divide-y">
            {% for advocate in advocates %}
            <tr>
                <td class="px-6 py-4">
                    {% if forloop.counter == 1 %}<span class="text-lg">🏆</span>{% endif %}
                    {{ advocate.get_full_name }}
                </td>
                <td class="px-6 py-4 text-center">{{ advocate.completed_jobs }}</td>
                <td class="px-6 py-4 text-right font-semibold">KES {{ advocate.total_earned|floatformat:2 }}</td>
                <td class="px-6 py-4 text-center">
                    <div class="flex justify-center gap-1">
                        {% for i in "12345" %}
                            <span class="text-yellow-500">{% if i|stringformat:"d" <= advocate.avg_rating|floatformat:0 %}★{% else %}☆{% endif %}</span>
                        {% endfor %}
                    </div>
                </td>
                <td class="px-6 py-4 text-center text-gray-600">{{ advocate.active_milestones }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
```

**Component 6**: `escrow_alerts.html` (Alert widget)
```html
<div class="bg-white rounded-lg border border-gray-200 shadow-sm">
    <div class="px-6 py-4 border-b">
        <h3 class="font-semibold">System Alerts & Issues</h3>
    </div>

    <div class="divide-y">
        {% if disputed_count > 0 %}
        <a href="?filter=disputes" class="px-6 py-3 flex items-center justify-between hover:bg-red-50">
            <div>
                <span class="text-lg">🔴</span>
                <span class="ml-2">{{ disputed_count }} Active Disputes</span>
            </div>
            <span class="text-red-600 font-semibold">→ Review</span>
        </a>
        {% endif %}

        {% if overdue_7_count > 0 %}
        <a href="?filter=overdue" class="px-6 py-3 flex items-center justify-between hover:bg-orange-50">
            <div>
                <span class="text-lg">🟠</span>
                <span class="ml-2">{{ overdue_7_count }} Overdue >7 days</span>
            </div>
            <span class="text-orange-600 font-semibold">→ View</span>
        </a>
        {% endif %}

        {% if pending_14_count > 0 %}
        <a href="?filter=at-risk" class="px-6 py-3 flex items-center justify-between hover:bg-yellow-50">
            <div>
                <span class="text-lg">🟡</span>
                <span class="ml-2">{{ pending_14_count }} At-Risk Milestones</span>
            </div>
            <span class="text-yellow-600 font-semibold">→ Notify</span>
        </a>
        {% endif %}

        {% if disputed_count == 0 and overdue_7_count == 0 and pending_14_count == 0 %}
        <div class="px-6 py-8 text-center text-green-600">
            <span class="text-2xl">🟢</span>
            <p class="mt-2">All systems healthy!</p>
        </div>
        {% endif %}
    </div>
</div>
```

### 5.3 Static Styles (Tailwind Classes)
All components use Tailwind CSS classes already defined in the project:
- Color schemes: gray, blue, green, red, orange, yellow, purple
- Responsive: grid-cols-1, md:grid-cols-2, lg:grid-cols-4
- Shadows: shadow-sm, shadow-md (on hover)
- Spacing: p-4, p-6, mb-8, gap-4, space-x-2
- Typography: text-2xl font-bold, text-xs text-gray-500

---

## 6. URL Routing & Permissions

### 6.1 URL Configuration
**File**: `core/urls.py`

```python
# Add to urlpatterns:
path('portal/admin/escrow/', admin_views.escrow_dashboard_view, name='escrow_dashboard'),
```

### 6.2 View Decorator & Permission
```python
from django.contrib.auth.decorators import user_passes_test
from functools import wraps

@user_passes_test(lambda u: u.is_superuser, login_url='/portal/admin/login/')
@require_http_methods(["GET"])
def escrow_dashboard_view(request):
    """Admin-only escrow financial dashboard."""
    # Implementation...
```

### 6.3 Navigation Integration
Update `templates/admin/base_admin.html` sidebar to include:
```html
<li>
    <a href="{% url 'escrow_dashboard' %}"
       class="{% if 'escrow' in request.path %}bg-blue-600 text-white{% endif %} ...">
        💰 Escrow Dashboard
    </a>
</li>
```

---

## 7. Implementation Sequence

### Phase 1: Backend Setup (2 hours)
1. **Create view function** `escrow_dashboard_view` in `core/admin_views.py`
   - Implement all aggregation queries
   - Add date range filtering
   - Build context dictionary with all metrics

2. **Add URL route** to `core/urls.py`

3. **Test queries** in Django shell
   - Verify all aggregations return correct data
   - Test with various date ranges

### Phase 2: Template Creation (3 hours)
4. **Create base template** `templates/admin/escrow_dashboard.html`

5. **Create component templates**:
   - `escrow_metrics.html`
   - `milestone_status.html`
   - `active_milestones_table.html`
   - `transaction_history.html`
   - `advocate_performance.html`
   - `escrow_alerts.html`

6. **Test template rendering** - Verify all data displays correctly

### Phase 3: Styling & UX (1 hour)
7. **Apply Tailwind CSS classes** across all components
8. **Add responsive design** for mobile/tablet
9. **Test color-coding** and visual hierarchy

### Phase 4: Interactivity (2 hours)
10. **Add filtering** by status, date range, advocate
11. **Add sorting** by column (jQuery or vanilla JS)
12. **Add pagination** for large datasets
13. **Add expand/modal** for milestone details

### Phase 5: Analytics & Export (1 hour)
14. **Add analytics tracking** (optional: Google Analytics)
15. **Add export functionality** (CSV, PDF)
16. **Add chart visualizations** (optional: Chart.js for trends)

### Phase 6: Testing & Documentation (1 hour)
17. **Unit tests** for all queries and aggregations
18. **Integration tests** for view permissions and filtering
19. **Create admin documentation** (how-to guide)

---

## 8. Database Optimization

### 8.1 Query Optimization
- Use `select_related()` for foreign keys (one-to-one, many-to-one)
- Use `prefetch_related()` for reverse relations and many-to-many
- Use aggregation queries with `Sum()`, `Count()`, `Avg()` for efficiency
- Avoid N+1 queries by structuring queries properly

**Example**:
```python
# ❌ Bad: N+1 query
for milestone in JobMilestone.objects.filter(status='FUNDED'):
    advocate = milestone.job.assigned_to  # 1 query per milestone!

# ✅ Good: Single query with select_related
milestones = JobMilestone.objects.filter(
    status='FUNDED'
).select_related('job__assigned_to')  # 1 query total
```

### 8.2 Index Recommendations
**Current indexes** (from models):
- `JobMilestone.status` ✓ (part of Meta.ordering)
- `JobMilestone.created_at` ✓ (auto-indexed for ordering)

**Add indexes** for dashboard performance:
```python
# In models.py, add to Meta:
class JobMilestone(models.Model):
    # ...
    class Meta:
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['job', 'status']),
        ]

class WalletTransaction(models.Model):
    # ...
    class Meta:
        indexes = [
            models.Index(fields=['transaction_type', 'created_at']),
            models.Index(fields=['wallet', 'transaction_type']),
        ]
```

### 8.3 Caching Strategy (Optional but Recommended)
```python
from django.views.decorators.cache import cache_page
from django.core.cache import cache

@cache_page(60)  # Cache for 60 seconds (financial data refreshes frequently)
@escrow_dashboard_view
def escrow_dashboard_view(request):
    # Implementation...
```

### 8.4 Database Query Limits
- Pagination: 20 items per table
- Transaction history: 15 per page
- Advocates: 10 per page
- Prevents loading massive datasets

---

## 9. Filters & Quick Actions

### 9.1 Available Filters
**Dashboard-level**:
- Date Range: Last 7/30/90 days, Custom
- Status: All, PENDING, FUNDED, SUBMITTED, RELEASED, DISPUTED

**Table-level**:
- Status dropdown (active milestones table)
- Advocate name search
- Quick filter buttons (transaction type)

### 9.2 Quick Actions
**On Milestones**:
- [View Details] → Modal with full information
- [Send Reminder] → Auto-send notification to party
- [Mark Submitted] → Admin override if system not updated
- [Flag for Review] → Escalate to human review

**On Transactions**:
- [View Details] → See transaction details
- [Refund] → If applicable
- [Report] → Flag suspicious transaction

**On Advocates**:
- [View Profile] → Click name
- [View Earnings Breakdown] → Detailed earnings history
- [Contact] → Send message/notification

**On Disputes**:
- [Resolve] → Mark dispute as settled
- [Escalate] → Move to manual review

---

## 10. Future Enhancements

### 10.1 Advanced Features
1. **Charts & Visualizations**:
   - Revenue trend (line chart)
   - Status distribution (pie chart)
   - Advocate earnings rankings (bar chart)

2. **Automated Reports**:
   - Daily digest email
   - Weekly financial summary
   - Monthly compliance report

3. **Webhook Integrations**:
   - Slack notifications for critical alerts
   - Email alerts for overdue milestones
   - SMS reminders for urgent actions

4. **Machine Learning**:
   - Predict dispute risk
   - Identify fraud patterns
   - Optimize milestone recommendations

### 10.2 Admin Actions
1. **Force Release**: Admin override for stuck funds
2. **Dispute Resolution**: Admin decision mechanism
3. **Fee Adjustment**: Override 10% fee for special cases
4. **Batch Actions**: Process multiple milestones at once

### 10.3 Compliance Features
1. **Audit Log**: Track all admin actions
2. **Data Export**: CSV/PDF reports for regulatory compliance
3. **SLA Tracking**: Monitor service level agreements
4. **KYC Integration**: Link to user verification status

---

## Specification Summary

| Component | Type | Status | Owner |
|-----------|------|--------|-------|
| Financial Metrics | Cards (4) | Ready | View/Template |
| Milestone Pipeline | Cards (5) | Ready | View/Template |
| Active Milestones | Table | Ready | View/Template |
| Transaction History | Table | Ready | View/Template |
| Advocate Performance | Table | Ready | View/Template |
| Alerts Widget | Widget | Ready | View/Template |
| URL Routing | Backend | Ready | urls.py |
| Permissions | Backend | Ready | Decorator |
| Caching (Optional) | Backend | Optional | Decorator |
| Navigation | Frontend | Ready | base_admin.html |

---

## Success Criteria

✅ **All metrics display correctly** with real-time data
✅ **All tables are sortable and filterable**
✅ **Date range filtering works across all sections**
✅ **Alert system identifies all critical issues**
✅ **Admin can navigate and understand escrow health in <30 seconds**
✅ **Advocate rankings show top performers**
✅ **All permissions enforced (superuser only)**
✅ **Queries optimized** (no N+1 queries)
✅ **Mobile responsive** (all breakpoints)
✅ **Accessible** (WCAG 2.1 Level AA)

---

**End of Plan Document**

*Next Steps: Once approved, proceed with Phase 1 (Backend Setup) using this specification.*
