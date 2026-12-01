from sqlalchemy import text


async def test_database_connection(db_session):
    result = await db_session.execute(
        text("SELECT current_database()")
    )

    database_name = result.scalar_one()

    assert database_name == "nextext_test"
