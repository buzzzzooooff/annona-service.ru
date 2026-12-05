import django.db.models.deletion
from django.db import migrations, models


def move_limits_to_offices(apps, schema_editor):
    DailyLimit = apps.get_model('limits', 'DailyLimit')
    Office = apps.get_model('organizations', 'Office')
    db = schema_editor.connection.alias
    limits = DailyLimit.objects.using(db)
    for limit in list(limits.order_by('pk')):
        office_ids = list(
            Office.objects.using(db)
            .filter(organization_id=limit.organization_id)
            .order_by('pk')
            .values_list('pk', flat=True)
        )
        if not office_ids:
            limits.filter(pk=limit.pk).delete()
            continue
        limits.filter(pk=limit.pk).update(office_id=office_ids[0])
        for office_id in office_ids[1:]:
            copied = limits.create(
                organization_id=limit.organization_id,
                office_id=office_id,
                amount=limit.amount,
                is_active=limit.is_active,
            )
            limits.filter(pk=copied.pk).update(
                created_at=limit.created_at, updated_at=limit.updated_at,
            )


class Migration(migrations.Migration):
    dependencies = [
        ('limits', '0001_initial'),
        ('organizations', '0002_office_kitchen'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='dailylimit', name='unique_active_daily_limit_per_org',
        ),
        migrations.AddField(
            model_name='dailylimit', name='office',
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name='daily_limits', to='organizations.office', verbose_name='Офис',
            ),
        ),
        migrations.RunPython(move_limits_to_offices),
        migrations.RemoveField(model_name='dailylimit', name='organization'),
        migrations.AlterField(
            model_name='dailylimit', name='office',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='daily_limits', to='organizations.office', verbose_name='Офис',
            ),
        ),
        migrations.AlterModelOptions(
            name='dailylimit',
            options={
                'ordering': ['office'], 'verbose_name': 'Дневной лимит',
                'verbose_name_plural': 'Дневные лимиты',
            },
        ),
        migrations.AddConstraint(
            model_name='dailylimit',
            constraint=models.UniqueConstraint(
                fields=('office',), condition=models.Q(is_active=True),
                name='unique_active_daily_limit_per_office',
            ),
        ),
    ]
