"""Workrooms app (formerly ``case_rooms``).

Existing databases already contain the legacy ``case_rooms_*`` tables. Instead of
creating empty tables, this migration adopts them in place: tables and the
``advocate_id`` column are renamed, indexes are recreated under their new
names, content types are re-pointed, and the legal-only precedent table is
dropped. Fresh databases simply get the tables created.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

LEGACY_ROOM_TABLE = "case_rooms_caseroom"
LEGACY_NOTE_TABLE = "case_rooms_casenote"
LEGACY_PRECEDENT_TABLE = "case_rooms_caseroomprecedent"
LEGACY_INDEXES = ("caseroom_client_idx", "caseroom_advocate_idx")


def adopt_or_create_tables(apps, schema_editor):
    WorkRoom = apps.get_model("workrooms", "WorkRoom")
    WorkNote = apps.get_model("workrooms", "WorkNote")
    qn = schema_editor.quote_name
    tables = set(schema_editor.connection.introspection.table_names())

    if LEGACY_ROOM_TABLE not in tables:
        schema_editor.create_model(WorkRoom)
        schema_editor.create_model(WorkNote)
        return

    if LEGACY_PRECEDENT_TABLE in tables:
        schema_editor.execute(f"DROP TABLE {qn(LEGACY_PRECEDENT_TABLE)}")
    for index_name in LEGACY_INDEXES:
        schema_editor.execute(f"DROP INDEX IF EXISTS {qn(index_name)}")

    room_table = WorkRoom._meta.db_table
    note_table = WorkNote._meta.db_table
    schema_editor.execute(f"ALTER TABLE {qn(LEGACY_ROOM_TABLE)} RENAME TO {qn(room_table)}")
    schema_editor.execute(f"ALTER TABLE {qn(room_table)} RENAME COLUMN {qn('advocate_id')} TO {qn('creator_id')}")
    schema_editor.execute(f"ALTER TABLE {qn(LEGACY_NOTE_TABLE)} RENAME TO {qn(note_table)}")
    for index in WorkRoom._meta.indexes:
        schema_editor.add_index(WorkRoom, index)

    # Keep admin log entries / permissions attached to the renamed models.
    ContentType = apps.get_model("contenttypes", "ContentType")
    for old_model, new_model in (("caseroom", "workroom"), ("casenote", "worknote")):
        if not ContentType.objects.filter(app_label="workrooms", model=new_model).exists():
            ContentType.objects.filter(app_label="case_rooms", model=old_model).update(
                app_label="workrooms", model=new_model
            )
    ContentType.objects.filter(app_label="case_rooms", model="caseroomprecedent").delete()


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("bookings", "0005_creative_marketplace_rename"),
        ("jobs", "0007_creative_marketplace_rename"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="WorkRoom",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("title", models.CharField(max_length=200)),
                        (
                            "status",
                            models.CharField(
                                choices=[("ACTIVE", "Active"), ("CLOSED", "Closed")], default="ACTIVE", max_length=10
                            ),
                        ),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("updated_at", models.DateTimeField(auto_now=True)),
                        (
                            "appointment",
                            models.ForeignKey(
                                blank=True,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="workrooms",
                                to="bookings.appointment",
                            ),
                        ),
                        (
                            "client",
                            models.ForeignKey(
                                limit_choices_to={"role": "CLIENT"},
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="client_workrooms",
                                to=settings.AUTH_USER_MODEL,
                            ),
                        ),
                        (
                            "creator",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="creator_workrooms",
                                to=settings.AUTH_USER_MODEL,
                            ),
                        ),
                        (
                            "job",
                            models.ForeignKey(
                                blank=True,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="workrooms",
                                to="jobs.job",
                            ),
                        ),
                    ],
                    options={
                        "verbose_name": "WorkRoom",
                        "verbose_name_plural": "WorkRooms",
                        "ordering": ["-updated_at"],
                        "indexes": [
                            models.Index(fields=["client", "status"], name="workroom_client_idx"),
                            models.Index(fields=["creator", "status"], name="workroom_creator_idx"),
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="WorkNote",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("content", models.TextField()),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("updated_at", models.DateTimeField(auto_now=True)),
                        (
                            "author",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="work_notes",
                                to=settings.AUTH_USER_MODEL,
                            ),
                        ),
                        (
                            "room",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="notes",
                                to="workrooms.workroom",
                            ),
                        ),
                    ],
                    options={"ordering": ["created_at"]},
                ),
            ],
            database_operations=[],
        ),
        migrations.RunPython(adopt_or_create_tables, migrations.RunPython.noop),
    ]
