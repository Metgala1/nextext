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
    
    
async def test_update_user_profile(db_session):
    user = await UserRepository.create(
        db_session,
        username="profile_user",
        phone_number="+237699999992",
        display_name="Original Name",
    )

    updated_user = await UserService.update_user(
        db_session,
        user.id,
        username="updated_profile_user",
        display_name="Updated Name",
    )

    assert updated_user.id == user.id
    assert updated_user.username == "updated_profile_user"
    assert updated_user.display_name == "Updated Name"


async def test_update_user_with_existing_username(db_session):
    user = await UserRepository.create(
        db_session,
        username="unchanged_username",
        phone_number="+237699999993",
        display_name="Original Name",
    )

    updated_user = await UserService.update_user(
        db_session,
        user.id,
        username="unchanged_username",
        display_name="New Name",
    )

    assert updated_user.username == "unchanged_username"
    assert updated_user.display_name == "New Name"


async def test_update_user_rejects_taken_username(db_session):
    from app.services.user_service import UsernameAlreadyTakenError

    user_one = await UserRepository.create(
        db_session,
        username="first_profile_user",
        phone_number="+237699999994",
    )

    await UserRepository.create(
        db_session,
        username="second_profile_user",
        phone_number="+237699999995",
    )

    try:
        await UserService.update_user(
            db_session,
            user_one.id,
            username="second_profile_user",
        )
    except UsernameAlreadyTakenError:
        pass
    else:
        raise AssertionError("Expected UsernameAlreadyTakenError")
