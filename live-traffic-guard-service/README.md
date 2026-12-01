# Live Traffic Guard Service

High-throughput Node.js/Express microservice extracted from `live_page/server/modules/traffic`, providing sliding-window rate limiting and rolling P50/P95/P99 latency telemetry.

## Running
```bash
docker build -t live-traffic-guard-service .
docker run -p 8175:8175 live-traffic-guard-service
```
