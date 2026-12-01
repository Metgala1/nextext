from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService


async def test_deactivate_user(db_session):
    # Arrange: create a user specifically for this test.
    user = await UserRepository.create(
        db_session,
        username="deactivation_test_user",
        phone_number="+237699999991",
        display_name="Deactivation Test",
    )

    # Act: deactivate the user.
    deactivated_user = await UserService.deactivate_user(
        db_session,
        user.id,
    )

    # Assert: the user is now inactive.
    assert deactivated_user.id == user.id
    assert deactivated_user.is_active is False