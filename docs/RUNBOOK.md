# 🚨 Runbook Incidents — AutoCommerce V5

> Ce document décrit les procédures de réponse aux incidents en production.
> Temps de réponse cible : P0 < 15 min, P1 < 1h, P2 < 4h

---

## Index des incidents

| ID | Incident | Sévérité |
|----|----------|----------|
| INC-01 | API inaccessible | P0 |
| INC-02 | Base de données down | P0 |
| INC-03 | Redis down | P0 |
| INC-04 | OpenAI down / timeout | P1 |
| INC-05 | WhatsApp / Meta API down | P1 |
| INC-06 | Workers Celery bloqués | P1 |
| INC-07 | Paiement échoué (webhook perdu) | P1 |
| INC-08 | Stock négatif détecté | P1 |
| INC-09 | Migration Alembic échouée | P2 |
| INC-10 | Taux erreur IA élevé | P2 |

---

## INC-01 — API inaccessible (P0)

**Symptôme** : Health check renvoie 5xx ou timeout. Clients ne reçoivent plus de réponses WA.

**Diagnostic**
```bash
# 1. État des containers
docker compose ps

# 2. Logs API (dernières 100 lignes)
docker compose logs api --tail=100

# 3. Utilisation ressources
docker stats --no-stream
```

**Causes fréquentes et fixes**

| Cause | Symptôme dans les logs | Fix |
|-------|------------------------|-----|
| OOM (Out of Memory) | `Killed` / `MemoryError` | `docker compose restart api` puis augmenter RAM |
| Port déjà utilisé | `address already in use` | `lsof -i :8000` puis `kill -9 PID` |
| Migration bloquante | `alembic.exc.LockError` | Voir INC-09 |
| Worker crash loop | `Restarting (1)` | `docker compose logs api --tail=50` |

**Résolution standard**
```bash
# Restart doux
docker compose restart api

# Si ça ne suffit pas — rebuild
docker compose up -d --build --no-deps api

# Vérification
curl http://localhost:8000/health
```

---

## INC-02 — Base de données down (P0)

**Symptôme** : `/health/db` renvoie `{"status": "error"}`. API log : `ConnectionRefusedError`.

**Diagnostic**
```bash
# État du container
docker compose ps db

# Logs PostgreSQL
docker compose logs db --tail=50

# Espace disque (cause fréquente)
df -h
du -sh /var/lib/docker/volumes/
```

**Fix — Restart simple**
```bash
docker compose restart db
sleep 10
curl http://localhost:8000/health/db
```

**Fix — Disque plein**
```bash
# Identifier les gros fichiers
du -sh /var/lib/docker/volumes/*

# Nettoyer les images Docker inutilisées
docker system prune -f

# Supprimer les anciens logs
truncate -s 0 /var/lib/docker/containers/*/*-json.log
```

**Fix — Corruption données**
```bash
# Restaurer depuis le dernier backup S3
aws s3 ls s3://VOTRE_BUCKET/db/ | tail -5
aws s3 cp s3://VOTRE_BUCKET/db/autocommerce_YYYYMMDD_HHMMSS.sql.gz /tmp/

# Restaurer
docker compose stop api worker_whatsapp worker_payments
docker compose exec -T db psql -U postgres -c "DROP DATABASE IF EXISTS autocommerce_restore;"
docker compose exec -T db psql -U postgres -c "CREATE DATABASE autocommerce_restore;"
zcat /tmp/autocommerce_*.sql.gz | docker compose exec -T db psql -U postgres autocommerce_restore

# Basculer sur la DB restaurée (modifier DATABASE_URL dans .env)
# Puis redémarrer
docker compose up -d
make migrate
```

---

## INC-03 — Redis down (P0)

**Symptôme** : `/health/redis` renvoie `{"status": "error"}`. Workers Celery ne démarrent plus. Rate limiting désactivé.

**Impact** :
- ❌ Messages WhatsApp en attente dans la queue → accumulés dans Celery broker
- ❌ Idempotency locks désactivés → risque de double paiement
- ❌ Rate limiting désactivé → API exposée aux abus
- ✅ API FastAPI continue de fonctionner (dégradé)

