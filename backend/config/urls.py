from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from billing.views import ClientViewSet, InvoiceViewSet
from billing.planning_views import BatchViewSet, RecurringPlanViewSet, AuditViewSet, AlertViewSet

router = DefaultRouter()
router.register("clients", ClientViewSet)
router.register("invoices", InvoiceViewSet)
router.register("batches", BatchViewSet)
router.register("recurring-plans", RecurringPlanViewSet)
router.register("audit", AuditViewSet)
router.register("alerts", AlertViewSet)
urlpatterns = [path("admin/", admin.site.urls), path("api/", include(router.urls)),
               path("api/auth/", include("rest_framework.urls"))]
