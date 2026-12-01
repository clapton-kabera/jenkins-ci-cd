# Flask CI/CD with Full Observability and Security

A containerized Flask service deployed by a Jenkins pipeline, extended with a
complete observability and security stack:

- **Metrics:** Prometheus scrapes the app and Node Exporter; Grafana visualizes them
- **Alerting:** Prometheus rule fires when the 5xx error rate exceeds 5%
- **Logging:** container logs stream to AWS CloudWatch Logs
- **Auditing and threat detection:** AWS CloudTrail (encrypted S3 storage with lifecycle rules) and GuardDuty

## Architecture
![architecture diagram](../screenshots/monitoring-lab-architecture.png)

## Repository layout

```
├── Dockerfile
├── Jenkinsfile
├── README.md                                         # README file for the flask app
├── app.py                                            # app logic and endpoints.
├── flask-app-server-key.pem
├── monitoring-logging-sec
│   ├── README.md
│   ├── alert_rules.yml
│   ├── docker-compose.yml
│   ├── prometheus.yml
│   └── traffic_gen.sh
├── requirements-dev.txt
├── requirements.txt
├── screenshots
│   ├── app_in_browser.png
│   ├── ci-cd-architecture.png
│   ├── docker_in_ec2.png
│   ├── jenkins_version.png
│   ├── monitoring-lab-architecture.png
│   └── pipeline_graph.png
└── tests
    ├── conftest.py
    └── test_app.py
```

## Application endpoints

| Endpoint | Purpose |
|---|---|
| `/` | Landing page showing the deployed version |
| `/health` | Health check (excluded from metrics) |
| `/metrics` | Prometheus metrics |
| `/api/add?a=2&b=3` | Adds two numbers; tracked by `app_add_operations_total{outcome}` |
| `/api/slow` | Random 0.1 to 2 s latency, for histogram data |
| `/api/flaky?rate=0.3` | Returns HTTP 500 at the given rate, used to trigger the alert |
| `/api/boom` | Unhandled exception, returns HTTP 500 |

Custom metrics: `app_add_operations_total`, `app_slow_jobs_in_progress`, `app_info`.
Default metrics from `prometheus-flask-exporter`: `flask_http_request_total`,
`flask_http_request_duration_seconds`, `flask_http_request_exceptions_total`.

## Setup

### 1. Deploy the app (Jenkins)

Pushing to GitHub triggers the pipeline. The deploy stage runs the container on the
shared Docker network with CloudWatch logging:

```bash
docker run -d --name flask-app --network monitoring -p 80:5000 \
  -e APP_VERSION=$BUILD_NUMBER \
  --log-driver=awslogs \
  --log-opt awslogs-region=<region> \
  --log-opt awslogs-group=/lab/flask-app \
  --log-opt awslogs-create-group=true \
  <image>
```

Verify: `curl localhost:80/metrics | grep flask_http_request_total`

### 2. Prometheus and Grafana

```bash
docker exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker restart prometheus
```

- Prometheus UI: `http://<ec2-public-ip>:9090` (check **Status > Targets** and **Alerts**)
- Grafana UI: `http://<ec2-public-ip>:3000`; add a Prometheus data source with URL `http://prometheus:9090`
- Import `monitoring/grafana/dashboard.json` (Dashboards > New > Import)

### 3. AWS services (console)

| Service | Configuration |
|---|---|
| IAM | Role `ec2-cloudwatch-logs` with CloudWatch Logs permissions, attached to the EC2 instance |
| CloudWatch Logs | Log group `/lab/flask-app`, retention 1 week |
| CloudTrail | Trail `lab-trail`, management events (read and write), SSE-KMS encryption, log file validation |
| S3 | CloudTrail bucket with default encryption and a lifecycle rule (Standard-IA at 30 days, expire at 90 days) |
| GuardDuty | Enabled; sample findings generated for demonstration |

## Dashboard (RED method)

| Panel | Query |
|---|---|
| Requests per second | `sum(rate(flask_http_request_total[$__rate_interval]))` |
| Error rate | `sum(rate(flask_http_request_total{status=~"5.."}[$__rate_interval])) / sum(rate(flask_http_request_total[$__rate_interval]))` |
| Latency p50/p95/p99 | `histogram_quantile(0.95, sum by (le) (rate(flask_http_request_duration_seconds_bucket[$__rate_interval])))` |
| Status codes | `sum by (status) (rate(flask_http_request_total[$__rate_interval]))` |
| Slow jobs in flight | `app_slow_jobs_in_progress` |
| Host CPU | `100 - avg(rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval])) * 100` |

## Alerts

| Alert | Condition | For | Severity |
|---|---|---|---|
| `HighErrorRate` | 5xx ratio > 5% over 1 m | 1 m | critical |
| `AppDown` | `up{job="flask-app"} == 0` | 30 s | critical |

A 1-minute window is used so the alert is demonstrable quickly. A production setup
would normally use 5 minutes plus Alertmanager for notifications.

## Verification procedure

1. Start baseline traffic: `./scripts/gen_traffic.sh http://<ec2-ip>:5000`
2. Confirm dashboards show steady traffic
3. Induce failures: `FAIL_RATE=0.5 ./scripts/gen_traffic.sh http://<ec2-ip>:5000`
4. Watch `HighErrorRate` move from Pending to Firing at `:9090/alerts`
5. Restore with `FAIL_RATE=0.02`; the alert returns to Inactive
6. Check CloudWatch for access logs, CloudTrail Event history for recorded API calls,
   and GuardDuty for sample findings

## Security notes

- Restrict security group ports 9090, 3000 and 9100 to your own IP; never expose them to `0.0.0.0/0`
- Node Exporter (9100) should only be reachable from the Prometheus container or the instance itself
- The CloudWatch IAM role should use least privilege outside of a lab setting
- CloudTrail logs are encrypted with KMS and validated; lifecycle rules limit retention cost

## Cleanup

After collecting all evidence:

1. Disable GuardDuty
2. Delete the CloudTrail trail
3. Empty and delete the S3 bucket; schedule the KMS key for deletion
4. Delete the `/lab/flask-app` log group
5. Detach and delete the IAM role and any test users
6. Terminate the monitoring EC2 instance; release Elastic IPs; delete unused volumes and security groups

## Tech stack

Flask, Gunicorn, Docker, Jenkins, Prometheus, Node Exporter, Grafana,
AWS CloudWatch, CloudTrail, GuardDuty, S3, KMS, IAM.
