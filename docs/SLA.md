# 📊 SLA — AutoCommerce V5

> Niveaux de service garantis par composant pour un déploiement production standard.

---

## Niveaux de service

### Disponibilité cible

| Composant | SLA | Downtime max/mois |
|-----------|-----|-------------------|
| API FastAPI | 99.5% | 3h 36min |
| Agent WhatsApp | 99.0% | 7h 18min |
| Traitement paiements | 99.9% | 43 min |
| Base de données | 99.9% | 43 min |
| Vision IA (dépend OpenAI) | 98.0% | 14h 24min |

### Temps de réponse cibles

| Opération | P50 | P95 | P99 |
|-----------|-----|-----|-----|
| Réponse API (hors IA) | < 50ms | < 200ms | < 500ms |
| Message WA → réponse agent | < 3s | < 8s | < 15s |
| Analyse image Vision IA | < 4s | < 10s | < 20s |
| Création commande | < 200ms | < 500ms | < 1s |
| Reconciliation paiement | < 5s | < 30s | < 60s |

---

## Niveaux de priorité incidents

| Priorité | Définition | Temps de réponse | Résolution cible |
|----------|------------|-----------------|-----------------|
| P0 — Critique | Service totalement indisponible | 15 minutes | 2 heures |
| P1 — Haute | Fonctionnalité majeure dégradée | 1 heure | 8 heures |
| P2 — Moyenne | Fonctionnalité mineure impactée | 4 heures | 48 heures |
| P3 — Basse | Amélioration / bug mineur | 24 heures | Prochain sprint |

---

## Exclusions de garantie

Les SLA ci-dessus **ne s'appliquent pas** dans les cas suivants :

- Panne des services tiers (OpenAI, Meta WhatsApp, Flouci, Clix, TnPay)
- Maintenance planifiée annoncée 48h à l'avance
- Attaques DDoS de grande ampleur
- Force majeure

### Dépendances externes et leurs SLAs propres

| Service | SLA officiel | Page statut |
|---------|-------------|-------------|
| OpenAI API | 99.9% | status.openai.com |
| Meta WhatsApp Cloud API | 99.9% | developers.facebook.com/status |
| Flouci | Non publié | — |
| Clix | Non publié | — |

---

## Fenêtres de maintenance

- **Maintenance planifiée** : dimanche 02:00-04:00 (heure de Tunis)
- **Mise en production** : uniquement après 18:00 en semaine ou le week-end
- **Migrations DB** : uniquement lors des fenêtres de maintenance ou avec `blue-green` deploy

---

## Métriques de suivi

Les métriques suivantes sont collectées en continu via Prometheus :

```
autocommerce_wa_messages_received_total     — Volume messages entrants
autocommerce_wa_messages_processed_total    — Taux de traitement
autocommerce_orders_created_total           — Commandes créées
autocommerce_orders_paid_total              — Commandes payées
autocommerce_ai_request_duration_seconds    — Latence IA
autocommerce_fsm_transitions_total          — Activité conversations
http_request_duration_seconds               — Latence API globale
```

Dashboards Grafana : `http://monitoring.votre-domaine.com:3001`

---

## Procédure de signalement

1. **Alertes automatiques** → Grafana alerte sur Slack `#incidents`
2. **Signalement manuel** → Slack `#support` avec template :

```
🚨 INCIDENT
Sévérité : P0/P1/P2/P3
Composant : API / DB / Redis / WA / IA / Paiement
Symptôme : [description]
Premier constat : [heure]
Actions en cours : [description]
```
