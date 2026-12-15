from django.db.migrations.loader import MigrationLoader


def test_notification_migrations_load_without_sqlite_aliases():
    loader = MigrationLoader(None, ignore_no_migrations=True)
    assert (
        "kernelCI_cache",
        "0014_notification_tables_on_default",
    ) in loader.disk_migrations
