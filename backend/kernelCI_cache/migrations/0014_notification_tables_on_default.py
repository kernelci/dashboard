from django.db import migrations, models


def create_tables(apps, schema_editor):
    for name in ("NotificationsCheckout", "NotificationsIssue"):
        schema_editor.create_model(apps.get_model("kernelCI_cache", name))


class Migration(migrations.Migration):
    dependencies = [
        ("kernelCI_cache", "0013_delete_checkoutscache"),
    ]

    operations = [
        # The sqlite file keeps its schema; only the PostgreSQL tables get the unique index.
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="notificationscheckout",
                    name="notification_message_id",
                    field=models.TextField(unique=True),
                ),
            ],
        ),
        migrations.RunPython(create_tables, hints={"target_db": "default"}),
    ]
