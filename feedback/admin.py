
from django.contrib import admin

from .models import (
    Feedback,
    FeedbackComment,
    FeedbackAttachment,
    FeedbackStatusHistory,
)


admin.site.register(Feedback)
admin.site.register(FeedbackComment)
admin.site.register(FeedbackAttachment)
admin.site.register(FeedbackStatusHistory)
