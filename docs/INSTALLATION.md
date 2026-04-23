# 🚀 Guide d'installation Production — AutoCommerce V5

> Temps estimé : 30-45 minutes pour un serveur propre.

---

## Prérequis serveur

| Composant | Minimum | Recommandé |
|-----------|---------|-----------|
| CPU | 2 vCPUs | 4 vCPUs |
| RAM | 4 GB | 8 GB |
| Disque | 40 GB SSD | 100 GB SSD |
| OS | Ubuntu 22.04 LTS | Ubuntu 22.04 LTS |
| Docker | 24+ | 24+ |
| Docker Compose | 2.20+ | 2.20+ |

---

## 1. Préparation du serveur

```bash
# Mise à jour système
apt update && apt upgrade -y

# Docker
curl -fsSL https://get.docker.com | sh
usermod -aG docker $USER

# Docker Compose plugin
apt install -y docker-compose-plugin

# Vérification
docker --version
docker compose version
```

---

## 2. Clonage et configuration

```bash
# Clone du projet
git clone https://github.com/votre-org/autocommerce-v5.git /opt/autocommerce
cd /opt/autocommerce

# Copier et remplir le fichier d'environnement
cp .env.example .env
nano .env
```

### Variables obligatoires à remplir dans `.env`

```bash
# ── Base de données ──────────────────────────────────────────────────────────
DATABASE_URL=postgresql+asyncpg://postgres:VOTRE_MOT_DE_PASSE@db:5432/autocommerce
DB_PASSWORD=VOTRE_MOT_DE_PASSE_DB      # même mot de passe que ci-dessus

# ── Redis ────────────────────────────────────────────────────────────────────
REDIS_URL=redis://redis:6379/0

# ── Sécurité ─────────────────────────────────────────────────────────────────
# Générer : openssl rand -hex 32
JWT_SECRET_KEY=REMPLACER_PAR_32_CHARS_ALEATOIRES

# Générer : python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ENCRYPTION_KEY=REMPLACER_PAR_CLE_FERNET

# ── WhatsApp Meta API ────────────────────────────────────────────────────────
WHATSAPP_ACCESS_TOKEN=EAAxxxxxxx           # Token depuis Meta Business Suite
WHATSAPP_APP_SECRET=votre_app_secret       # Paramètres > App Secret
WHATSAPP_VERIFY_TOKEN=votre_token_custom   # Token que vous choisissez
WHATSAPP_PHONE_NUMBER_ID=123456789         # Phone Number ID dans Meta

# ── OpenAI ───────────────────────────────────────────────────────────────────
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxx

# ── Domaine ──────────────────────────────────────────────────────────────────
SERVER_DOMAIN=https://api.votre-domaine.com
CORS_ORIGINS=https://admin.votre-domaine.com

# ── Sentry (monitoring erreurs — optionnel mais recommandé) ──────────────────
SENTRY_DSN=https://xxx@sentry.io/xxx
```

### Génération des clés sécurisées

```bash
# JWT Secret
echo "JWT_SECRET_KEY=$(openssl rand -hex 32)"

# Fernet Key (chiffrement paiements)
python3 -c "from cryptography.fernet import Fernet; print('ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
```

---

## 3. Démarrage des services

```bash
cd /opt/autocommerce

# Build et démarrage
make build
make up

# Vérifier que tous les services sont up
docker compose ps
```

Résultat attendu :

```
NAME                    STATUS          PORTS
autocommerce-api-1      Up (healthy)    0.0.0.0:8000->8000/tcp
autocommerce-db-1       Up (healthy)    0.0.0.0:5432->5432/tcp
autocommerce-redis-1    Up (healthy)    0.0.0.0:6379->6379/tcp
autocommerce-worker_whatsapp-1  Up
autocommerce-worker_payments-1  Up
autocommerce-frontend-1 Up              0.0.0.0:3000->80/tcp
```

---

