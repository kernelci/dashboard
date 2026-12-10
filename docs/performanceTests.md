# Performance Testing

This project includes two types of performance testing:

1. **K6 Testing** - For API endpoint load testing
2. **Pytest-Benchmark** - For backend component performance benchmarking

---

## K6 Testing Framework

K6 is used for performance and load testing of API endpoints.

### Quick Start

1. Place a database dump at `./k6/data/dump.sql`. See `./k6/data/README.md`. Without it the database is empty and the tests fail.
2. From the repository root, run `make k6` (or `make k6 TESTS="treeListing hardwareDetails"` to run only some tests). It rebuilds the images, runs the tests with your user id and removes the containers afterwards.

Or run the tests directly using Docker Compose:

```bash
docker compose -f docker-compose.k6.yml up --build --abort-on-container-exit --exit-code-from k6
```

This builds the images, starts the database, redis and backend, runs the tests and stops everything when k6 finishes. The command exits with the k6 exit code, so it fails if any test fails.

The results are written to `./k6/results/` as your host user, which is expected to be `1000:1000`. If it is not, set `K6_UID` and `K6_GID`:

```bash
K6_UID=$(id -u) K6_GID=$(id -g) docker compose -f docker-compose.k6.yml up --build --abort-on-container-exit --exit-code-from k6
```

To stop and remove the containers, run `docker compose -f docker-compose.k6.yml down` (add `-v` to also delete the database volume).

### Project Structure

- **Test files**: Place your K6 test scripts in `./k6/tests/`
- **Shared helpers**: `./k6/tests/lib/` has modules imported by the tests (they are not run as tests):
  - `dump.js`: the time window covered by the dump. Listing endpoints default to a window relative to now, so update it when you change the dump.
  - `limits.js`: the maximum response time accepted by the checks.
- **Results**: A summary file per test (`<test>_summary_<timestamp>.json`) is saved to `./k6/results/`
- **Dataset**: Test data should be placed in `./k6/data`. See `./k6/data/README.md` for initialization instructions.

### Configuration

By default, the docker compose command will run all .js files in `./k6/tests/`. To run only some of them, pass their names (without `.js`) to the `k6` service:

```bash
K6_UID=$(id -u) K6_GID=$(id -g) docker compose -f docker-compose.k6.yml run --rm k6 treeListing hardwareDetails
docker compose -f docker-compose.k6.yml down
```

You can also set them in the `command` of the `k6` service in `docker-compose.k6.yml`.

Every test fails if any of its checks fails (`checks` threshold), and the container exits with a non-zero code if any test fails.

## pytest-benchmark Performance Tests

pytest-benchmark is used for performance benchmarking of backend components such as the ingester.

### Prerequisites

1. **Test Database**: You need a running test database. Start it with:

   ```bash
   docker compose -f docker-compose.test.yml up test_db -d
   ```

### Running Performance Tests

#### Local Execution

The easiest way to run performance tests locally is using the provided script:

```bash
cd backend
./run_perf_tests.sh
```

This script:

- Sets the correct database connection parameters
- Runs pytest with the `performance` marker
- Disables parallel execution (required for accurate benchmarks with pytest-benchmark)

#### Manual Execution

You can also run performance tests manually with more control:

```bash
cd backend
export DJANGO_SETTINGS_MODULE=kernelCI.perf_test_settings
export TEST_DB_HOST=localhost
export TEST_DB_PORT=5435
poetry run pytest -m performance --use-local-db -n 0
```

#### Running Specific Performance Tests

To run a specific performance test file:

```bash
cd backend
./run_perf_tests.sh kernelCI_app/tests/performanceTests/test_ingest_perf.py
```

### Understanding the Output

Performance tests generate detailed statistics including:

- **Mean execution time**: Average time taken across all rounds
- **Standard deviation**: Variability in execution times
- **Min/Max times**: Fastest and slowest execution times

Example output:

```
test_ingest_perf
  Mean: 8.23s
  Std Dev: 0.45s
  Min: 7.89s
  Max: 9.01s
```

### Benchmark Results Storage

pytest-benchmark automatically saves detailed benchmark results to a `.benchmarks` folder in JSON format. This folder contains comprehensive performance data including:

- Historical benchmark runs
- Detailed timing statistics for each test
- Comparison data between runs
- Additional metadata about the test execution environment

### Important Notes

- **Performance thresholds**: Tests assert mean execution time < 10s. This may vary on different hardware or CI environments.
- **Database setup**: Uses dedicated `perf_test_settings.py` which enables migrations for proper schema setup.
- **Parallel execution**: Must run with `-n 0` (no parallel execution) for accurate benchmarking and avoid conflicts with pytest-benchmark.
- **File cleanup**: Tests automatically backup and restore submission files between rounds.
