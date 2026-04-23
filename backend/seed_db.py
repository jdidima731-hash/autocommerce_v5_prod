import asyncio, os

os.environ['DATABASE_URL'] = 'sqlite+aiosqlite:///./autocommerce.db'
os.environ['JWT_SECRET_KEY'] = '0a6ab1b25f3b33e0914b5df090b0f4ea3cfe0efbeade8a27da259ed59cc44ee5'
os.environ['ENCRYPTION_KEY'] = 'h22ANyEcx3IiucbFxDytHTlGrlsKh_uHaWQEBaVXVPo='
os.environ['WHATSAPP_ACCESS_TOKEN'] = 'demo'
os.environ['WHATSAPP_APP_SECRET'] = 'demo'
os.environ['WHATSAPP_VERIFY_TOKEN'] = 'demo'
os.environ['WHATSAPP_PHONE_NUMBER_ID'] = '123'
os.environ['OPENAI_API_KEY'] = 'sk-demo'

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from models.database import User, Store
from passlib.context import CryptContext

pwd_ctx = CryptContext(schemes=['bcrypt'], deprecated='auto')

async def seed():
    engine = create_async_engine('sqlite+aiosqlite:///./autocommerce.db')
    Session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with Session() as session:
        # Create demo store
        store = Store(name='Demo Store', slug='demo-store', is_active=True, is_paid=True)
        session.add(store)
        await session.flush()
        # Create admin user
        admin = User(
            email='admin@demo.com',
            hashed_password=pwd_ctx.hash('Admin1234!'),
            role='admin',
            store_id=store.id,
            is_active=True
        )
        # Create super admin
        super_admin = User(
            email='superadmin@demo.com',
            hashed_password=pwd_ctx.hash('Super1234!'),
            role='super_admin',
            store_id=store.id,
            is_active=True
        )
        session.add_all([admin, super_admin])
        await session.commit()
        print(f'Seeded OK: store_id={store.id}')
        print('  admin@demo.com / Admin1234!')
        print('  superadmin@demo.com / Super1234!')

asyncio.run(seed())
