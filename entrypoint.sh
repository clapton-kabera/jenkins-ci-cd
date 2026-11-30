#!/usr/bin/env bash

set -euo pipefail

rm -rf /tmp/prom_multiproc

mkdir -p /tmp/prom_multiproc

exec "$@"
