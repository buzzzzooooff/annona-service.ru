
import mimetypes

from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from employees.models import KitchenOperatorProfile

from .models import Feedback, FeedbackAttachment
from .serializers import (
    FeedbackSerializer,
    FeedbackCommentSerializer,
    FeedbackCommentCreateSerializer,
    FeedbackAttachmentSerializer,
)
from .services import (
    add_feedback_comment,
    assign_feedback_operator,
    can_access_feedback,
    change_feedback_status,
    create_feedback,
)


def get_visible_feedback_queryset(user):
    queryset = Feedback.objects.select_related(
        'employee',
        'organization',
        'office',
        'assigned_operator',
    ).prefetch_related(
        'comments__author',
        'attachments',
        'status_history__changed_by',
    )

    if user.role == 'superadmin':
        return queryset

    if user.role == 'employee':
        return queryset.filter(employee=user)

    if user.role == 'operator':
        organization_ids = KitchenOperatorProfile.objects.filter(
            user=user,
        ).values_list(
            'kitchen__organizations__id',
            flat=True,
        )

        return queryset.filter(
            organization_id__in=organization_ids,
        ).distinct()

    return queryset.none()


def handle_service_error(error):
    if isinstance(error, PermissionDenied):
        return Response(
            {'detail': str(error)},
            status=status.HTTP_403_FORBIDDEN,
        )

    if isinstance(error, DjangoValidationError):
        if hasattr(error, 'message_dict'):
            detail = error.message_dict
        else:
            detail = error.messages

        return Response(
            {'detail': detail},
            status=status.HTTP_400_BAD_REQUEST,
        )

    raise error


class FeedbackListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = get_visible_feedback_queryset(
            request.user
        ).order_by('-created_at')

        serializer = FeedbackSerializer(
            queryset,
            many=True,
            context={'request': request},
        )

        return Response(serializer.data)

    def post(self, request):
        try:
            feedback = create_feedback(
                employee=request.user,
                feedback_type=request.data.get('feedback_type', ''),
                subject=request.data.get('subject', ''),
                message=request.data.get('message', ''),
            )
        except (PermissionDenied, DjangoValidationError) as error:
            return handle_service_error(error)

        serializer = FeedbackSerializer(
            feedback,
            context={'request': request},
        )

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )


class FeedbackDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        feedback = get_object_or_404(
            get_visible_feedback_queryset(request.user),
            pk=pk,
        )

        serializer = FeedbackSerializer(
            feedback,
            context={'request': request},
        )

        return Response(serializer.data)


class FeedbackCommentCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        feedback = get_object_or_404(
            get_visible_feedback_queryset(request.user),
            pk=pk,
        )

        input_serializer = FeedbackCommentCreateSerializer(
            data=request.data
        )
        input_serializer.is_valid(raise_exception=True)

        try:
            comment = add_feedback_comment(
                user=request.user,
                feedback=feedback,
                message=input_serializer.validated_data['message'],
                is_internal=input_serializer.validated_data['is_internal'],
            )
        except (PermissionDenied, DjangoValidationError) as error:
            return handle_service_error(error)

        serializer = FeedbackCommentSerializer(
            comment,
            context={'request': request},
        )

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )


class FeedbackStatusChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        feedback = get_object_or_404(
            get_visible_feedback_queryset(request.user),
            pk=pk,
        )

        try:
            feedback = change_feedback_status(
                user=request.user,
                feedback=feedback,
                new_status=request.data.get('status', ''),
                comment=request.data.get('comment', ''),
            )
        except (PermissionDenied, DjangoValidationError) as error:
            return handle_service_error(error)

        serializer = FeedbackSerializer(
            feedback,
            context={'request': request},
        )

        return Response(serializer.data)


class FeedbackAssignOperatorView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        feedback = get_object_or_404(
            get_visible_feedback_queryset(request.user),
            pk=pk,
        )

        operator_id = request.data.get('operator_id')

        if not operator_id:
            return Response(
                {'detail': 'Не указан operator_id.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from django.contrib.auth import get_user_model

        User = get_user_model()

        operator = get_object_or_404(
            User,
            pk=operator_id,
        )

        try:
            feedback = assign_feedback_operator(
                user=request.user,
                feedback=feedback,
                operator=operator,
            )
        except (PermissionDenied, DjangoValidationError) as error:
            return handle_service_error(error)

        serializer = FeedbackSerializer(
            feedback,
            context={'request': request},
        )

        return Response(serializer.data)


class ProtectedFeedbackMediaView(APIView):
    """Выдаёт фотографии только пользователям с доступом к обращению."""

    permission_classes = [IsAuthenticated]

    def get(self, request, file_path):
        attachment = get_object_or_404(
            FeedbackAttachment.objects.select_related('feedback').filter(
                feedback__in=get_visible_feedback_queryset(
                    request.user
                ).values('pk')
            ),
            file=f'feedback/{file_path}',
        )

        try:
            file_handle = attachment.file.open('rb')
        except (FileNotFoundError, OSError):
            raise Http404('Файл вложения не найден.')

        content_type, _ = mimetypes.guess_type(attachment.file.name)

        response = FileResponse(
            file_handle,
            content_type=content_type or 'application/octet-stream',
        )
        response['X-Content-Type-Options'] = 'nosniff'

        return response


class FeedbackAttachmentCreateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        feedback = get_object_or_404(
            get_visible_feedback_queryset(request.user),
            pk=pk,
        )

        if feedback.employee_id != request.user.id:
            if request.user.role not in ('operator', 'superadmin'):
                return Response(
                    {'detail': 'Нет прав на добавление фотографии.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

        serializer = FeedbackAttachmentSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        attachment = serializer.save(
            feedback=feedback,
            uploaded_by=request.user,
        )

        return Response(
            FeedbackAttachmentSerializer(attachment).data,
            status=status.HTTP_201_CREATED,
        )
