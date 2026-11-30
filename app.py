"""A small Flask web service for the Jenkins CI/CD lab."""
import os
import random
import time

from flask import Flask, jsonify, request
from prometheus_client import Counter, Gauge
from prometheus_flask_exporter import PrometheusMetrics

APP_VERSION = os.environ.get("APP_VERSION", "dev")

app = Flask(__name__)
metrics = PrometheusMetrics(app)  # exposes /metrics, tracks every route
metrics.info("app_info", "Application info", version=APP_VERSION)

# ---- Custom metrics (these show up on /metrics automatically) ----
ADD_OPERATIONS = Counter(
    "app_add_operations_total", "Calls to /api/add by outcome", ["outcome"]
)
SLOW_JOBS_IN_PROGRESS = Gauge(
    "app_slow_jobs_in_progress", "Requests currently inside /api/slow"
)


def add_numbers(a, b):
    """Pure function, kept separate from the route so it's easy to unit test."""
    return a + b


@app.route("/")
def index():
    return (
        "<!doctype html>"
        "<title>Flask CI/CD Lab</title>"
        "<h1>Hello from the Jenkins pipeline!</h1>"
        f"<p>Version: <strong>{APP_VERSION}</strong></p>"
    )


@app.route("/health")
@metrics.do_not_track()  # keep health checks out of your RPS/latency graphs
def health():
    """Used by smoke tests and monitoring to check the app is up."""
    return jsonify(status="ok", version=APP_VERSION)


@app.route("/api/add")
def add():
    """Example: /api/add?a=2&b=3 returns {"result": 5.0}."""
    try:
        a = float(request.args["a"])
        b = float(request.args["b"])
    except KeyError:
        ADD_OPERATIONS.labels(outcome="missing_param").inc()
        return jsonify(error="Both 'a' and 'b' query parameters are required"), 400
    except ValueError:
        ADD_OPERATIONS.labels(outcome="not_a_number").inc()
        return jsonify(error="'a' and 'b' must be numbers"), 400
    ADD_OPERATIONS.labels(outcome="success").inc()
    return jsonify(result=add_numbers(a, b))


@app.route("/api/slow")
def slow():
    """Random latency between 0.1s and 2s, gives the histogram something to show."""
    with SLOW_JOBS_IN_PROGRESS.track_inprogress():
        time.sleep(random.uniform(0.1, 2.0))
    return jsonify(status="done")


@app.route("/api/flaky")
def flaky():
    """Fails with HTTP 500 at the given rate. Example: /api/flaky?rate=0.3"""
    try:
        rate = float(request.args.get("rate", "0.1"))
    except ValueError:
        rate = 0.1
    if random.random() < rate:
        return jsonify(error="simulated failure"), 500
    return jsonify(status="ok")


@app.route("/api/boom")
def boom():
    """Raises an unhandled exception, which Flask turns into a 500."""
    raise RuntimeError("simulated crash")


if __name__ == "__main__":
    # Local development only. In the container, gunicorn runs the app instead.
    app.run(host="0.0.0.0", port=5000, debug=True)