**Fix**
```bash
docker compose restart redis
sleep 5
curl http://localhost:8000/health/redis
```

**Si Redis perd ses données** (Redis volatile par défaut) :
- Les sessions ne sont PAS dans Redis (JWT stateless) → aucun impact sur les connexions
- Les locks paiement sont perdus → surveiller les webhooks dupliqués dans les logs
- Les counters de rate limit sont reset → comportement normal, les nouvelles limites s'appliquent

```bash
# Vérifier que Celery se reconnecte
docker compose logs worker_whatsapp --tail=20
```

---

## INC-04 — OpenAI down / timeout (P1)

**Symptôme** : Messages WA sans réponse. Logs : `OpenAI API error` ou `TimeoutError`.

**Vérification**
```bash
# Status OpenAI
curl https://status.openai.com/api/v2/status.json | python3 -m json.tool

# Logs des erreurs IA
docker compose logs worker_whatsapp --tail=50 | grep -i "openai\|timeout\|error"
```

**Comportement du système** :
- Les tasks Celery échouent → retry automatique (max 3 fois, backoff exponentiel)
- Après 3 échecs → tâche envoyée en DLQ (`dlq:whatsapp.dlq`)
- Les clients ne reçoivent pas de réponse pendant la panne

**Actions**
```bash
# 1. Surveiller les DLQs
docker compose exec redis redis-cli LLEN dlq:whatsapp.dlq

# 2. Quand OpenAI revient — rejouer les messages échoués
docker compose exec redis redis-cli LRANGE dlq:whatsapp.dlq 0 -1

# 3. Script de rejeu manuel
docker compose exec api python3 << 'EOF'
import asyncio, json, redis

r = redis.from_url("redis://redis:6379/0")
while True:
    item = r.lpop("dlq:whatsapp.dlq")
    if not item:
        break
    task_data = json.loads(item)
    print(f"Replaying: {task_data['task_id']} args={task_data['args'][:1]}")
    # Re-dispatch
    from services.tasks import process_whatsapp_message
    process_whatsapp_message.delay(*task_data["args"])
EOF
```

---

## INC-05 — WhatsApp / Meta API down (P1)

**Symptôme** : `WhatsApp API error 503` dans les logs. Clients n'arrivent plus à envoyer de messages.

**Vérification**
```bash
# Status Meta
curl https://www.metastatus.com/api/v2/status.json 2>/dev/null || \
  echo "Check https://developers.facebook.com/status/"

# Test direct
curl -X POST "https://graph.facebook.com/v19.0/PHONE_NUMBER_ID/messages" \
  -H "Authorization: Bearer VOTRE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"messaging_product":"whatsapp","to":"TEST_PHONE","type":"text","text":{"body":"test"}}'
```

**Impact** : Les réponses IA sont générées mais ne peuvent pas être envoyées → elles sont loguées dans `whatsapp_messages.ai_response` et resteront disponibles.

**Action** : Panne Meta → attendre le rétablissement. Rien à faire côté infrastructure.

---

## INC-06 — Workers Celery bloqués (P1)

**Symptôme** : Messages WA s'accumulent, pas de traitement. Flower montre workers `idle` mais queue croissante.

**Diagnostic**
```bash
# Taille des queues
docker compose exec redis redis-cli LLEN whatsapp
docker compose exec redis redis-cli LLEN payments

# Workers actifs
docker compose exec worker_whatsapp celery -A services.celery_app.celery_app inspect active

# Logs workers
docker compose logs worker_whatsapp --tail=50
```

**Fix — Restart workers**
```bash
docker compose restart worker_whatsapp worker_payments
sleep 10
docker compose logs worker_whatsapp --tail=20
```

**Fix — Worker bloqué sur une tâche infinie**
```bash
# Identifier la tâche bloquante
docker compose exec worker_whatsapp celery -A services.celery_app.celery_app inspect active

# Révoquer la tâche
docker compose exec worker_whatsapp celery -A services.celery_app.celery_app control revoke TASK_ID --terminate
```

---

## INC-07 — Paiement échoué / webhook perdu (P1)

