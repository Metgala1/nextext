from app.repositories.user_repository import UserRepository


async def test_create_and_delete_user(db_session):
    user = await UserRepository.create(
        db_session,
        username="delete_test",
        phone_number="+237600000002",
        display_name="Temporary User",
    )

    assert user.id is not None
    assert user.username == "delete_test"

    await UserRepository.delete(db_session, user)

    deleted_user = await UserRepository.get_by_id(
        db_session,
        user.id,
    )

    assert deleted_user is None