## 4. Migrations base de données

```bash
# Exécuter toutes les migrations (0001 → 0004)
make migrate

# Vérifier la version courante
docker compose exec api alembic current
```

Sortie attendue : `0004_sprint2_pgvector (head)`

### Installation pgvector (optionnel mais recommandé)

```bash
# Sur le container PostgreSQL
docker compose exec db bash
apt-get install -y postgresql-16-pgvector
exit

# Puis re-exécuter la migration
make migrate
```

---

## 5. Vérification santé

```bash
# Health simple
curl http://localhost:8000/health

# Health détaillé (DB + Redis + Celery)
curl http://localhost:8000/health/detailed | python3 -m json.tool
```

Résultat attendu :
```json
{
  "status": "ok",
  "components": {
    "database": {"status": "ok", "latency_ms": 1.2},
    "redis": {"status": "ok", "latency_ms": 0.8},
    "celery_queues": {"status": "ok", "depths": {"whatsapp": 0, "payments": 0}}
  }
}
```

---

## 6. Configuration WhatsApp Meta

### Enregistrer le webhook Meta

1. Aller sur [developers.facebook.com](https://developers.facebook.com)
2. Votre App → WhatsApp → Configuration
3. Callback URL : `https://api.votre-domaine.com/api/v1/whatsapp/webhook`
4. Verify Token : la valeur de `WHATSAPP_VERIFY_TOKEN` dans votre `.env`
5. Souscrire aux événements : `messages`

### Enregistrer le numéro WhatsApp Business

```bash
# Via l'API (après avoir créé votre premier compte via /api/v1/auth/register)
curl -X POST https://api.votre-domaine.com/api/v1/whatsapp/register-phone \
  -H "Authorization: Bearer VOTRE_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "phone_number_id": "VOTRE_PHONE_NUMBER_ID",
    "display_phone": "+21698XXXXXX"
  }'
```

---

## 7. Reverse proxy Nginx (production)

```nginx
# /etc/nginx/sites-available/autocommerce
server {
    listen 443 ssl;
    server_name api.votre-domaine.com;

    ssl_certificate /etc/letsencrypt/live/api.votre-domaine.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.votre-domaine.com/privkey.pem;

    # API Backend
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Body size limit (cohérent avec BodySizeLimitMiddleware)
        client_max_body_size 10M;

        # Timeouts
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }
}

server {
    listen 443 ssl;
    server_name admin.votre-domaine.com;

    # Frontend
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
    }
}
```

```bash
# SSL avec Let's Encrypt
certbot --nginx -d api.votre-domaine.com -d admin.votre-domaine.com

# Recharger Nginx
nginx -t && systemctl reload nginx
```

---

## 8. Monitoring (optionnel)

```bash
# Démarrer Prometheus + Grafana
make monitor

# Accès
# Prometheus : http://votre-ip:9090
# Grafana    : http://votre-ip:3001  (admin / changeme)
# Flower     : http://votre-ip:5555  (monitoring Celery)
```

---

## 9. Création du premier compte

```bash
curl -X POST https://api.votre-domaine.com/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@ma-boutique.com",
    "password": "MonMotDePasse123",
    "store_name": "Ma Boutique"
  }'
```

Réponse : `{"access_token": "eyJ...", "refresh_token": "eyJ...", "store_id": 1, "role": "admin"}`

Accéder à l'admin : `https://admin.votre-domaine.com`

---

## 10. Checklist post-installation

```bash
# Vérifier via l'API de onboarding
curl -H "Authorization: Bearer VOTRE_TOKEN" \
  https://api.votre-domaine.com/api/v1/billing/onboarding
```

```json
{
  "steps": {
    "store_configured": true,
    "whatsapp_connected": false,   ← À configurer
    "payment_configured": false,   ← À configurer
    "first_product_added": false,  ← À configurer
    "first_order_received": false
  },
  "ready_to_sell": false
}
```
