
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.database import get_db
from app.main import app

test_engine = create_async_engine(
    settings.TEST_DATABASE_URL,
    pool_pre_ping=True,
    poolclass=NullPool,
)


TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture
async def db_session():
    async with test_engine.connect() as connection:
        transaction = await connection.begin()

        async with TestSessionLocal(
            bind=connection,
            join_transaction_mode="create_savepoint",
        ) as session:
            try:
                yield session
            finally:
                await session.close()
                await transaction.rollback()


@pytest.fixture
async def api_client(db_session):
    async def override_get_db():
        async with TestSessionLocal(
            bind=db_session.bind,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    try:
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


async def test_database_connection(db_session):
    result = await db_session.execute(
        text("SELECT current_database()")
    )

    database_name = result.scalar_one()

    assert database_name == "nextext_test"
