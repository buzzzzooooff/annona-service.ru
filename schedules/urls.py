from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    EffectiveScheduleView,
    ScheduleOfficesView,
    OfficeScheduleViewSet,
    ScheduleExceptionViewSet,
)

router = DefaultRouter()

router.register(
    "weekly",
    OfficeScheduleViewSet,
    basename="office-schedule",
)

router.register(
    "exceptions",
    ScheduleExceptionViewSet,
    basename="schedule-exception",
)

urlpatterns = [
    path("offices/", ScheduleOfficesView.as_view(), name="schedule-offices"),
    path(
        "offices/<int:office_id>/effective/",
        EffectiveScheduleView.as_view(),
        name="effective-schedule",
    ),
    path("", include(router.urls)),
]