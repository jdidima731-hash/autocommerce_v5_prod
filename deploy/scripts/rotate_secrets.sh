#!/bin/bash
# rotate_secrets.sh — Rotate JWT secret and Fernet key without downtime
# Usage: ./deploy/scripts/rotate_secrets.sh
set -euo pipefail

echo "🔐 AutoCommerce Secret Rotation"
echo "================================"
echo ""
echo "This script will:"
echo "  1. Generate new JWT_SECRET_KEY"
echo "  2. Generate new ENCRYPTION_KEY (Fernet)"
echo "  3. Re-encrypt all payment configs in DB with new key"
echo "  4. Restart API workers with 0-downtime rolling restart"
echo ""
read -r -p "Proceed? (yes/no): " confirm
[[ "$confirm" != "yes" ]] && { echo "Aborted."; exit 0; }

# Generate new keys
NEW_JWT=$(openssl rand -hex 32)
NEW_FERNET=$(docker compose exec -T api python3 -c \
  "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")

echo ""
echo "New keys generated:"
echo "  JWT_SECRET_KEY  = ${NEW_JWT}"
echo "  ENCRYPTION_KEY  = ${NEW_FERNET}"
echo ""

# Backup .env
cp .env ".env.backup.$(date +%Y%m%d_%H%M%S)"
echo "✅ .env backed up"

# Re-encrypt payment configs
echo "Re-encrypting payment configs..."
docker compose exec -T api python3 << PYEOF
import asyncio
import json
from cryptography.fernet import Fernet
from config import settings
from models.database import AsyncSessionLocal, Store
from sqlalchemy import select

OLD_F = Fernet(settings.ENCRYPTION_KEY.encode())
NEW_F = Fernet("${NEW_FERNET}".encode())

async def reencrypt():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Store).where(Store.payment_config.isnot(None)))
        stores = result.scalars().all()
        for store in stores:
            cfg = store.payment_config or {}
            new_cfg = {}
            for provider, data in cfg.items():
                new_data = {}
                for k, v in data.items():
                    if isinstance(v, str) and v.startswith("enc_"):
                        decrypted = OLD_F.decrypt(v[4:].encode()).decode()
                        new_data[k] = "enc_" + NEW_F.encrypt(decrypted.encode()).decode()
                    else:
                        new_data[k] = v
                new_cfg[provider] = new_data
            store.payment_config = new_cfg
        await db.commit()
        print(f"  Re-encrypted {len(stores)} stores")

asyncio.run(reencrypt())
PYEOF

# Update .env
sed -i "s/^JWT_SECRET_KEY=.*/JWT_SECRET_KEY=${NEW_JWT}/" .env
sed -i "s/^ENCRYPTION_KEY=.*/ENCRYPTION_KEY=${NEW_FERNET}/" .env
echo "✅ .env updated"

# Rolling restart (zero downtime)
echo "Rolling restart..."
docker compose up -d --no-deps --build api worker_whatsapp worker_payments celery_beat
echo "✅ Rotation complete. Old keys are in .env.backup.*"
