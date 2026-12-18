from django.db import migrations

from kernelCI_app.queries.fact_checkouts_read import (
    DROP_FACT_CHECKOUTS_READ_SQL,
    FACT_CHECKOUTS_READ_SQL,
)


class Migration(migrations.Migration):
    dependencies = [
        ("kernelCI_app", "0031_fact_checkouts"),
    ]

    operations = [
        migrations.RunSQL(
            sql=FACT_CHECKOUTS_READ_SQL,
            reverse_sql=DROP_FACT_CHECKOUTS_READ_SQL,
        ),
    ]
