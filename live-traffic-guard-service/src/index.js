import express from 'express';
import os from 'os';

const app = express();
app.use(express.json());

const PORT = parseInt(process.env.PORT || '8175', 10);
const RATE_LIMIT_WINDOW_MS = 60 * 1000;
const MAX_READ_REQ = parseInt(process.env.RATE_LIMIT_MAX || '3000', 10);
const MAX_MUTATION_REQ = parseInt(process.env.RATE_LIMIT_MUTATION_MAX || '300', 10);

const rateLimitMap = new Map();
const metrics = {
  totalRequests: 0,
  statusCodes: { '2xx': 0, '4xx': 0, '5xx': 0 },
  latencies: [],
  rpsHistory: [],
  startTime: Date.now(),
};

function recordLatency(ms) {
  metrics.latencies.push(ms);
  if (metrics.latencies.length > 1000) metrics.latencies.shift();
}

function percentile(sorted, p) {
  if (sorted.length === 0) return 0;
  const idx = Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length));
  return Number(sorted[idx].toFixed(3));
}

app.use((req, res, next) => {
  const start = process.hrtime();
  metrics.totalRequests++;
  const now = Date.now();
  metrics.rpsHistory.push(now);
  while (metrics.rpsHistory.length > 0 && metrics.rpsHistory[0] < now - 5000) {
    metrics.rpsHistory.shift();
  }

  if (req.path !== '/health' && req.path !== '/traffic/metrics') {
    const ip = req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '127.0.0.1';
    let rec = rateLimitMap.get(ip);
    if (!rec || now > rec.resetTime) {
      rec = { count: 1, resetTime: now + RATE_LIMIT_WINDOW_MS };
      rateLimitMap.set(ip, rec);
    } else {
      rec.count++;
    }
    const isMut = ['POST', 'PUT', 'DELETE', 'PATCH'].includes(req.method);
    const limit = isMut ? MAX_MUTATION_REQ : MAX_READ_REQ;
    res.setHeader('X-RateLimit-Limit', limit);
    res.setHeader('X-RateLimit-Remaining', Math.max(0, limit - rec.count));
    if (rec.count > limit) {
      metrics.statusCodes['4xx']++;
      return res.status(429).json({ error: 'Rate limit exceeded' });
    }
  }

  res.on('finish', () => {
    const diff = process.hrtime(start);
    recordLatency(diff[0] * 1000 + diff[1] / 1e6);
    if (res.statusCode >= 500) metrics.statusCodes['5xx']++;
    else if (res.statusCode >= 400) metrics.statusCodes['4xx']++;
    else metrics.statusCodes['2xx']++;
  });
  next();
});

app.get('/', (_req, res) => {
  res.json({ service: 'live-traffic-guard-service', status: 'healthy', port: PORT, version: '1.0.0' });
});

app.get('/health', (_req, res) => {
  res.json({ status: 'ok', uptime_seconds: Math.round((Date.now() - metrics.startTime) / 1000) });
});

app.get('/traffic/metrics', (_req, res) => {
  const sorted = [...metrics.latencies].sort((a, b) => a - b);
  res.json({
    total_requests: metrics.totalRequests,
    rps_5s_avg: Number((metrics.rpsHistory.length / 5).toFixed(2)),
    status_codes: metrics.statusCodes,
    latency_ms: {
      p50: percentile(sorted, 50),
      p95: percentile(sorted, 95),
      p99: percentile(sorted, 99),
    },
    cpu_cores: os.cpus().length,
  });
});

app.post('/traffic/simulate-check', (req, res) => {
  const { client_ip = '10.0.0.1', method = 'GET', request_count = 1 } = req.body || {};
  const limit = ['POST', 'PUT', 'DELETE', 'PATCH'].includes(method.toUpperCase()) ? MAX_MUTATION_REQ : MAX_READ_REQ;
  res.json({
    client_ip,
    method: method.toUpperCase(),
    limit_per_minute: limit,
    allowed: request_count <= limit,
  });
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`live-traffic-guard-service listening on port ${PORT}`);
});
