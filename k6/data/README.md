# K6 Performance Tests Database Setup

## Database Population

You'll need a dataset for the tests, and you can create it by dumping the data from an existing database.

To do so, you can use the `pg_dump` command line tool. In the directory where you want to dump the file, run:

```
pg_dump -h localhost -p 5434 -d dashboard -U admin --no-owner --no-acl > "dump.sql"
```

it will then ask for the user password and start dumping the database. This will dump the local (docker volume) database. For a different database connections you can simply adjust the parameters of the command. `--no-owner --no-acl` make the dump restore with the test database user.

The dump must end up at `k6/data/dump.sql` (it is ignored by git).

> [!NOTE]
> The test database will be used as a connection in the test backend. It should be in the same schema as the models you'll test.
> If you use the `pg_dump` tool you can dump not only the data but also the schema, meaning that no migrations are required.

### Method 1: Using init scripts (Automatic on container startup)

1. Place your SQL dump file as `dump.sql` in this directory
2. Update the time window in `k6/tests/lib/dump.js` to match the data in your dump, since listing endpoints default to a window relative to now
3. Run the tests as described in [docs/performanceTests.md](../../docs/performanceTests.md)

**How it restores**: Postgres runs `dump.sql` from `/docker-entrypoint-initdb.d` only when the database volume is empty (first start). Then `init-db.sh` runs `ANALYZE`, so the first queries have planner statistics.

This prevents duplicate data insertion on container restarts.

### Method 2: Using psql from host

From outside docker, you can run the following command
```bash
psql -h localhost -p 5436 -U admin -d dashboard < your_dump_file.sql
```

## Database Connection Details

- **Host**: k6-db (within docker network) or localhost (locally)
- **Port**: 5432 (within docker network) or 5436 (locally)
- **Database**: dashboard
- **Username**: admin
- **Password**: admin

## Restore Behavior

- **First run**: The database volume is empty → `dump.sql` is restored and `ANALYZE` runs
- **Subsequent runs**: The database volume has data → the init scripts do not run again
- **Force restore**: Delete the volume or run the clean start commands below

## Clean Start

To start with a fresh database:
```bash
docker compose -f docker-compose.k6.yml down -v
docker compose -f docker-compose.k6.yml up --build --abort-on-container-exit --exit-code-from k6
```