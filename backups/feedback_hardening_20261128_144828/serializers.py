
import warnings

from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from .models import (
    Feedback,
    FeedbackComment,
    FeedbackAttachment,
    FeedbackStatusHistory,
)


class FeedbackCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = FeedbackComment
        fields = [
            'id',
            'feedback',
            'author',
            'author_name',
            'message',
            'is_internal',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'feedback',
            'author',
            'author_name',
            'created_at',
        ]

    def get_author_name(self, obj):
        return obj.author.get_full_name() or obj.author.username


class FeedbackAttachmentSerializer(serializers.ModelSerializer):
    MAX_FILE_SIZE = 5 * 1024 * 1024
    MAX_IMAGE_DIMENSION = 8000
    MAX_IMAGE_PIXELS = 40_000_000

    ALLOWED_FORMATS = {
        'jpg': 'JPEG',
        'jpeg': 'JPEG',
        'png': 'PNG',
        'webp': 'WEBP',
    }

    class Meta:
        model = FeedbackAttachment
        fields = [
            'id',
            'feedback',
            'uploaded_by',
            'file',
            'uploaded_at',
        ]
        read_only_fields = [
            'id',
            'feedback',
            'uploaded_by',
            'uploaded_at',
        ]

    def validate_file(self, uploaded_file):
        if uploaded_file.size > self.MAX_FILE_SIZE:
            raise serializers.ValidationError(
                'Размер изображения не должен превышать 5 МБ.'
            )

        filename = uploaded_file.name or ''
        extension = filename.rsplit('.', 1)[-1].lower()

        if extension not in self.ALLOWED_FORMATS:
            raise serializers.ValidationError(
                'Допустимые форматы: JPG, JPEG, PNG и WEBP.'
            )

        expected_format = self.ALLOWED_FORMATS[extension]

        try:
            uploaded_file.seek(0)

            with warnings.catch_warnings():
                warnings.simplefilter(
                    'error',
                    Image.DecompressionBombWarning,
                )

                with Image.open(uploaded_file) as image:
                    actual_format = image.format
                    width, height = image.size

                    if actual_format != expected_format:
                        raise serializers.ValidationError(
                            'Содержимое файла не соответствует его расширению.'
                        )

                    if (
                        width > self.MAX_IMAGE_DIMENSION
                        or height > self.MAX_IMAGE_DIMENSION
                    ):
                        raise serializers.ValidationError(
                            'Размеры изображения не должны превышать 8000 × 8000 пикселей.'
                        )

                    if width * height > self.MAX_IMAGE_PIXELS:
                        raise serializers.ValidationError(
                            'Изображение имеет слишком большое разрешение.'
                        )

                    image.verify()

        except serializers.ValidationError:
            raise
        except (
            UnidentifiedImageError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            OSError,
            ValueError,
        ):
            raise serializers.ValidationError(
                'Файл повреждён или не является корректным изображением.'
            )
        finally:
            uploaded_file.seek(0)

        return uploaded_file


class FeedbackStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = FeedbackStatusHistory
        fields = [
            'id',
            'feedback',
            'old_status',
            'new_status',
            'changed_by',
            'changed_by_name',
            'comment',
            'created_at',
        ]
        read_only_fields = fields

    def get_changed_by_name(self, obj):
        return obj.changed_by.get_full_name() or obj.changed_by.username


class FeedbackSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    assigned_operator_name = serializers.SerializerMethodField()
    comments = FeedbackCommentSerializer(many=True, read_only=True)
    attachments = FeedbackAttachmentSerializer(many=True, read_only=True)
    status_history = FeedbackStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Feedback
        fields = '__all__'
        read_only_fields = (
            'id',
            'employee',
            'organization',
            'office',
            'feedback_type',
            'subject',
            'message',
            'status',
            'assigned_operator',
            'created_at',
            'updated_at',
            'resolved_at',
        )

    def get_employee_name(self, obj):
        return obj.employee.get_full_name() or obj.employee.username

    def get_assigned_operator_name(self, obj):
        if not obj.assigned_operator:
            return None

        return (
            obj.assigned_operator.get_full_name()
            or obj.assigned_operator.username
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)

        request = self.context.get('request')

        if request and getattr(request.user, 'role', None) == 'employee':
            data['comments'] = [
                comment
                for comment in data['comments']
                if not comment['is_internal']
            ]

        return data
