
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView

from accounts.views import privacy_consent_document
from catalog.media import product_photo
from feedback.views import ProtectedFeedbackMediaView


admin.site.site_header = 'Аннона Сервис'
admin.site.site_title = 'Аннона Сервис'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('privacy-policy/', TemplateView.as_view(template_name='accounts/privacy_policy.html'), name='privacy-policy'),
    path('privacy-consent/', privacy_consent_document, name='privacy-consent'),

    path('api/auth/', include('accounts.urls')),
    path('api/employees/', include('employees.urls')),
    path('api/catalog/', include('catalog.urls')),
    path('api/menus/', include('menus.urls')),
    path('api/orders/', include('orders.urls')),
    path('api/deliveries/', include('deliveries.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/feedback/', include('feedback.urls')),
    path(
        'media/feedback/<path:file_path>',
        ProtectedFeedbackMediaView.as_view(),
        name='protected-feedback-media',
    ),
    path('media/products/<path:file_path>', product_photo, name='product-photo'),
    path('api/reports/', include('reports.urls')),
    path('api/schedules/', include('schedules.urls')),
    path('api/organizations/', include('organizations.urls')),
    path('api/limits/', include('limits.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += [
    re_path(r'^(?!api/|admin/|media/|static/).*$', TemplateView.as_view(template_name='index.html'), name='frontend'),
]

