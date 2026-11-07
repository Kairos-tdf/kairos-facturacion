from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from billing.views import ClientViewSet, InvoiceViewSet
from billing.planning_views import BatchViewSet, RecurringPlanViewSet, AuditViewSet, AlertViewSet, EmailTemplateViewSet
from billing.auth_views import SessionView, LoginView, SignupView, LogoutView

router = DefaultRouter()
router.register("clients", ClientViewSet)
router.register("invoices", InvoiceViewSet)
router.register("batches", BatchViewSet)
router.register("recurring-plans", RecurringPlanViewSet)
router.register("audit", AuditViewSet)
router.register("alerts", AlertViewSet)
router.register("email-templates", EmailTemplateViewSet)
urlpatterns = [path("api/session/", SessionView.as_view()), path("api/login/", LoginView.as_view()),
               path("api/signup/", SignupView.as_view()), path("api/logout/", LogoutView.as_view()),
               path("admin/", admin.site.urls), path("api/", include(router.urls)),
               path("api/auth/", include("rest_framework.urls"))]
