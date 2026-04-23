# 🛍️ AutoCommerce V5 — AI-Powered WhatsApp Commerce SaaS

> **Shopify + WhatsApp AI + Vision IA + Payments TN** — Production Ready

---

## 🚀 Démarrage rapide

### 1. Configuration
```bash
cp .env.example .env
# Remplir toutes les valeurs dans .env
```

**Générer les clés requises :**
```bash
# Fernet key (ENCRYPTION_KEY)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# JWT secret (JWT_SECRET_KEY)
openssl rand -hex 32
```

### 2. Lancer avec Docker
```bash
make build
make up
make migrate
```

L'API sera disponible sur `http://localhost:8000`
Le frontend sur `http://localhost:3000`
Flower (monitoring Celery) sur `http://localhost:5555`

### 3. Développement local (sans Docker)
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Dans un autre terminal — worker Celery
celery -A services.celery_app.celery_app worker --queues=whatsapp,payments,embeddings --loglevel=info
```

```bash
cd frontend
npm install
npm run dev
```

---

## 🏗️ Architecture

```
Client WhatsApp
     ↓
Message / Image
     ↓
Webhook FastAPI  ──── Signature HMAC vérifiée
     ↓
Celery Task (Redis queue)
     ↓
AI Agent (GPT-4o)
  ├── TEXT  → Intent → Stock lookup → Reply
  └── IMAGE → Vision Analysis → Embedding Search → Reply
     ↓
WhatsApp Reply
```

---

## 🤖 Module Vision IA (V5 Key Feature)

Quand un client envoie une image :

1. **Download** — téléchargement depuis WhatsApp Cloud API
2. **GPT-4o Vision** — analyse produit → JSON structuré :
   ```json
   {
     "type": "t-shirt",
     "color": "noir",
     "brand": "Nike",
     "confidence": 0.91,
     "keywords": ["t-shirt", "noir", "sport"]
   }
   ```
3. **Embedding Search** — cosine similarity sur le catalogue produit
4. **Reply** — agent WhatsApp répond avec le produit trouvé + boutons

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Créer boutique + compte admin |
| POST | `/api/v1/auth/login` | Login → JWT |
| GET | `/api/v1/whatsapp/webhook` | Vérification Meta |
| POST | `/api/v1/whatsapp/webhook` | Messages entrants |
| GET | `/api/v1/stock/products` | Liste produits |
| POST | `/api/v1/stock/products` | Créer produit |
| GET | `/api/v1/orders/` | Liste commandes |
| POST | `/api/v1/payments/intent` | Créer paiement |
| POST | `/api/v1/payments/webhook/flouci` | Webhook Flouci |
| POST | `/api/v1/ai/vision/upload` | Tester Vision IA |
| POST | `/api/v1/ai/search` | Recherche sémantique |

Docs interactives (dev mode) : `http://localhost:8000/docs`

---

## 💳 Paiements supportés

| Provider | Sandbox | Webhook Signature |
|----------|---------|-------------------|
| Flouci | ✅ | HMAC SHA-256 |
| Clix | ✅ | IP Whitelist |
| TnPay | ✅ | Token |
| Cash on Delivery | — | — |

---

## 🔐 Sécurité

- **JWT multi-tenant** — chaque boutique isolée par `store_id`
- **HMAC** — vérification webhook WhatsApp et Flouci
- **Fernet encryption** — clés API paiement chiffrées en DB
- **Redis distributed lock** — idempotence webhook paiement
- **Rate limiting** — 100 messages IA/heure par tenant
- **Prompt injection defense** — patterns dangereux bloqués

---

## 📁 Structure
```
autocommerce-v5/
├── backend/
│   ├── main.py                    # FastAPI entry point
│   ├── config.py                  # Pydantic settings
│   ├── api/v1/
│   │   ├── auth.py                # Login / Register
│   │   ├── whatsapp.py            # Webhook WhatsApp
│   │   ├── payments.py            # Webhooks paiement
│   │   ├── orders.py              # Gestion commandes
│   │   ├── stock.py               # Produits / catalogue
│   │   └── ai.py                  # Test Vision IA
│   ├── services/
│   │   ├── vision_analyzer.py     # 🔑 GPT-4o Vision pipeline
│   │   ├── embedding_search.py    # 🔑 Hybrid search cosine
│   │   ├── ai_agent.py            # 🔑 Agent vendeur WhatsApp
│   │   ├── tasks.py               # Celery tasks
│   │   ├── stock_service.py       # Circuit breaker + cache
│   │   ├── payment_factory.py     # Flouci/Clix/TnPay/Cash
│   │   ├── redis_lock.py          # Distributed lock
│   │   └── ai_guardrails.py       # Rate limit + injection
│   ├── models/database.py         # SQLAlchemy models
│   ├── middleware/tenant.py       # JWT tenant isolation
│   └── utils/
│       ├── whatsapp_client.py     # WA Cloud API client
│       └── image_parser.py        # Image resize/validate
├── frontend/
│   └── src/
│       ├── pages/Auth.jsx         # Login / Register
│       ├── pages/Dashboard.jsx    # Stats overview
│       ├── pages/Products.jsx     # Catalogue + Vision test
│       └── pages/Orders.jsx       # Gestion commandes
├── deploy/
│   ├── docker-compose.yml         # All services
│   └── init-db.sh                 # PostgreSQL extensions
└── Makefile                       # make up / migrate / logs
```
