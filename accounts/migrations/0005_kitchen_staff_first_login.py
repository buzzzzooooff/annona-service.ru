from django.db import migrations


def clear_first_login_for_kitchen_staff(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    User.objects.using(schema_editor.connection.alias).filter(
        role__in=('operator', 'manager'), is_first_login=True,
    ).update(is_first_login=False)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0004_alter_user_role')]

    operations = [
        migrations.RunPython(clear_first_login_for_kitchen_staff, migrations.RunPython.noop),
    ]
