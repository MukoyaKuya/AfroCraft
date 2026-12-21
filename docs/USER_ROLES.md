# Ujuzi.Space User Roles & Permissions

Ujuzi.Space uses a single custom user model (`users.User`) with a `role` field
(`User.Role` text choices). There are exactly three roles; staff/superuser
access is controlled separately with Django's `is_staff` / `is_superuser` flags.

---

## Roles

| Role | Value | Description |
|------|-------|-------------|
| Client | `CLIENT` | Hires creators: books sessions, posts jobs/projects, subscribes to retainers, buys marketplace assets |
| Creator | `CREATOR` | Freelance creator (designer, developer, video editor, writer, marketer, musician...). Has a `profiles.CreatorProfile` (`user.creator_profile`) |
| Agency admin | `AGENCY_ADMIN` | Manages an agency/studio (`profiles.Agency`, reverse accessor `user.managed_agency`) and the creators linked to it |

Helpers on `User`:

- `user.is_creator` - `role == CREATOR`
- `user.is_agency_admin` - `role == AGENCY_ADMIN`
- `user.get_creator_profile()` - the `CreatorProfile` or `None`
- `user.has_verified_badge` - `True` if `is_identity_verified`, or (non-clients) if the creator profile `is_verified`

Legacy roles from the previous legal product (advocate, consultant, firm admin)
no longer exist; their accounts were migrated to `CREATOR` / `AGENCY_ADMIN`.

---

## Registration and Login

| Flow | URL | Result |
|------|-----|--------|
| Client sign-up | `/client/register/` | `role = CLIENT` |
| Creator sign-up | `/creator/register/` | `role = CREATOR`, then `/creator/profile-setup/` |
| Client login | `/client/login/` | Only accepts `CLIENT` accounts |
| Creator login | `/creator/login/` | Only accepts `CREATOR` accounts |
| allauth / Google / Microsoft | `/accounts/...` | Generic and social login (the role-specific login views do not accept `AGENCY_ADMIN` accounts) |

Agencies are listed via the public request form at `/agencies/request/`
(created unverified, approved by staff). Agency admin accounts are assigned by
staff (`Agency.admin`).

Creators are verified by staff (`/portal/admin/verifications/`), which sets
`CreatorProfile.is_verified` and `background_check_status`. Unverified
creators may upload a `qualification_certificate` (degree or professional
certification) as supporting evidence.

---

## Capabilities by Role

| Capability | Client | Creator | Agency admin |
|------------|:------:|:-------:|:------------:|
| Browse creators (`/creators/`) and agencies (`/agencies/`) | Yes | Yes | Yes |
| Save creators, leave recommendations | Yes | - | - |
| Book a session with a creator | Yes | - | - |
| Manage availability / event types, view creator appointments | - | Yes | - |
| Post jobs/projects, manage proposals, fund milestones | Yes | - | - |
| Submit/withdraw proposals, reject jobs | - | Yes | - |
| Subscribe to retainer plans | Yes | - | - |
| Create/manage retainer plans | - | Yes | - |
| Publish service offerings (`/services/manage/`) | - | Yes | - |
| Buy marketplace assets | Yes | - | - |
| Upload marketplace assets | - | Yes | - |
| Wallet, earnings, payouts, profile promotion | - | Yes | - |
| WorkRooms (one client + one creator per room) | Yes | Yes | - |
| Agency portal (`/dashboard/agency/`): team, reassign workrooms, agency profile | - | - | Yes |
| Messaging, notifications, document vault, AI assistant, SkillHub/Q&A | Yes | Yes | Yes |
| Report a user | Yes | Yes | Yes |

Staff users additionally get the custom admin portal (`/portal/admin/`) and
Django admin (`/admin/`); in production both require MFA
(`security.middleware.StaffMFAMiddleware`).

---

## Enforcement

Role checks are performed in views and selectors rather than through a generic
permission framework:

```python
# Typical creator-only view guard
if not request.user.is_creator:
    messages.error(request, "...")
    return redirect("dashboard")

# Typical client-only guard
if request.user.role != User.Role.CLIENT:
    ...
```

- `profiles.views.utils.agency_admin_required` - requires `AGENCY_ADMIN` and an
  associated `managed_agency` (exposed as `request.agency`).
- `security.decorators.sensitive_action_required` - requires MFA enrollment and
  recent re-authentication for sensitive actions (enabled by default when
  `DEBUG` is off; controlled by `SENSITIVE_ACTION_MFA_REQUIRED` /
  `SENSITIVE_ACTION_REAUTH_REQUIRED`).
- Object-level checks: e.g. `Job.is_visible_to(user)` (clients see their own
  jobs or open jobs; creators see all), appointments are visible only to their
  client and creator, workrooms only to their two participants (and the
  creator's agency admin through the agency portal).
- The REST API (`/api/v1/`) uses JWT bearer auth and applies the same role
  rules inside each router.

---

## Related Documentation

- [Architecture](ARCHITECTURE.md)
- [Domain Model](DOMAIN_MODEL.md)
- [API Reference](API_REFERENCE.md)
