from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings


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

import pytest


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

async def test_database_connection(db_session):
    from sqlalchemy import text

    result = await db_session.execute(text("SELECT current_database()"))

    database_name = result.scalar_one()

    assert database_name == "nextext_test"