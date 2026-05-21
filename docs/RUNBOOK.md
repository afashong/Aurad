# AURA Operations Runbook

## Common Tasks

### Restart Backend Service

```powershell
# Windows - IIS
iisreset

# Linux - Gunicorn
sudo systemctl restart aura-backend
```

### Restart Celery Workers

```powershell
# Kill existing workers
pkill -f "celery.*worker"

# Start workers
cd C:\AURA-UI\backend
celery -A src.celery_app worker --loglevel=info --concurrency=2
```

### View Application Logs

```powershell
# Windows - Event Viewer
# Application logs from Python/gunicorn

# Linux - systemd
journalctl -u aura-backend -f
```

### Database Health Check

```sql
-- Check connection count
SELECT count(*) FROM pg_stat_activity WHERE datname = 'aura_db';

-- Check slow queries (over 1s)
SELECT query, calls, mean_time 
FROM pg_stat_statements 
ORDER BY mean_time DESC 
LIMIT 10;
```

### Clear Redis Cache

```powershell
redis-cli FLUSHDB
```

### Check Celery Queue Status

```powershell
# List queues
celery -A src.celery_app inspect active

# List scheduled tasks
celery -A src.celery_app inspect scheduled

# Purge failed queue (use with caution)
celery -A src.celery_app purge
```

## Troubleshooting

### 502 Bad Gateway
- Check gunicorn is running: `tasklist | findstr gunicorn`
- Check port 5000 is not blocked

### 500 Internal Server Error
1. Check `/health` endpoint
2. Check PostgreSQL connection
3. Check Redis connection
4. Review application logs

### Celery Tasks Stuck
1. Check worker logs: `celery -A src.celery_app inspect active`
2. Restart workers: `pkill -f "celery.*worker"` then restart
3. Check Redis for queue backlog

### Ollama Not Responding
1. Check Ollama service: `curl http://localhost:11434/api/tags`
2. Check circuit breaker status via `/api/v1/system/infrastructure/ollama`
3. Restart Ollama service if needed

### JWT Token Expiry Issues
- Tokens expire after 1 hour
- Use refresh token endpoint `/api/v1/auth/refresh`
- Check system clock is synchronized

## Maintenance Tasks

### Run Database Migrations

```powershell
cd C:\AURA-UI\backend
flask db upgrade
```

### Backup Database

```powershell
pg_dump -U aura_user -h localhost aura_db > backup_$(date +%Y%m%d).sql
```

### Rotate Logs

```powershell
# Linux - logrotate (configure in /etc/logrotate.d/aura)
```

### Rebuild Search Index

```python
# Clear ChromaDB collections
from src.services.chroma_client import get_client
client = get_client()
client.delete_collection("findings")
client.delete_collection("chat_history")
```

## Performance Tuning

### Slow Queries
1. Enable query logging: `SQLALCHEMY_ECHO=true` in .env
2. Analyze slow queries with pg_stat_statements
3. Add indexes on frequently filtered columns

### High Memory Usage
1. Reduce Gunicorn workers: `workers = 2`
2. Reduce Celery concurrency: `CELERY_WORKER_CONCURRENCY=1`
3. Check for memory leaks in long-running processes

### Ollama Rate Limits
- Circuit breaker trips after 5 failures
- Auto-resets after 30 seconds in half-open state
- Monitor via `/api/v1/system/health`