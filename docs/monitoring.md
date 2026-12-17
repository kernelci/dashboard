# Monitoring and Metrics

This document explains how to use the monitoring system in the KernelCI Dashboard project.

## Quick Start

### 1. Start Monitoring Services
```bash
docker compose -f docker-compose.monitoring.yml up -d
```

### 2. Start Your Backend

#### Option A: Using Docker Compose (Recommended)
```bash
# Add monitoring configuration to .env.backend
echo "PROMETHEUS_METRICS_ENABLED=true" >> .env.backend
echo "PROMETHEUS_METRICS_PORT=8001" >> .env.backend
echo "PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus_multiproc_dir" >> .env.backend

# Start the backend with monitoring enabled
docker compose up -d backend

# The backend will automatically expose port 8001 for metrics when PROMETHEUS_METRICS_ENABLED=true
```

> **Note**: For detailed backend setup instructions, see [backend/README.md](../backend/README.md)

#### Option B: Local Development
```bash
# Enable dedicated metrics server (default: False)
export PROMETHEUS_METRICS_ENABLED=True

# Set custom metrics port (default: 8001)
# IMPORTANT: This port must match the port in monitoring/prometheus.yml
export PROMETHEUS_METRICS_PORT=8001

# The metrics server will automatically start on the specified port
# Access metrics at: http://localhost:8001/metrics/
# Use 0.0.0.0:8000 to allow connections from Docker containers (Prometheus)
# This binds to all IPv4 addresses, enabling Prometheus to scrape metrics
# --noreload is required because Django's auto-reloader conflicts with the dedicated metrics thread
poetry run python manage.py runserver 0.0.0.0:8000 --noreload
```

### 3. Import Dashboard in Grafana
1. Go to http://localhost:3000
2. Login: **admin** / **admin**
3. Add data source
4. Select "Prometheus". URL: `http://prometheus:9090`
5. Import Dashboard by JSON File
6. Select: `monitoring/dashboard.json` for API metrics
7. Select: `monitoring/aggregation_process.json` for Aggregation Process metrics

### 4. Verify Everything Works
- **Prometheus**: http://localhost:9090 (show targets)
- **Grafana**: http://localhost:3000 (show your dashboard)
- **Metrics**: http://localhost:8001/metrics/ (show raw metrics)

## Dashboard Features

### API Dashboard

After importing the dashboard, you'll have:

- **Overview** — exporter, deployed version, requests, visitors, error rate, p95 latency, restarts
- **Traffic** — requests by client and status, daily unique visitors
- **Endpoints** — requests, errors, latency, and server time for the selected range
- **Latency** — quantiles, slowest endpoints, slow requests, distribution
- **Audience** — device, OS, browser, referrer
- **Errors** — 4xx/5xx by endpoint, and non-2xx responses by view
- **Backend** — database queries, query duration, response size
- **View time** — foreground time per route for the selected range
- **Deploys** — annotation from `dashboard_build_info` (`DASHBOARD_VERSION`)

The data source, rate window, client, and endpoint are dashboard variables. The rate window defaults to 1h.

### Aggregation Process Dashboard

This dashboard provides visibility into the `process_pending_aggregations` command:

- **Records Written Rate**: Rate of records written to `tree_listing`, `hardware_status`, and `processed_items` tables.
- **Health Status**: Time since the last successful batch processing (alerts if > 5 minutes).
- **Batch Duration Percentiles**: p50, p95, and p99 duration of batch processing.
- **Error Rate**: Rate of errors encountered during processing.

## Implementation Details

### Multi-Worker Gunicorn Support

The monitoring system supports multi-worker Gunicorn deployments using Prometheus' multiprocess mode.

- Each Gunicorn worker writes metrics to shared files in a designated directory (`PROMETHEUS_MULTIPROC_DIR`).
- A separate process (`utils/prometheus_aggregator.py`) reads these files and exposes aggregated metrics via HTTP.

The cron service writes `dashboard_visitors_by_request_count_total` to the `cron-metrics` volume. The API mounts it read-only at `/metrics/cron`. The aggregator adds that counter to the API scrape and ignores other files in the cron directory. A cron restart therefore does not reset API counters such as `django_db_execute_total`.

