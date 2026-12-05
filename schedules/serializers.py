from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from .models import OfficeSchedule, ScheduleException


class OfficeScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = OfficeSchedule
        fields = "__all__"
        read_only_fields = ("id",)
        validators = [
            UniqueTogetherValidator(
                queryset=OfficeSchedule.objects.all(),
                fields=("office", "weekday"),
                message="Для этого офиса уже есть расписание на выбранный день недели. Измените существующую запись.",
            ),
        ]

    def validate(self, attrs):
        instance = self.instance

        open_time = attrs.get(
            "order_open_time",
            instance.order_open_time if instance else None,
        )
        close_time = attrs.get(
            "order_close_time",
            instance.order_close_time if instance else None,
        )
        delivery_time = attrs.get(
            "planned_delivery_time",
            instance.planned_delivery_time if instance else None,
        )

        is_working_day = attrs.get("is_working_day", instance.is_working_day if instance else True)
        if is_working_day and None in (open_time, close_time, delivery_time):
            raise serializers.ValidationError(
                "Укажите время открытия, закрытия и доставки для рабочего дня."
            )

        if open_time is not None and close_time is not None:
            if open_time >= close_time:
                raise serializers.ValidationError({
                    "order_close_time":
                        "Время закрытия должно быть позже открытия."
                })

        if close_time is not None and delivery_time is not None:
            if close_time >= delivery_time:
                raise serializers.ValidationError({
                    "planned_delivery_time":
                        "Доставка должна быть позже закрытия заказов."
                })

        return attrs


class ScheduleExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleException
        fields = "__all__"
        read_only_fields = ("id",)
        validators = [
            UniqueTogetherValidator(
                queryset=ScheduleException.objects.all(),
                fields=("office", "date"),
                message="Для этого офиса уже есть исключение на выбранную дату. Измените существующую запись.",
            ),
        ]

    def validate(self, attrs):
        instance = self.instance

        is_working_day = attrs.get(
            "is_working_day",
            instance.is_working_day if instance else False,
        )

        open_time = attrs.get(
            "order_open_time",
            instance.order_open_time if instance else None,
        )
        close_time = attrs.get(
            "order_close_time",
            instance.order_close_time if instance else None,
        )
        delivery_time = attrs.get(
            "planned_delivery_time",
            instance.planned_delivery_time if instance else None,
        )

        if is_working_day and any(
            value is None
            for value in (open_time, close_time, delivery_time)
        ):
            raise serializers.ValidationError(
                "Для рабочего дня необходимо указать время открытия, "
                "закрытия заказов и плановой доставки."
            )

        if open_time is not None and close_time is not None:
            if open_time >= close_time:
                raise serializers.ValidationError({
                    "order_close_time":
                        "Время закрытия должно быть позже открытия."
                })

        if close_time is not None and delivery_time is not None:
            if close_time >= delivery_time:
                raise serializers.ValidationError({
                    "planned_delivery_time":
                        "Доставка должна быть позже закрытия заказов."
                })

        return attrs


class EffectiveScheduleSerializer(serializers.Serializer):
    office_id = serializers.IntegerField()
    date = serializers.DateField()
    is_working_day = serializers.BooleanField()
    order_open_time = serializers.TimeField(
        allow_null=True,
    )
    order_close_time = serializers.TimeField(
        allow_null=True,
    )
    planned_delivery_time = serializers.TimeField(
        allow_null=True,
    )
    source = serializers.ChoiceField(
        choices=("weekly_schedule", "exception", "none"),
    )