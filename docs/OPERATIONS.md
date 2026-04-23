# ⚙️ Guide Opérationnel — AutoCommerce V5

---

## Commandes quotidiennes

```bash
# Vérifier l'état global
make logs

# Santé détaillée
curl http://localhost:8000/health/detailed | python3 -m json.tool

# Taille des queues Celery
docker compose exec redis redis-cli LLEN whatsapp
docker compose exec redis redis-cli LLEN payments

# Commandes récentes
docker compose exec api python3 -c "
import asyncio
from models.database import AsyncSessionLocal, Order
from sqlalchemy import select
async def run():
    async with AsyncSessionLocal() as db:
        r = await db.execute(select(Order).order_by(Order.created_at.desc()).limit(5))
        for o in r.scalars(): print(f'#{o.id} {o.status} {o.total_amount}TND')
asyncio.run(run())
"
```

---

## Déploiement nouvelle version

```bash
cd /opt/autocommerce

# 1. Pull dernière version
git pull origin main

# 2. Build sans interruption
docker compose build api worker_whatsapp worker_payments

# 3. Migrer la DB
make migrate

# 4. Redémarrage rolling (workers d'abord, API ensuite)
docker compose up -d --no-deps worker_whatsapp
docker compose up -d --no-deps worker_payments
docker compose up -d --no-deps api

# 5. Vérifier
curl http://localhost:8000/health
```

---

## Rotation des secrets

```bash
# Rotation JWT + Fernet (sans downtime)
make rotate
```

Ce script :
1. Génère de nouvelles clés
2. Re-chiffre tous les `payment_config` en base avec la nouvelle clé Fernet
3. Met à jour le `.env`
4. Redémarre les services en rolling

---

## Backup et restauration

### Backup manuel immédiat

```bash
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
docker compose exec -T db pg_dump -U postgres autocommerce \
  | gzip > /tmp/autocommerce_${TIMESTAMP}.sql.gz
echo "Backup: /tmp/autocommerce_${TIMESTAMP}.sql.gz ($(du -sh /tmp/autocommerce_${TIMESTAMP}.sql.gz | cut -f1))"
```

### Restauration depuis backup

```bash
# Arrêter l'API
docker compose stop api worker_whatsapp worker_payments

# Restaurer
BACKUP_FILE=/tmp/autocommerce_YYYYMMDD_HHMMSS.sql.gz
docker compose exec -T db psql -U postgres -c "DROP DATABASE IF EXISTS autocommerce_new;"
docker compose exec -T db psql -U postgres -c "CREATE DATABASE autocommerce_new;"
zcat $BACKUP_FILE | docker compose exec -T db psql -U postgres autocommerce_new

# Basculer (modifier DATABASE_URL dans .env)
docker compose up -d
make migrate
```

---

## Gestion des DLQs (Dead Letter Queues)

```bash
# Voir les messages en DLQ
docker compose exec redis redis-cli LRANGE dlq:whatsapp.dlq 0 9
docker compose exec redis redis-cli LRANGE dlq:payments.dlq 0 9

# Compter
docker compose exec redis redis-cli LLEN dlq:whatsapp.dlq
docker compose exec redis redis-cli LLEN dlq:payments.dlq

# Vider une DLQ (après investigation)
docker compose exec redis redis-cli DEL dlq:whatsapp.dlq
```

---

## Surveillance quotas usage

```bash
# Voir l'usage d'une boutique (store_id=1)
curl -H "Authorization: Bearer TOKEN" \
  http://localhost:8000/api/v1/billing/usage
```

```json
{
  "plan": "free",
  "usage": {
    "monthly_messages": {"current": 45, "limit": 100, "percent": 45.0},
    "monthly_vision_calls": {"current": 8, "limit": 20, "percent": 40.0},
    "monthly_orders": {"current": 12, "limit": 30, "percent": 40.0}
  }
}
```

---

## Purge des logs anciens

```bash
# Logs Docker (gardés 7 jours par défaut)
# Configurer dans /etc/docker/daemon.json :
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "100m",
    "max-file": "3"
  }
}

# Purge manuelle
docker system prune -f --volumes
```

---

## Variables d'environnement importantes

| Variable | Description | Changement nécessite |
|----------|-------------|---------------------|
| `JWT_SECRET_KEY` | Signe les tokens JWT | Restart API (invalide toutes les sessions) |
| `ENCRYPTION_KEY` | Chiffre les clés paiement | Rotation avec script rotate_secrets.sh |
| `OPENAI_API_KEY` | Clé OpenAI | Restart workers |
| `WHATSAPP_ACCESS_TOKEN` | Token Meta global | Restart workers |
| `DATABASE_URL` | URL PostgreSQL | Restart tous les services |
| `REDIS_URL` | URL Redis | Restart tous les services |

---

## Commandes utiles Redis

```bash
# Connexion interactive Redis
docker compose exec redis redis-cli

# Voir toutes les clés (attention en prod avec millions de clés)
redis-cli KEYS "usage:1:*"

# Voir les locks actifs
redis-cli KEYS "lock:payment:*"

# Inspecter un lock
redis-cli TTL "lock:payment:flouci:evt_123"

# Stats Redis
redis-cli INFO memory | grep used_memory_human
redis-cli INFO keyspace
```

---

## Commandes utiles PostgreSQL

```bash
# Connexion interactive
docker compose exec db psql -U postgres autocommerce

# Top requêtes lentes
SELECT query, calls, mean_exec_time
FROM pg_stat_statements
ORDER BY mean_exec_time DESC
LIMIT 10;

# Taille des tables
SELECT schemaname, tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;

# Connexions actives
SELECT count(*) FROM pg_stat_activity WHERE state = 'active';
```
