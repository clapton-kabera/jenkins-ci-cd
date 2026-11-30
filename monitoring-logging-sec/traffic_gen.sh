#!/usr/bin/env bash
HOST=${1:-http://54.85.74.45}
while true; do
  curl -s -o /dev/null "$HOST/"
  curl -s -o /dev/null "$HOST/api/add?a=$((RANDOM%100))&b=$((RANDOM%100))"
  curl -s -o /dev/null "$HOST/api/add?a=x&b=1"          # 400
  curl -s -o /dev/null "$HOST/api/slow"
  curl -s -o /dev/null "$HOST/api/flaky?rate=${FAIL_RATE:-0.02}"
  sleep 0.2
done
