# AURA Alerting Rules

This file defines Prometheus alerting rules for AURA infrastructure.

## Deployment

Copy to Prometheus config directory or configure via `rule_files`:
```yaml
rule_files:
  - /etc/prometheus/aura_alerts.yml
```

## High-Level Alerts

```yaml
groups:
  - name: aura_high_level
    rules:
      # API availability below SLO
      - alert: APIServiceAvailabilityLow
        expr: |
          sum(rate(aura_http_requests_total{status=~"5.."}[5m])) 
          / sum(rate(aura_http_requests_total[5m])) > 0.01
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "API error rate above 1%"
          description: "API error rate is {{ $value | humanizePercentage }} (SLO: 0.1%)"

      # High latency
      - alert: APILatencyHigh
        expr: |
          histogram_quantile(0.95, rate(aura_request_duration_seconds_bucket[5m])) > 0.8
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "API p95 latency above 800ms"
          description: "p95 latency is {{ $value }}s (SLO: 0.5s)"
```

## Component Alerts

```yaml
  - name: aura_components
    rules:
      # Database unavailable
      - alert: DatabaseDown
        expr: aura_database_connected == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "PostgreSQL not reachable"
          description: "Database has been down for 2 minutes"

      # Redis unavailable  
      - alert: RedisDown
        expr: aura_redis_connected == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Redis not reachable"
          description: "Redis has been down for 1 minute"

      # Ollama (LLM) circuit breaker open
      - alert: OllamaCircuitBreakerOpen
        expr: aura_ollama_circuit_breaker_state == 2
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Ollama circuit breaker is open"
          description: "LLM service is failing — requests are being rejected"

      # Celery queue backlog
      - alert: CeleryQueueBacklog
        expr: |
          aura_celery_queue_length{queue="default"} > 100
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Celery queue backlog growing"
          description: "Queue 'default' has {{ $value }} pending tasks"
```

## Authentication Alerts

```yaml
  - name: aura_auth
    rules:
      # High login failure rate (possible attack)
      - alert: LoginFailureRateHigh
        expr: |
          sum(rate(aura_login_failures_total[5m])) 
          / sum(rate(aura_login_attempts_total[5m])) > 0.3
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Login failure rate above 30%"
          description: "May indicate brute force attack"

      # Token revocation DB load
      - alert: TokenRevocationQuerySlow
        expr: |
          rate(aura_db_query_duration_seconds_sum{name="revoked_tokens"}[5m])
          / rate(aura_db_query_duration_seconds_count{name="revoked_tokens"}[5m]) > 0.5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Token revocation query slow"
          description: "Avg query time {{ $value }}s — consider Redis cache"
```

## Error Budget Alerts

```yaml
  - name: aura_error_budget
    rules:
      # Error budget at 70%
      - alert: ErrorBudgetLow70
        expr: |
          (1 - (sum(rate(aura_http_requests_total{status=~"5.."}[30d])) 
          / sum(rate(aura_http_requests_total[30d])))) < 0.299
        labels:
          severity: warning
        annotations:
          summary: "Error budget at 70%"
          description: "30-day error budget below 70% — review incident trend"

      # Error budget at 90%
      - alert: ErrorBudgetLow90
        expr: |
          (1 - (sum(rate(aura_http_requests_total{status=~"5.."}[30d])) 
          / sum(rate(aura_http_requests_total[30d])))) < 0.099
        labels:
          severity: critical
        annotations:
          summary: "Error budget at 90%"
          description: "CRITICAL: 30-day error budget nearly exhausted"
```

## Recording Rules

```yaml
  - name: aura_recording
    rules:
      - record: aura:request_success_rate:5m
        expr: |
          sum(rate(aura_http_requests_total{status=~"2..|3.."}[5m])) 
          / sum(rate(aura_http_requests_total[5m]))

      - record: aura:request_error_rate:5m
        expr: |
          sum(rate(aura_http_requests_total{status="5.."}[5m])) 
          / sum(rate(aura_http_requests_total[5m]))

      - record: aura:latency_p95:5m
        expr: |
          histogram_quantile(0.95, rate(aura_request_duration_seconds_bucket[5m]))

      - record: aura:latency_p99:5m
        expr: |
          histogram_quantile(0.99, rate(aura_request_duration_seconds_bucket[5m]))
```