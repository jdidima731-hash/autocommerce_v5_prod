# 📡 Référence API — AutoCommerce V5

Base URL : `https://api.votre-domaine.com/api/v1`

Toutes les routes (sauf auth et webhooks) nécessitent : `Authorization: Bearer <access_token>`

---

## Authentification

### POST /auth/register
Créer une boutique + compte administrateur.

```json
// Request
{"email": "admin@shop.com", "password": "Pass123!", "store_name": "Ma Boutique"}

// Response 200
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "store_id": 1,
  "role": "admin"
}
```

### POST /auth/login
```json
// Request
{"email": "admin@shop.com", "password": "Pass123!"}
// Response : identique à /register
```
> Rate limit : 5 tentatives/minute par IP

### POST /auth/refresh
```json
// Request
{"refresh_token": "eyJ..."}
// Response
{"access_token": "eyJ...", "token_type": "bearer"}
```

### POST /auth/logout
```json
// Request
{"refresh_token": "eyJ..."}
// Response
{"status": "logged_out"}
```

---

## WhatsApp

### GET /whatsapp/webhook
Vérification Meta (appelé automatiquement lors de la configuration du webhook Meta).

### POST /whatsapp/webhook
Réception des messages WhatsApp (appelé automatiquement par Meta).

### POST /whatsapp/register-phone *(auth requis)*
Associer un `phone_number_id` Meta à la boutique courante.
```json
// Request
{"phone_number_id": "123456789", "display_phone": "+21698XXXXXX"}
// Response 201
{"phone_number_id": "123456789", "store_id": 1, "status": "registered"}
```

### GET /whatsapp/registered-phones *(auth requis)*
Lister les numéros enregistrés pour la boutique.

---

## Produits / Stock

### GET /stock/products
```
?q=nike&category=vetements&in_stock=true&page=1&limit=20
```

### POST /stock/products *(admin)*
```json
{
  "name": "Nike T-Shirt Noir L",
  "price": 39.900,
  "stock_qty": 50,
  "category": "vetements",
  "tags": ["nike", "t-shirt", "noir"],
  "description": "T-shirt Nike 100% coton"
}
```
Retourne 201 + génère l'embedding vectoriel en arrière-plan.

### PATCH /stock/products/{id} *(admin)*
Mise à jour partielle. Champs modifiables : `name`, `price`, `stock_qty`, `category`, `tags`, `description`, `image_url`, `is_active`.

### DELETE /stock/products/{id} *(admin)*
Soft delete (`is_active = false`).

### POST /stock/products/bulk-stock *(admin)*
```json
[{"product_id": 1, "stock_qty": 100}, {"product_id": 2, "stock_qty": 50}]
```

---

## Commandes

### GET /orders/
```
?status=confirmed&page=1&limit=20
```

### GET /orders/cursor *(pagination performante)*
```
?status=paid&before_id=500&limit=20
```
Retourne `next_cursor` pour la page suivante.

### GET /orders/export *(CSV)*
```
?status=paid&from_date=2025-01-01&to_date=2025-12-31
```
Retourne un fichier CSV en streaming.

### POST /orders/
```json
{
  "customer_phone": "21698XXXXXX",
  "items": [{"product_id": 1, "name": "T-shirt", "qty": 2, "unit_price": 39.9}],
  "delivery_address": "12 rue Habib Bourguiba, Tunis"
}
```

### PATCH /orders/{id}/status *(admin)*
```json
{"status": "shipped"}
```
Valeurs : `pending` | `confirmed` | `paid` | `shipped` | `delivered` | `cancelled`

---

## Paiements

### POST /payments/intent *(auth requis)*
```json
{"order_id": 42, "provider": "flouci"}
```
```json
// Response
{"order_id": 42, "amount": 79.800, "url": "https://flouci.com/pay/xxx", "provider": "flouci"}
```

### POST /payments/webhook/flouci *(public, signé)*
### POST /payments/webhook/clix *(public, IP whitelist)*
### POST /payments/webhook/tnpay *(public, token header)*

---

## Conversations

### GET /conversations/
```
?q=216&page=1&limit=20
```
Liste les clients avec état FSM courant.

### GET /conversations/{customer_id}/messages
Historique complet des messages + réponses IA.

### GET /conversations/{customer_id}/fsm-log
Trace des transitions d'état FSM.

---

## Paramètres boutique

### GET /settings/store
### PATCH /settings/store *(admin)*
```json
{
  "name": "Ma Boutique",
  "language": "fr",
  "ai_agent_prompt": "Toujours proposer la livraison express.",
  "conversation_timeout_min": 45,
  "post_payment_msg": "Merci ! Livraison sous 48h."
}
```

### POST /settings/whatsapp-credentials *(admin)*
```json
{"access_token": "EAAxxxxxx", "phone_number_id": "123456789"}
```

### GET /settings/payments
### POST /settings/payments *(admin)*
```json
{"provider": "flouci", "api_key": "xxx", "secret_key": "yyy", "sandbox": false}
```

### GET /settings/users
### POST /settings/users *(admin)*
```json
{"email": "collaborateur@shop.com", "password": "Pass123!", "role": "viewer"}
```

### GET /settings/audit-log *(admin)*
Dernières 50 actions d'administration avec IP et user_id.

---

## Billing / Quotas

### GET /billing/usage
Usage du mois courant vs limites du plan.

### GET /billing/onboarding
Checklist de mise en service avec `ready_to_sell: bool`.

---

## IA

### POST /ai/vision/upload
```
Content-Type: multipart/form-data
file: <image_file>   (max 5 MB)
```
```json
// Response
{
  "vision_analysis": {"type": "t-shirt", "color": "noir", "brand": "Nike", "confidence": 0.91},
  "stock_match": {"found": true, "name": "Nike T-Shirt Noir L", "price": 39.9, "stock": 48}
}
```

### POST /ai/vision/url
```json
{"image_url": "https://example.com/produit.jpg", "search_stock": true}
```

### POST /ai/search
```json
{"query": "chaussure blanche nike", "top_k": 5}
```

---

## Health

### GET /health
Liveness probe simple — `{"status": "ok"}`

### GET /health/detailed
Readiness probe — DB + Redis + Celery + OpenAI config

### GET /health/db
### GET /health/redis

---

## Codes d'erreur

| Code | Description |
|------|-------------|
| 400 | Paramètre invalide ou manquant |
| 401 | Token absent, expiré ou invalide |
| 403 | Rôle insuffisant (admin requis) |
| 404 | Ressource non trouvée |
| 409 | Conflit (email déjà utilisé, phone déjà enregistré) |
| 413 | Corps de requête trop volumineux |
| 422 | Validation Pydantic échouée |
| 429 | Rate limit dépassé |
| 500 | Erreur serveur interne |
| 503 | Service temporairement indisponible |