Each service clears its own multiprocess files on startup. Restarting cron resets the visitor counter. Restarting the API leaves that counter intact. Keep the directories separate because both containers can use the same process IDs.

### Configuration

#### Environment Variables
- `DASHBOARD_VERSION`: Label on `dashboard_build_info` (default: `unknown`)
- `PROMETHEUS_METRICS_ENABLED`: Set to `true` to enable Prometheus metrics (default: `false`)
- `PROMETHEUS_METRICS_PORT`: Port for the metrics aggregator (default: `8001`)
- `PROMETHEUS_MULTIPROC_DIR`: Directory for multiprocess metric files (default: `/tmp/prometheus_multiproc_dir`)
- `PROMETHEUS_CRON_MULTIPROC_DIR`: Optional second directory read by the API. Compose sets this and the cron service’s `PROMETHEUS_MULTIPROC_DIR` to `/metrics/cron`.

### Cronjob Healthchecks

Scheduled jobs run in the `cron` container. Their output is in `docker compose logs cron`. A command pings healthcheck.io only when it calls `run_with_healthcheck_monitoring`. `recompute_hardware_daily`, `update_hardware_registry`, and `warm_metrics_cache` do not.

- The public base URL is defined in code as `HEALTHCHECK_BASE_URL`.
- Private monitor tokens stay in environment variables and are mapped in Django settings.
- Each monitored cron run sends pings to `/start`, `/success`, and `/fail`.

Configure these variables in `.env.backend`:

- `HEALTHCHECK_ID_DELETE_UNUSED_HARDWARE_STATUS`
- `HEALTHCHECK_ID_NOTIFICATIONS_HARDWARE_SUMMARY`
- `HEALTHCHECK_ID_NOTIFICATIONS_METRICS_SUMMARY`
- `HEALTHCHECK_ID_NOTIFICATIONS_NEW_ISSUES`
- `HEALTHCHECK_ID_NOTIFICATIONS_SUMMARY_MICROSOFT`
- `HEALTHCHECK_ID_NOTIFICATIONS_SUMMARY_MAESTRO`
- `HEALTHCHECK_ID_PUBLISH_VISITOR_REQUESTS`

## `prometheus.yml`
- **Target**: `host.docker.internal:8001` (backend running locally)
- **Metrics Path**: `/metrics/`
- **Scrape Interval**: 15 seconds

## Client Analytics

The `BackendRequestMetricsMiddleware` records aggregate usage analytics for
requests to `/api/`. Long-lived Prometheus series are anonymous counts.
Unique-visitor de-duplication uses a short-lived **pseudonymised** fingerprint
in cache (not true anonymisation while the daily salt exists). For the
user-facing privacy statement, see [`PRIVACY.md`](../PRIVACY.md). This section
is the technical/operator reference.

### Metrics emitted

- `dashboard_backend_requests_by_client_total` — labels: `endpoint` (Django URL
  name), `method`, `status_class` (e.g. `2xx`), `client` (`dashboard`, `kci-dev`,
  `script`, `bot`, `unknown`), `browser`, `os`, `device` (coarse User-Agent buckets; bots
  bucketed as `bot`), `referrer_domain` (the external `Referer` domain truncated
  to 100 chars; same-host/direct becomes `direct_or_internal`).
- `dashboard_unique_visitors_total`, `dashboard_unique_visitors_by_endpoint_total`
  — daily de-duplicated visitor counts (counters only; no visitor IDs in labels).
  Label `client`: `dashboard` (recognized browser), `kci-dev` (UA `kci-dev/…`),
  `script` (`curl/`, `wget/`, `python-requests/`), `bot` (crawler heuristics),
  or `unknown` (empty or unrecognized User-Agent). `kci-dev` requests use
  browser `kci-dev`, device `cli`, and the OS family from `(Linux)`, `(macOS)`,
  or `(Windows)` when that token is present.
- `dashboard_kci_dev_requests_by_version_total` — `kci-dev` requests only, labels
  `version` and `client` (`kci-dev`). A short release token such as `0.1.11` or
  `0.1.11.dev0` is kept. A missing or other token is `unknown`.
