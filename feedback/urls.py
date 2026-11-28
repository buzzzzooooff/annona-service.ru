
from django.urls import path

from .views import (
    FeedbackListCreateView,
    FeedbackDetailView,
    FeedbackCommentCreateView,
    FeedbackStatusChangeView,
    FeedbackAssignOperatorView,
    FeedbackAttachmentCreateView,
)


urlpatterns = [
    path(
        '',
        FeedbackListCreateView.as_view(),
        name='feedback-list-create',
    ),
    path(
        '<int:pk>/',
        FeedbackDetailView.as_view(),
        name='feedback-detail',
    ),
    path(
        '<int:pk>/comments/',
        FeedbackCommentCreateView.as_view(),
        name='feedback-comment-create',
    ),
    path(
        '<int:pk>/status/',
        FeedbackStatusChangeView.as_view(),
        name='feedback-status-change',
    ),
    path(
        '<int:pk>/assign/',
        FeedbackAssignOperatorView.as_view(),
        name='feedback-assign-operator',
    ),
    path(
        '<int:pk>/attachments/',
        FeedbackAttachmentCreateView.as_view(),
        name='feedback-attachment-create',
    ),
]