**Symptôme** : Client a payé mais commande reste en `confirmed`. `payment_event_id` absent.

**Diagnostic**
```bash
# Chercher la commande
docker compose exec api python3 << 'EOF'
import asyncio
from models.database import AsyncSessionLocal, Order
from sqlalchemy import select

async def check():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Order)
            .where(Order.status == "confirmed")
            .order_by(Order.updated_at.desc())
            .limit(10)
        )
        for o in result.scalars():
            print(f"Order #{o.id} | {o.status} | provider={o.payment_provider} | txn={o.payment_transaction_id}")

asyncio.run(check())
EOF
```

**Fix — Forcer le statut manuellement (après vérification côté provider)**
```bash
curl -X PATCH https://api.votre-domaine.com/api/v1/orders/ORDER_ID/status \
  -H "Authorization: Bearer VOTRE_TOKEN_ADMIN" \
  -H "Content-Type: application/json" \
  -d '{"status": "paid"}'
```

**Prévention** : Les idempotency keys ont un TTL de 48h. Si Meta rejoue le webhook dans cette fenêtre, le paiement sera réconcilié automatiquement.

---

## INC-08 — Stock négatif détecté (P1)

**Symptôme** : `stock_qty < 0` dans la table products. Ne devrait jamais arriver avec le SELECT FOR UPDATE.

**Diagnostic**
```bash
docker compose exec db psql -U postgres autocommerce -c \
  "SELECT id, name, store_id, stock_qty, stock_reserved FROM products WHERE stock_qty < 0;"
```

**Fix**
```bash
# 1. Identifier les commandes qui ont causé le dépassement
docker compose exec db psql -U postgres autocommerce -c \
  "SELECT o.id, o.items, o.status FROM orders o WHERE o.status IN ('confirmed','paid') ORDER BY o.created_at DESC LIMIT 20;"

# 2. Corriger le stock (après vérification manuelle)
docker compose exec db psql -U postgres autocommerce -c \
  "UPDATE products SET stock_qty = 0 WHERE stock_qty < 0;"
```

---

## INC-09 — Migration Alembic échouée (P2)

**Symptôme** : `make migrate` échoue. API ne démarre pas.

**Diagnostic**
```bash
docker compose logs api --tail=30 | grep -i "alembic\|migration\|error"
docker compose exec api alembic current
docker compose exec api alembic history
```

**Fix — Rollback une migration**
```bash
make rollback
# ou directement :
docker compose exec api alembic downgrade -1
```

**Fix — Migration bloquée par lock PostgreSQL**
```bash
# Identifier les locks
docker compose exec db psql -U postgres autocommerce -c \
  "SELECT pid, query, state FROM pg_stat_activity WHERE wait_event_type = 'Lock';"

# Terminer le processus bloquant
docker compose exec db psql -U postgres autocommerce -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE wait_event_type = 'Lock';"

# Relancer la migration
make migrate
```

---

## INC-10 — Taux erreur IA élevé (P2)

**Symptôme** : Grafana montre `autocommerce_wa_messages_processed_total{status="error"}` en hausse.

**Diagnostic**
```bash
docker compose logs worker_whatsapp --tail=100 | grep -i "openai\|intent\|vision\|error"
```

**Causes fréquentes**

| Cause | Log | Fix |
|-------|-----|-----|
| Quota OpenAI dépassé | `429 Too Many Requests` | Vérifier quota sur platform.openai.com |
| Prompt injection bloqué | `Message non autorisé` | Normal — guardrails actifs |
| JSON parse error vision | `Vision JSON parse error` | Vérifier qualité des images envoyées |
| Token OpenAI expiré | `401 Unauthorized` | Renouveler `OPENAI_API_KEY` dans `.env` |

---

## Contacts escalade

| Niveau | Contact | Canal |
|--------|---------|-------|
| On-call L1 | Équipe ops | Slack #incidents |
| Escalade L2 | Lead technique | Téléphone |
| OpenAI support | support.openai.com | Ticket |
| Meta support | developers.facebook.com/support | Ticket |
| Flouci support | support@flouci.com | Email |
