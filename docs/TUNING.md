# AURA Production Tuning Guide

## Hardware Profiles

### Small (4 CPU, 16GB RAM)
```yaml
# docker-compose.prod.yml adjustments
services:
  aura-backend:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 4G
    environment:
      GUNICORN_WORKERS: 2
      GUNICORN_THREADS: 4

  aura-worker:
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 2G
    command: celery -A src.app:celery_app worker --concurrency=2 -Q celery,heavy
```

### Medium (8 CPU, 32GB RAM) - Default
```yaml
services:
  aura-backend:
    deploy:
      resources:
        limits:
          cpus: '4'
          memory: 8G
    environment:
      GUNICORN_WORKERS: 4
      GUNICORN_THREADS: 8
```

### Large (16+ CPU, 64GB+ RAM)
```yaml
services:
  aura-backend:
    deploy:
      resources:
        limits:
          cpus: '8'
          memory: 16G
    environment:
      GUNICORN_WORKERS: 8
      GUNICORN_THREADS: 16

  ollama:
    deploy:
      resources:
        limits:
          cpus: '8'
          memory: 32G
```

---

## Key Tunables

### Gunicorn Workers
- Formula: `(2 × CPU_CORES) + 1`
- Each worker: ~500MB base memory
- With threads: multiply workers by 2-4x for concurrency

### Celery Workers
- Heavy queue (AI): 2-4 workers, 4-8 concurrency each
- Default queue: 2-4 workers
- Memory per worker: ~500MB

### PostgreSQL
```sql
-- Add to postgres init or run manually
ALTER SYSTEM SET max_connections = 200;
ALTER SYSTEM SET shared_buffers = '4GB';  -- 25% of RAM
ALTER SYSTEM SET effective_cache_size = '12GB';  -- 75% of RAM
ALTER SYSTEM SET work_mem = '16MB';
ALTER SYSTEM SET maintenance_work_mem = '512MB';
```

### Redis
```bash
# Redis memory limit (prevent OOM)
maxmemory 2gb
maxmemory-policy allkeys-lru
```

### Ollama
```yaml
# For faster AI responses
OLLAMA_NUM_PARALLEL=4
OLLAMA_MAX_LOADED_MODELS=2
```

---

## Performance Checklist

- [ ] Run `ANALYZE` on PostgreSQL after data loads
- [ ] Enable connection pooling (pgBouncer optional)
- [ ] Monitor slow query log (>200ms)
- [ ] Set up Prometheus + Grafana for metrics
- [ ] Configure log rotation (logrotate)
- [ ] Enable ChromaDB persistence
- [ ] Set appropriate `client_max_body_size`

---

## Health Monitoring

```bash
# Backend health
curl http://localhost:5000/health

# Worker status
celery -A src.app:celery_app inspect stats

# Database connections
psql -c "SELECT count(*) FROM pg_stat_activity;"

# Redis memory
redis-cli INFO memory
```