- `dashboard_visitors_by_request_count_total` — at publish time, each visitor
  increments exactly one counter with labels `client` and `band` (`1-5`,
  `6-10`, …, `501-999`, `1000+`). A stored count of 1000 is the cap and
  publishes as `1000+`. Grafana
  **Visitors by request count** uses eight instant queries (one per band label,
  low to high) on `dashboard_visitors_by_request_count_total`. Values are
  cumulative counters since process start (one increment per visitor at publish
  time), not a daily rate; use `increase(...[$__range:])` over the selected range. The visitor hash is not a label.
- `dashboard_backend_request_latency_seconds` — histogram of `/api/` request
  latency in seconds, labelled by `endpoint`, `method`, and `client`. Buckets match the
  Django latency histogram. `/api/` requests are not observed on
  `django_http_requests_latency_seconds_by_view_method`; that series stays for
  other routes, including `/admin/`. Django status and exception counters are
  unchanged.
- `dashboard_route_visible_seconds` — histogram of how long a dashboard route
  stayed in the foreground. Label `route` keeps a tree name, branch, and
  hardware id that already exist in `checkouts` or `hardware_status`. An
  unknown one is stored as its `$placeholder`, as are a build, test, boot,
  issue, or commit id. The query string is not included. One sample per visible
  stretch. A stretch ends when the path changes or when the tab goes hidden;
  time spent hidden is not included. Buckets are 1, 5, 15, 30, 60, 120, 300,
  600, 1800, and +Inf. The 1s bucket is a stay of at most one second.
  `POST /api/analytics/visible/` takes a JSON body, `route` and `time_ms`.
  The handler divides `time_ms` by 1000 and stores at most 86400 seconds. It
  does not increment the client-request counter, the latency histogram, or
  the unique-visitor count.

Local publish of a finished UTC day (needs the same `PROMETHEUS_MULTIPROC_DIR`
as the backend worker). Omit `--date` for yesterday. Today is refused so a
manual run cannot lock visitors out of the 00:15 job:

```bash
cd backend && poetry run python manage.py publish_visitor_requests --date YYYY-MM-DD
```

The Grafana dashboard variable **Client** filters the request, unique-visitor,
and latency series with `client=~"$client"`. **All clients** is `.+`. **Unique
Visitors** sums the selected clients into one number. **Requests by Client**
keeps one slice per selected client. Browser, OS, device, referrer, and status
panels use the same filter. **kci-dev Requests by Version** uses it too, so
Dashboard, Scripts, Bots, and Unknown show no slices. **Total Calls by
Endpoint** sums `dashboard_backend_requests_by_client_total` by `endpoint` and
`client`. **Average Response Time by Endpoint** is the latency histogram's
`_sum / _count`, plus p50 and p95 from its buckets. **Endpoint Performance
Summary** uses the counter for calls and the histogram for total time and
average.

### Pseudonymisation mechanism

Unique visitors are de-duplicated without writing raw IP or User-Agent to
metrics:

- Client IP and User-Agent are **processed in memory** only to compute
  `HMAC-SHA256(daily_salt, "<client_ip>|<user_agent>")`, then discarded.
- `daily_salt` is a random 32-byte secret generated per UTC day, kept only in
  the cache (Redis) with a ~25h TTL, never persisted to disk by this feature,
  rotated daily.
- Only the hash is used as a `cache.add` de-duplication key (~25h TTL).
- Request-count keys refresh that TTL on each `/api/` hit so keys remain until
  the 00:15 UTC publish job runs for that analytics day.
- Under GDPR, IP is personal data; the cache key is **pseudonymised personal
  data** for up to ~25h. After salt and keys expire, only aggregate counters
  remain (anonymous).

### Operator notes

- **Cache access is sensitive**: while a day's salt lives in the cache, an
  attacker with cache access could brute-force the limited IP+UA space for that
  day. Restrict Redis/memcached access accordingly. Secret salt + daily
  rotation mitigates cross-day linkage.
- Do not export or scrape cache keys into logs or long-term storage.
