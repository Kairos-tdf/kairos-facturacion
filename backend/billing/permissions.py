from rest_framework.permissions import BasePermission, SAFE_METHODS


class BillingAccess(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated or not request.user.is_active:
            return False
        if request.method in SAFE_METHODS:
            return request.user.has_perm("billing.view_invoice")
        review_actions = {"correct", "reconcile", "cancel", "resolve_email"}
        permission = "billing.review_billing" if getattr(view, "action", "") in review_actions else "billing.operate_billing"
        return request.user.has_perm(permission)
