# Data migration to transition legacy advocate/consultant/firm_admin roles to creator/agency_admin

from django.db import migrations


def migrate_roles_forward(apps, schema_editor):
    User = apps.get_model('users', 'User')
    # Update ADVOCATE and CONSULTANT to CREATOR
    User.objects.filter(role__in=['ADVOCATE', 'CONSULTANT']).update(role='CREATOR')
    # Update FIRM_ADMIN to AGENCY_ADMIN
    User.objects.filter(role='FIRM_ADMIN').update(role='AGENCY_ADMIN')


def migrate_roles_backward(apps, schema_editor):
    User = apps.get_model('users', 'User')
    User.objects.filter(role='CREATOR').update(role='ADVOCATE')
    User.objects.filter(role='AGENCY_ADMIN').update(role='FIRM_ADMIN')


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0002_alter_user_role'),
    ]

    operations = [
        migrations.RunPython(migrate_roles_forward, migrate_roles_backward),
    ]

