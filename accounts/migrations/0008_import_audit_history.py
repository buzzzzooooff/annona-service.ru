from django.db import migrations


def import_history(apps, schema_editor):
    db = schema_editor.connection.alias
    Event = apps.get_model('accounts', 'AuditEvent').objects.using(db)

    def record(actor, happened, action, path, details=None):
        username = actor.username if actor else 'Автор не указан'
        entry = Event.create(
            actor=username, role=actor.role if actor else '', action=action,
            method='POST', path=path, details=details or {},
            search_text=f'{username} {action} {path} {happened.isoformat()} {details or ""}'.casefold(),
        )
        Event.filter(pk=entry.pk).update(occurred_at=happened)

    for user in apps.get_model('accounts', 'User').objects.using(db).iterator():
        record(None, user.date_joined, 'Создание учётной записи', '/accounts/', {'username': user.username})

    for app, model, key, label, route in [
        ('orders', 'OrderStatusHistory', 'order_id', 'История статуса заказа', 'orders'),
        ('deliveries', 'DeliveryStatusHistory', 'delivery_id', 'История статуса доставки', 'deliveries'),
        ('feedback', 'FeedbackStatusHistory', 'feedback_id', 'История статуса обращения', 'feedback'),
    ]:
        for row in apps.get_model(app, model).objects.using(db).select_related('changed_by').iterator():
            record(row.changed_by, row.created_at, label, f'/api/{route}/{getattr(row, key)}/',
                   {'previous_status': row.old_status, 'status': row.new_status})


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0007_audit_and_order_messages'),
        ('orders', '0004_audit_and_order_messages'),
        ('deliveries', '0004_alter_deliverypackage_order'),
        ('feedback', '0001_initial'),
    ]
    operations = [migrations.RunPython(import_history, migrations.RunPython.noop)]
