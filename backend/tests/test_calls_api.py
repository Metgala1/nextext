
from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import UUID

from sqlalchemy import select

from app.models.call import Call
from app.models.call_participant import CallParticipant
from app.schemas.call import IceServer
from app.services.turn_service import (
    TurnConfigurationError,
    TurnProviderError,
    TurnService,
)
from tests.helpers import (
    login_user,
    register_and_login,
    register_user,
)


async def create_direct_conversation(
    api_client,
    caller_phone: str,
    caller_username: str,
    recipient_phone: str,
    recipient_username: str,
):
    """Register two users and create their direct conversation."""

    caller = await register_and_login(
        api_client,
        caller_phone,
        caller_username,
    )

    recipient = await register_user(
        api_client,
        recipient_phone,
        recipient_username,
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": recipient_phone},
    )
    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": recipient["id"]},
    )
    assert conversation_response.status_code == 200

    return caller, recipient, conversation_response.json()

async def create_group_conversation(
    api_client,
    owner_phone: str,
    owner_username: str,
    member_phone: str,
    member_username: str,
):
    """Register users and create a group conversation."""

    owner = await register_and_login(
        api_client,
        owner_phone,
        owner_username,
    )

    member = await register_user(
        api_client,
        member_phone,
        member_username,
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": member_phone},
    )
    assert contact_response.status_code == 201

    group_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Active Call Test Group",
            "description": "Testing active group call discovery",
            "participant_ids": [member["id"]],
        },
    )

    assert group_response.status_code == 201, group_response.text

    return owner, member, group_response.json()


async def test_user_can_create_audio_call(
    api_client,
    db_session,
    monkeypatch,
):
    caller, recipient, conversation = await create_direct_conversation(
        api_client,
        "+237699300001",
        "call_audio_caller",
        "+237699300002",
        "call_audio_recipient",
    )

    # Keep this test focused on call creation, without requiring
    # an active WebSocket connection.
    from app.api.calls import manager

    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda user_id: False,
    )

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["conversation_id"] == conversation["id"]
    assert data["initiator_id"] == caller["id"]
    assert data["call_type"] == "audio"
    assert data["status"] == "ringing"
    assert data["started_at"] is None
    assert data["ended_at"] is None

    call = await db_session.get(Call, UUID(data["id"]))
    assert call is not None

    participants = (
        await db_session.scalars(
            select(CallParticipant).where(
                CallParticipant.call_id == call.id
            )
        )
    ).all()

    assert len(participants) == 2

    participant_statuses = {
        str(participant.user_id): participant.status
        for participant in participants
    }

    assert participant_statuses == {
        caller["id"]: "joined",
        recipient["id"]: "ringing",
    }


async def test_create_call_requires_authentication(api_client):
    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": (
                "00000000-0000-0000-0000-000000000001"
            ),
            "call_type": "audio",
        },
    )

    assert response.status_code == 401


async def test_create_call_rejects_nonexistent_conversation(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300003",
        "call_missing_owner",
    )

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": (
                "00000000-0000-0000-0000-000000000099"
            ),
            "call_type": "audio",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."


async def test_create_call_rejects_group_conversation(
    api_client,
):
    await register_and_login(
        api_client,
        "+237699300004",
        "call_group_alice",
    )

    bob = await register_user(
        api_client,
        "+237699300005",
        "call_group_bob",
    )

    charlie = await register_user(
        api_client,
        "+237699300006",
        "call_group_charlie",
    )

    for phone_number in (
        "+237699300005",
        "+237699300006",
    ):
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    group_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Call Test Group",
            "description": "Testing group call rejection",
            "participant_ids": [
                bob["id"],
                charlie["id"],
            ],
        },
    )

    assert group_response.status_code == 201, group_response.text

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": group_response.json()["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Calls are only available in direct conversations."
    )


async def test_create_call_rejects_blocked_participants(
    api_client,
):
    _, recipient, conversation = await create_direct_conversation(
        api_client,
        "+237699300007",
        "call_blocked_caller",
        "+237699300008",
        "call_blocked_recipient",
    )

    block_response = await api_client.post(
        "/api/v1/blocks",
        json={"blocked_user_id": recipient["id"]},
    )

    assert block_response.status_code == 201

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "This conversation is unavailable."
    )

async def test_create_call_rejects_busy_caller(api_client, monkeypatch):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, first_conversation = await create_direct_conversation(
        api_client,
        "+237699300011",
        "busy_caller",
        "+237699300012",
        "busy_recipient",
    )

    first_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": first_conversation["id"],
            "call_type": "audio",
        },
    )
    assert first_response.status_code == 201

    other = await register_user(
        api_client,
        "+237699300013",
        "busy_other",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300013"},
    )
    assert contact_response.status_code == 201

    conversation_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": other["id"]},
    )
    assert conversation_response.status_code == 200

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation_response.json()["id"],
            "call_type": "video",
        },
    )

    assert response.status_code == 409

async def test_create_call_rejects_busy_recipient(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    await register_user(
        api_client,
        "+237699300014",
        "busy_first_caller",
    )
    recipient = await register_user(
        api_client,
        "+237699300015",
        "busy_shared_recipient",
    )

    # Authenticate the first caller.
    await login_user(api_client, "+237699300014")

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300015"},
    )
    assert contact_response.status_code == 201

    first_conversation = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": recipient["id"]},
    )
    assert first_conversation.status_code == 200

    first_call = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": first_conversation.json()["id"],
            "call_type": "audio",
        },
    )
    assert first_call.status_code == 201

    # Authenticate a second caller who wants to call the same recipient.
    await register_and_login(
        api_client,
        "+237699300016",
        "busy_second_caller",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300015"},
    )
    assert contact_response.status_code == 201

    second_conversation = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": recipient["id"]},
    )
    assert second_conversation.status_code == 200

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": second_conversation.json()["id"],
            "call_type": "video",
        },
    )

    assert response.status_code == 409

async def test_create_call_rejects_ongoing_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300017",
        "ongoing_caller",
        "+237699300018",
        "ongoing_recipient",
    )

    first_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert first_response.status_code == 201

    call = await db_session.get(
        Call,
        UUID(first_response.json()["id"]),
    )
    assert call is not None

    call.status = "ongoing"
    await db_session.flush()

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "video",
        },
    )

    assert response.status_code == 409

async def test_create_call_allows_new_call_after_ended_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300019",
        "ended_caller",
        "+237699300020",
        "ended_recipient",
    )

    first_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert first_response.status_code == 201

    call = await db_session.get(
        Call,
        UUID(first_response.json()["id"]),
    )
    assert call is not None

    call.status = "ended"
    await db_session.flush()

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 201, response.text

async def test_create_call_allows_new_call_after_rejected_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300021",
        "rejected_caller",
        "+237699300022",
        "rejected_recipient",
    )

    first_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert first_response.status_code == 201

    call = await db_session.get(
        Call,
        UUID(first_response.json()["id"]),
    )
    assert call is not None

    call.status = "rejected"
    await db_session.flush()

    response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "video",
        },
    )

    assert response.status_code == 201, response.text

async def test_recipient_can_accept_ringing_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300021",
        "accept_caller",
        "+237699300022",
        "accept_recipient",
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201

    call_id = create_response.json()["id"]

    await login_user(api_client, "+237699300022")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/accept",
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ongoing"
    assert response.json()["started_at"] is not None

    call = await db_session.get(Call, UUID(call_id))
    assert call.status == "ongoing"

    participants = (
        await db_session.scalars(
            select(CallParticipant).where(
                CallParticipant.call_id == call.id
            )
        )
    ).all()

    assert len(participants) == 2
    assert all(participant.status == "joined" for participant in participants)
    assert all(participant.joined_at is not None for participant in participants)


async def test_recipient_can_reject_ringing_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    caller, recipient, conversation = await create_direct_conversation(
        api_client,
        "+237699300023",
        "reject_caller",
        "+237699300024",
        "reject_recipient",
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "video",
        },
    )
    assert create_response.status_code == 201

    call_id = create_response.json()["id"]

    await login_user(api_client, "+237699300024")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/reject",
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"
    assert response.json()["ended_at"] is None

    call = await db_session.get(Call, UUID(call_id))

    participants = (
        await db_session.scalars(
            select(CallParticipant).where(
                CallParticipant.call_id == call.id
            )
        )
    ).all()

    statuses = {
        str(participant.user_id): participant.status
        for participant in participants
    }

    assert statuses == {
        caller["id"]: "left",
        recipient["id"]: "declined",
    }


async def test_caller_can_cancel_ringing_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    caller, recipient, conversation = await create_direct_conversation(
        api_client,
        "+237699300025",
        "cancel_caller",
        "+237699300026",
        "cancel_recipient",
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201

    call_id = create_response.json()["id"]

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/cancel",
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"
    assert response.json()["ended_at"] is None

    call = await db_session.get(Call, UUID(call_id))

    participants = (
        await db_session.scalars(
            select(CallParticipant).where(
                CallParticipant.call_id == call.id
            )
        )
    ).all()

    statuses = {
        str(participant.user_id): participant.status
        for participant in participants
    }

    assert statuses == {
        caller["id"]: "left",
        recipient["id"]: "ringing",
    }


async def test_participant_can_end_ongoing_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300027",
        "end_caller",
        "+237699300028",
        "end_recipient",
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201

    call_id = create_response.json()["id"]

    await login_user(api_client, "+237699300028")

    accept_response = await api_client.post(
        f"/api/v1/calls/{call_id}/accept",
    )
    assert accept_response.status_code == 200

    await login_user(api_client, "+237699300027")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/end",
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ended"
    assert response.json()["ended_at"] is not None

    call = await db_session.get(Call, UUID(call_id))

    participants = (
        await db_session.scalars(
            select(CallParticipant).where(
                CallParticipant.call_id == call.id
            )
        )
    ).all()

    assert all(participant.status == "left" for participant in participants)
    assert all(participant.left_at is not None for participant in participants)


async def test_nonparticipant_cannot_accept_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300029",
        "outsider_caller",
        "+237699300030",
        "outsider_recipient",
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201

    call_id = create_response.json()["id"]

    await register_and_login(
        api_client,
        "+237699300031",
        "call_outsider",
    )

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/accept",
    )

    assert response.status_code == 404

    call = await db_session.get(Call, UUID(call_id))
    assert call.status == "ringing"

async def prepare_call_notification_test(
    api_client,
    monkeypatch,
    caller_phone: str,
    caller_username: str,
    recipient_phone: str,
    recipient_username: str,
):
    from app.api.calls import manager

    send_mock = AsyncMock(return_value=True)

    monkeypatch.setattr(
        manager,
        "is_connected",
        lambda user_id: True,
    )
    monkeypatch.setattr(
        manager,
        "send_personal_message",
        send_mock,
    )

    caller, recipient, conversation = await create_direct_conversation(
        api_client,
        caller_phone,
        caller_username,
        recipient_phone,
        recipient_username,
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201, create_response.text

    return caller, recipient, create_response.json(), send_mock


async def test_call_creation_notifies_recipient(
    api_client,
    monkeypatch,
):
    _, recipient, call, send_mock = await prepare_call_notification_test(
        api_client,
        monkeypatch,
        "+237699300101",
        "notify_create_caller",
        "+237699300102",
        "notify_create_recipient",
    )

    send_mock.assert_awaited_once()

    kwargs = send_mock.await_args.kwargs

    assert kwargs["user_id"] == UUID(recipient["id"])
    assert kwargs["message"]["event"] == "call.incoming"
    assert kwargs["message"]["call"]["id"] == call["id"]


async def test_accepting_call_notifies_caller(
    api_client,
    monkeypatch,
):
    caller, _, call, send_mock = await prepare_call_notification_test(
        api_client,
        monkeypatch,
        "+237699300103",
        "notify_accept_caller",
        "+237699300104",
        "notify_accept_recipient",
    )

    send_mock.reset_mock()

    await login_user(api_client, "+237699300104")

    response = await api_client.post(
        f"/api/v1/calls/{call['id']}/accept",
    )

    assert response.status_code == 200, response.text
    send_mock.assert_awaited_once()

    kwargs = send_mock.await_args.kwargs

    assert kwargs["user_id"] == UUID(caller["id"])
    assert kwargs["message"]["event"] == "call.accepted"
    assert kwargs["message"]["call"]["status"] == "ongoing"


async def test_rejecting_call_notifies_caller(
    api_client,
    monkeypatch,
):
    caller, _, call, send_mock = await prepare_call_notification_test(
        api_client,
        monkeypatch,
        "+237699300105",
        "notify_reject_caller",
        "+237699300106",
        "notify_reject_recipient",
    )

    send_mock.reset_mock()

    await login_user(api_client, "+237699300106")

    response = await api_client.post(
        f"/api/v1/calls/{call['id']}/reject",
    )

    assert response.status_code == 200, response.text
    send_mock.assert_awaited_once()

    kwargs = send_mock.await_args.kwargs

    assert kwargs["user_id"] == UUID(caller["id"])
    assert kwargs["message"]["event"] == "call.rejected"
    assert kwargs["message"]["call"]["status"] == "rejected"


async def test_cancelling_call_notifies_recipient(
    api_client,
    monkeypatch,
):
    _, recipient, call, send_mock = await prepare_call_notification_test(
        api_client,
        monkeypatch,
        "+237699300107",
        "notify_cancel_caller",
        "+237699300108",
        "notify_cancel_recipient",
    )

    send_mock.reset_mock()

    response = await api_client.post(
        f"/api/v1/calls/{call['id']}/cancel",
    )

    assert response.status_code == 200, response.text
    send_mock.assert_awaited_once()

    kwargs = send_mock.await_args.kwargs

    assert kwargs["user_id"] == UUID(recipient["id"])
    assert kwargs["message"]["event"] == "call.cancelled"
    assert kwargs["message"]["call"]["status"] == "cancelled"


async def test_ending_call_notifies_other_participant(
    api_client,
    monkeypatch,
):
    caller, recipient, call, send_mock = await prepare_call_notification_test(
        api_client,
        monkeypatch,
        "+237699300109",
        "notify_end_caller",
        "+237699300110",
        "notify_end_recipient",
    )

    await login_user(api_client, "+237699300110")

    accept_response = await api_client.post(
        f"/api/v1/calls/{call['id']}/accept",
    )
    assert accept_response.status_code == 200

    send_mock.reset_mock()

    await login_user(api_client, "+237699300109")

    response = await api_client.post(
        f"/api/v1/calls/{call['id']}/end",
    )

    assert response.status_code == 200, response.text
    send_mock.assert_awaited_once()

    kwargs = send_mock.await_args.kwargs

    assert kwargs["user_id"] == UUID(recipient["id"])
    assert kwargs["message"]["event"] == "call.ended"
    assert kwargs["message"]["call"]["status"] == "ended"


async def test_get_ice_servers_returns_configuration(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699300101",
        "turn_success_user",
    )

    expected = [
        IceServer(
            urls="turn:relay.example.com:443",
            username="temporary-user",
            credential="temporary-password",
        )
    ]

    monkeypatch.setattr(
        TurnService,
        "get_ice_servers",
        AsyncMock(return_value=expected),
    )

    response = await api_client.get(
        "/api/v1/calls/ice-servers"
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "urls": "turn:relay.example.com:443",
            "username": "temporary-user",
            "credential": "temporary-password",
        }
    ]


async def test_get_ice_servers_requires_authentication(api_client):
    response = await api_client.get(
        "/api/v1/calls/ice-servers"
    )

    assert response.status_code == 401


async def test_get_ice_servers_returns_503_when_not_configured(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699300102",
        "turn_unconfigured_user",
    )

    monkeypatch.setattr(
        TurnService,
        "get_ice_servers",
        AsyncMock(
            side_effect=TurnConfigurationError(
                "TURN provider is not configured."
            )
        ),
    )

    response = await api_client.get(
        "/api/v1/calls/ice-servers"
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "TURN service is not configured."
    )


async def test_get_ice_servers_returns_502_on_provider_failure(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699300103",
        "turn_provider_failure_user",
    )

    monkeypatch.setattr(
        TurnService,
        "get_ice_servers",
        AsyncMock(
            side_effect=TurnProviderError(
                "Unable to retrieve TURN credentials."
            )
        ),
    )

    response = await api_client.get(
        "/api/v1/calls/ice-servers"
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Unable to retrieve call connection configuration."
    )


async def test_get_ice_servers_returns_502_for_invalid_provider_data(
    api_client,
    monkeypatch,
):
    await register_and_login(
        api_client,
        "+237699300104",
        "turn_invalid_response_user",
    )

    # TurnService validates Metered's response and raises this
    # exception when its ICE server data is malformed.
    monkeypatch.setattr(
        TurnService,
        "get_ice_servers",
        AsyncMock(
            side_effect=TurnProviderError(
                "Metered returned invalid ICE servers."
            )
        ),
    )

    response = await api_client.get(
        "/api/v1/calls/ice-servers"
    )

    assert response.status_code == 502


async def test_user_can_retrieve_call_history(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    caller, recipient, conversation = await create_direct_conversation(
        api_client,
        "+237699300101",
        "history_caller",
        "+237699300102",
        "history_recipient",
    )

    create_response = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201

    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["total"] == 1
    assert data["limit"] == 20
    assert data["offset"] == 0
    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["id"] == create_response.json()["id"]
    assert item["conversation_id"] == conversation["id"]
    assert item["call_type"] == "audio"
    assert item["status"] == "ringing"
    assert item["direction"] == "outgoing"
    assert item["participant_status"] == "joined"
    assert item["other_participant"]["id"] == recipient["id"]
    assert item["other_participant"]["username"] == recipient["username"]
    assert "phone_number" not in item["other_participant"]


async def test_call_history_requires_authentication(api_client):
    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 401


async def test_call_history_only_contains_user_participating_calls(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, first_conversation = await create_direct_conversation(
        api_client,
        "+237699300103",
        "history_owner",
        "+237699300104",
        "history_contact",
    )

    first_call = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": first_conversation["id"],
            "call_type": "audio",
        },
    )
    assert first_call.status_code == 201

    # Create a separate call between two other users.
    await register_and_login(
        api_client,
        "+237699300105",
        "history_other_caller",
    )

    other = await register_user(
        api_client,
        "+237699300106",
        "history_other_recipient",
    )

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699300106"},
    )
    assert contact_response.status_code == 201

    other_conversation = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": other["id"]},
    )
    assert other_conversation.status_code == 200

    second_call = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": other_conversation.json()["id"],
            "call_type": "video",
        },
    )
    assert second_call.status_code == 201

    # Return to the first user.
    await login_user(api_client, "+237699300103")

    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 200
    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == first_call.json()["id"]


async def test_call_history_pagination(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699300107",
        "history_page_caller",
        "+237699300108",
        "history_page_recipient",
    )

    call_ids = []

    for call_type in ("audio", "video", "audio"):
        response = await api_client.post(
            "/api/v1/calls",
            json={
                "conversation_id": conversation["id"],
                "call_type": call_type,
            },
        )
        assert response.status_code == 201, response.text

        call_ids.append(response.json()["id"])

        call = await db_session.get(
            Call,
            UUID(response.json()["id"]),
        )
        call.status = "ended"
        await db_session.flush()

    first_page = await api_client.get(
        "/api/v1/calls",
        params={"limit": 2, "offset": 0},
    )

    second_page = await api_client.get(
        "/api/v1/calls",
        params={"limit": 2, "offset": 2},
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    first_data = first_page.json()
    second_data = second_page.json()

    assert first_data["total"] == 3
    assert first_data["limit"] == 2
    assert first_data["offset"] == 0
    assert len(first_data["items"]) == 2

    assert second_data["total"] == 3
    assert second_data["limit"] == 2
    assert second_data["offset"] == 2
    assert len(second_data["items"]) == 1

    first_ids = {
        item["id"] for item in first_data["items"]
    }
    second_ids = {
        item["id"] for item in second_data["items"]
    }

    assert first_ids.isdisjoint(second_ids)
    assert first_ids | second_ids == set(call_ids)


async def test_call_history_identifies_incoming_and_outgoing_calls(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    caller, recipient, conversation = await create_direct_conversation(
        api_client,
        "+237699300109",
        "history_direction_caller",
        "+237699300110",
        "history_direction_recipient",
    )

    outgoing = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert outgoing.status_code == 201

    await login_user(api_client, "+237699300110")

    incoming = await api_client.get("/api/v1/calls")

    assert incoming.status_code == 200

    incoming_item = incoming.json()["items"][0]

    assert incoming_item["direction"] == "incoming"
    assert incoming_item["participant_status"] == "ringing"
    assert incoming_item["other_participant"]["id"] == caller["id"]

    await login_user(api_client, "+237699300109")

    outgoing_history = await api_client.get("/api/v1/calls")

    assert outgoing_history.status_code == 200

    outgoing_item = outgoing_history.json()["items"][0]

    assert outgoing_item["direction"] == "outgoing"
    assert outgoing_item["participant_status"] == "joined"
    assert outgoing_item["other_participant"]["id"] == recipient["id"]
    


async def test_group_call_history_returns_group_details(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, conversation = await create_group_conversation(
        api_client,
        "+237699300201",
        "group_history_owner",
        "+237699300202",
        "group_history_member",
    )

    create_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201, create_response.text

    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 200, response.text

    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["id"] == create_response.json()["call"]["id"]
    assert item["conversation_id"] == conversation["id"]
    assert item["conversation_type"] == "group"
    assert item["conversation_title"] == conversation["title"]
    assert item["direction"] is None
    assert item["participant_status"] == "joined"
    assert item["other_participant"] is None

    assert len(item["other_participants"]) == 1
    assert item["other_participants"][0]["id"] == member["id"]
    assert item["other_participants"][0]["username"] == member["username"]
    assert item["other_participants"][0]["participant_status"] == "ringing"


async def test_group_call_invited_member_can_retrieve_history(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, member, conversation = await create_group_conversation(
        api_client,
        "+237699300203",
        "group_history_inviter",
        "+237699300204",
        "group_history_invited",
    )

    create_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "video",
        },
    )
    assert create_response.status_code == 201, create_response.text

    await login_user(api_client, "+237699300204")

    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 200, response.text

    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["id"] == create_response.json()["call"]["id"]
    assert item["conversation_type"] == "group"
    assert item["direction"] is None
    assert item["participant_status"] == "ringing"
    assert item["other_participant"] is None

    assert len(item["other_participants"]) == 1
    assert item["other_participants"][0]["username"] == "group_history_inviter"
    assert item["other_participants"][0]["participant_status"] == "joined"


async def test_group_call_history_includes_all_other_participants_once(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner = await register_and_login(
        api_client,
        "+237699300205",
        "group_history_multi_owner",
    )

    first_member = await register_user(
        api_client,
        "+237699300206",
        "group_history_multi_first",
    )

    second_member = await register_user(
        api_client,
        "+237699300207",
        "group_history_multi_second",
    )

    for phone_number in ("+237699300206", "+237699300207"):
        contact_response = await api_client.post(
            "/api/v1/contacts",
            json={"phone_number": phone_number},
        )
        assert contact_response.status_code == 201

    group_response = await api_client.post(
        "/api/v1/conversations/group",
        json={
            "title": "Multi Participant History",
            "description": "Testing group call history participants",
            "participant_ids": [
                first_member["id"],
                second_member["id"],
            ],
        },
    )
    assert group_response.status_code == 201, group_response.text

    conversation = group_response.json()

    create_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201, create_response.text

    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["id"] == create_response.json()["call"]["id"]
    assert len(item["other_participants"]) == 2

    participant_ids = {
        participant["id"]
        for participant in item["other_participants"]
    }

    assert participant_ids == {
        first_member["id"],
        second_member["id"],
    }

    assert all(
        participant["participant_status"] == "ringing"
        for participant in item["other_participants"]
    )


async def test_group_call_history_reflects_participant_status_changes(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, member, conversation = await create_group_conversation(
        api_client,
        "+237699300208",
        "group_history_status_owner",
        "+237699300209",
        "group_history_status_member",
    )

    create_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )
    assert create_response.status_code == 201, create_response.text

    call_id = create_response.json()["call"]["id"]

    await login_user(api_client, "+237699300209")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200, join_response.text

    leave_response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )
    assert leave_response.status_code == 200, leave_response.text

    await login_user(api_client, "+237699300208")

    response = await api_client.get("/api/v1/calls")

    assert response.status_code == 200, response.text

    item = response.json()["items"][0]

    assert item["id"] == call_id
    assert len(item["other_participants"]) == 1
    assert item["other_participants"][0]["id"] == member["id"]
    assert item["other_participants"][0]["participant_status"] == "left"


async def test_group_call_history_pagination_counts_each_call_once(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_group_conversation(
        api_client,
        "+237699300210",
        "group_history_page_owner",
        "+237699300211",
        "group_history_page_member",
    )

    call_ids = []

    for call_type in ("audio", "video", "audio"):
        response = await api_client.post(
            "/api/v1/calls/group",
            json={
                "conversation_id": conversation["id"],
                "call_type": call_type,
            },
        )
        assert response.status_code == 201, response.text

        call_id = response.json()["call"]["id"]
        call_ids.append(call_id)

        call = await db_session.get(Call, UUID(call_id))
        call.status = "ended"
        await db_session.flush()

    first_page = await api_client.get(
        "/api/v1/calls",
        params={"limit": 2, "offset": 0},
    )

    second_page = await api_client.get(
        "/api/v1/calls",
        params={"limit": 2, "offset": 2},
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    first_data = first_page.json()
    second_data = second_page.json()

    assert first_data["total"] == 3
    assert second_data["total"] == 3

    assert len(first_data["items"]) == 2
    assert len(second_data["items"]) == 1

    first_ids = {item["id"] for item in first_data["items"]}
    second_ids = {item["id"] for item in second_data["items"]}

    assert first_ids.isdisjoint(second_ids)
    assert first_ids | second_ids == set(call_ids)



async def test_active_group_call_endpoint_returns_ongoing_call(
    api_client,
    db_session,
):
    from datetime import UTC, datetime

    owner, _, conversation = await create_group_conversation(
        api_client,
        "+237699301001",
        "active_group_owner",
        "+237699301002",
        "active_group_member",
    )

    call = Call(
        conversation_id=UUID(conversation["id"]),
        initiator_id=UUID(owner["id"]),
        call_type="audio",
        status="ongoing",
        started_at=datetime.now(UTC),
    )

    db_session.add(call)
    await db_session.flush()

    response = await api_client.get(
        "/api/v1/calls/group/active",
        params={"conversation_id": conversation["id"]},
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["id"] == str(call.id)
    assert data["conversation_id"] == conversation["id"]
    assert data["status"] == "ongoing"
    assert data["call_type"] == "audio"


async def test_active_group_call_endpoint_returns_null_without_active_call(
    api_client,
):
    _, _, conversation = await create_group_conversation(
        api_client,
        "+237699301003",
        "no_active_owner",
        "+237699301004",
        "no_active_member",
    )

    response = await api_client.get(
        "/api/v1/calls/group/active",
        params={"conversation_id": conversation["id"]},
    )

    assert response.status_code == 200
    assert response.json() is None


async def test_active_group_call_endpoint_rejects_non_member(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_group_conversation(
        api_client,
        "+237699301005",
        "private_group_owner",
        "+237699301006",
        "private_group_member",
    )

    await register_and_login(
        api_client,
        "+237699301007",
        "active_call_outsider",
    )

    response = await api_client.get(
        "/api/v1/calls/group/active",
        params={"conversation_id": conversation["id"]},
    )

    assert response.status_code == 404


async def test_active_group_call_endpoint_rejects_direct_conversation(
    api_client,
):
    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699301008",
        "direct_active_owner",
        "+237699301009",
        "direct_active_member",
    )

    response = await api_client.get(
        "/api/v1/calls/group/active",
        params={"conversation_id": conversation["id"]},
    )

    assert response.status_code == 403


async def test_active_group_call_endpoint_requires_authentication(
    api_client,
):
    response = await api_client.get(
        "/api/v1/calls/group/active",
        params={
            "conversation_id": (
                "00000000-0000-0000-0000-000000000001"
            )
        },
    )

    assert response.status_code == 401



async def test_user_can_create_group_call(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, conversation = await create_group_conversation(
        api_client,
        "+237699302001",
        "group_call_owner",
        "+237699302002",
        "group_call_member",
    )

    response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 201, response.text

    data = response.json()
    call_data = data["call"]

    assert call_data["conversation_id"] == conversation["id"]
    assert call_data["initiator_id"] == owner["id"]
    assert call_data["call_type"] == "audio"
    assert call_data["status"] == "ongoing"
    assert data["unavailable_user_ids"] == []

    call = await db_session.get(Call, UUID(call_data["id"]))
    assert call is not None

    participants = (
        await db_session.scalars(
            select(CallParticipant).where(
                CallParticipant.call_id == call.id
            )
        )
    ).all()

    participant_statuses = {
        str(item.user_id): item.status
        for item in participants
    }

    assert participant_statuses == {
        owner["id"]: "joined",
        member["id"]: "ringing",
    }


async def test_group_call_creation_rejects_existing_active_call(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_group_conversation(
        api_client,
        "+237699302003",
        "duplicate_group_owner",
        "+237699302004",
        "duplicate_group_member",
    )

    payload = {
        "conversation_id": conversation["id"],
        "call_type": "audio",
    }

    first = await api_client.post("/api/v1/calls/group", json=payload)
    assert first.status_code == 201, first.text

    second = await api_client.post("/api/v1/calls/group", json=payload)

    assert second.status_code == 409
    assert second.json()["detail"] == (
        "This group already has an active call."
    )


async def test_group_call_creation_rejects_non_member(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_group_conversation(
        api_client,
        "+237699302005",
        "private_group_owner",
        "+237699302006",
        "private_group_member",
    )

    await register_and_login(
        api_client,
        "+237699302007",
        "group_call_outsider",
    )

    response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 404


async def test_group_call_creation_rejects_direct_conversation(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, conversation = await create_direct_conversation(
        api_client,
        "+237699302008",
        "direct_call_owner",
        "+237699302009",
        "direct_call_member",
    )

    response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": conversation["id"],
            "call_type": "audio",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Group calls require a group conversation."
    )


async def test_group_call_creation_requires_authentication(api_client):
    response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": (
                "00000000-0000-0000-0000-000000000001"
            ),
            "call_type": "audio",
        },
    )

    assert response.status_code == 401
    


async def test_group_call_skips_and_reports_busy_members(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    # Create a group with the caller and one member.
    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302010",
        "busy_group_owner",
        "+237699302011",
        "busy_group_member",
    )

    # Create a separate direct conversation involving the group member.
    await register_user(
        api_client,
        "+237699302012",
        "busy_direct_contact",
    )

    await login_user(api_client, "+237699302011")

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699302012"},
    )
    assert contact_response.status_code == 201

    _direct_response = await api_client.post(
        "/api/v1/conversations/direct",
        json={
            "contact_user_id": (
                contact_response.json().get("contact_user_id")
            )
        },
    )

    # If the contacts endpoint doesn't expose contact_user_id,
    # resolve the direct conversation using the registered user's ID.


async def test_group_call_invited_member_can_join(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302020",
        "join_group_owner",
        "+237699302021",
        "join_group_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699302021")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )

    assert response.status_code == 200

    participant = await db_session.scalar(
        select(CallParticipant).where(
            CallParticipant.call_id == UUID(call_id),
            CallParticipant.user_id == UUID(member["id"]),
        )
    )

    assert participant is not None
    assert participant.status == "joined"
    assert participant.joined_at is not None


async def test_group_call_allows_late_join_by_active_group_member(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302022",
        "late_join_owner",
        "+237699302023",
        "late_join_member",
    )

    # Create a separate active call for the group member.
    busy_contact = await register_user(
        api_client,
        "+237699302024",
        "late_join_contact",
    )

    await login_user(api_client, "+237699302023")

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699302024"},
    )
    assert contact_response.status_code == 201

    direct_conversation = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": busy_contact["id"]},
    )
    assert direct_conversation.status_code == 200

    direct_call = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": direct_conversation.json()["id"],
            "call_type": "audio",
        },
    )
    assert direct_call.status_code == 201

    await login_user(api_client, "+237699302022")

    group_call = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert group_call.status_code == 201

    call_id = group_call.json()["call"]["id"]
    assert member["id"] in group_call.json()["unavailable_user_ids"]

    # The member is no longer busy.
    busy_call = await db_session.get(
        Call,
        UUID(direct_call.json()["id"]),
    )
    assert busy_call is not None
    now = datetime.now(UTC)

    busy_call.status = "ended"
    busy_call.started_at = now
    busy_call.ended_at = now
    await db_session.flush()

    await login_user(api_client, "+237699302023")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )

    assert response.status_code == 200

    participant = await db_session.scalar(
        select(CallParticipant).where(
            CallParticipant.call_id == UUID(call_id),
            CallParticipant.user_id == UUID(member["id"]),
        )
    )

    assert participant is not None
    assert participant.status == "joined"


async def test_group_call_rejects_non_member_join(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, _, group = await create_group_conversation(
        api_client,
        "+237699302030",
        "nonmember_group_owner",
        "+237699302031",
        "nonmember_group_member",
    )

    outsider = await register_user(
        api_client,
        "+237699302032",
        "group_call_outsider",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    await login_user(api_client, "+237699302032")

    response = await api_client.post(
        f"/api/v1/calls/{call_response.json()['call']['id']}/join",
    )

    assert response.status_code == 404
    

async def test_group_call_rejects_busy_member_join(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302033",
        "busy_join_owner",
        "+237699302034",
        "busy_join_member",
    )

    busy_contact = await register_user(
        api_client,
        "+237699302035",
        "busy_join_contact",
    )

    await login_user(api_client, "+237699302034")

    contact_response = await api_client.post(
        "/api/v1/contacts",
        json={"phone_number": "+237699302035"},
    )
    assert contact_response.status_code == 201

    direct_conversation = await api_client.post(
        "/api/v1/conversations/direct",
        json={"contact_user_id": busy_contact["id"]},
    )
    assert direct_conversation.status_code == 200

    direct_call = await api_client.post(
        "/api/v1/calls",
        json={
            "conversation_id": direct_conversation.json()["id"],
            "call_type": "audio",
        },
    )
    assert direct_call.status_code == 201

    await login_user(api_client, "+237699302033")

    group_call = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert group_call.status_code == 201

    call_id = group_call.json()["call"]["id"]

    await login_user(api_client, "+237699302034")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )

    assert response.status_code == 409
    
async def test_group_call_join_requires_authentication(api_client):
    response = await api_client.post(
        f"/api/v1/calls/{UUID(int=1)}/join",
    )

    assert response.status_code == 401
    
async def test_group_call_participant_can_leave_while_call_continues(
    api_client,
    db_session,
    monkeypatch,
):
    from unittest.mock import AsyncMock

    from app.api.calls import manager
    from app.services.livekit_service import LiveKitService

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)
    
    remove_mock = AsyncMock()
    delete_mock = AsyncMock()

    monkeypatch.setattr(
        LiveKitService,
        "remove_participant",
        remove_mock,
    )
    monkeypatch.setattr(
        LiveKitService,
        "delete_room",
        delete_mock,
    )

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302040",
        "leave_group_owner",
        "+237699302041",
        "leave_group_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699302041")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200

    leave_response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )

    assert leave_response.status_code == 200
    assert leave_response.json()["status"] == "ongoing"

    participant = await db_session.scalar(
        select(CallParticipant).where(
            CallParticipant.call_id == UUID(call_id),
            CallParticipant.user_id == UUID(member["id"]),
        )
    )

    assert participant.status == "left"
    assert participant.left_at is not None
    
    remove_mock.assert_awaited_once_with(
    call_id=UUID(call_id),
    user_id=UUID(member["id"]),
)
    delete_mock.assert_not_awaited()

async def test_group_call_ends_when_last_participant_leaves(
    api_client,
    db_session,
    monkeypatch,
):
    from unittest.mock import AsyncMock

    from app.api.calls import manager
    from app.services.livekit_service import LiveKitService

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)
    
    remove_mock = AsyncMock()
    delete_mock = AsyncMock()

    monkeypatch.setattr(
        LiveKitService,
        "remove_participant",
        remove_mock,
    )
    monkeypatch.setattr(
        LiveKitService,
        "delete_room",
        delete_mock,
    )

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302042",
        "last_leave_owner",
        "+237699302043",
        "last_leave_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    # The creator is the only joined participant.
    response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ended"
    assert response.json()["ended_at"] is not None

    call = await db_session.get(Call, UUID(call_id))
    assert call.status == "ended"
    
    delete_mock.assert_awaited_once_with(
    call_id=UUID(call_id),
    )
    remove_mock.assert_not_awaited()
    


async def test_livekit_removal_failure_does_not_undo_participant_leave(
    api_client,
    db_session,
    monkeypatch,
):
    from unittest.mock import AsyncMock

    from app.api.calls import manager
    from app.services.livekit_service import LiveKitService

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    remove_mock = AsyncMock(
        side_effect=RuntimeError("LiveKit unavailable")
    )
    monkeypatch.setattr(
        LiveKitService,
        "remove_participant",
        remove_mock,
    )

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302046",
        "remove_failure_owner",
        "+237699302047",
        "remove_failure_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699302047")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200

    leave_response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )

    assert leave_response.status_code == 200

    participant = await db_session.scalar(
        select(CallParticipant).where(
            CallParticipant.call_id == UUID(call_id),
            CallParticipant.user_id == UUID(member["id"]),
        )
    )

    assert participant.status == "left"
    assert participant.left_at is not None

    remove_mock.assert_awaited_once_with(
        call_id=UUID(call_id),
        user_id=UUID(member["id"]),
    )
 
async def test_livekit_room_deletion_failure_does_not_undo_call_end(
    api_client,
    db_session,
    monkeypatch,
):
    from unittest.mock import AsyncMock

    from app.api.calls import manager
    from app.services.livekit_service import LiveKitService

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    delete_mock = AsyncMock(
        side_effect=RuntimeError("LiveKit unavailable")
    )
    monkeypatch.setattr(
        LiveKitService,
        "delete_room",
        delete_mock,
    )

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302048",
        "delete_failure_owner",
        "+237699302049",
        "delete_failure_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    # The creator is the only joined participant.
    leave_response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )

    assert leave_response.status_code == 200
    assert leave_response.json()["status"] == "ended"

    call = await db_session.get(Call, UUID(call_id))
    assert call.status == "ended"
    assert call.ended_at is not None

    delete_mock.assert_awaited_once_with(
        call_id=UUID(call_id),
    )   
    

async def test_unjoined_group_member_cannot_trigger_livekit_cleanup(
    api_client,
    monkeypatch,
):
    from unittest.mock import AsyncMock

    from app.api.calls import manager
    from app.services.livekit_service import LiveKitService

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    remove_mock = AsyncMock()
    delete_mock = AsyncMock()

    monkeypatch.setattr(
        LiveKitService,
        "remove_participant",
        remove_mock,
    )
    monkeypatch.setattr(
        LiveKitService,
        "delete_room",
        delete_mock,
    )

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302050",
        "unjoined_leave_owner",
        "+237699302051",
        "unjoined_leave_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    # The member was invited but never joined.
    await login_user(api_client, "+237699302051")

    leave_response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )

    assert leave_response.status_code == 409
    remove_mock.assert_not_awaited()
    delete_mock.assert_not_awaited()
    
    
async def test_group_call_invited_member_can_decline(
    api_client,
    db_session,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699302044",
        "decline_group_owner",
        "+237699302045",
        "decline_group_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "video",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699302045")

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/decline",
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ongoing"

    participant = await db_session.scalar(
        select(CallParticipant).where(
            CallParticipant.call_id == UUID(call_id),
            CallParticipant.user_id == UUID(member["id"]),
        )
    )

    assert participant.status == "declined"
    
async def test_group_call_joined_member_cannot_decline(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    _, member, group = await create_group_conversation(
        api_client,
        "+237699302046",
        "joined_decline_owner",
        "+237699302047",
        "joined_decline_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699302047")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200

    response = await api_client.post(
        f"/api/v1/calls/{call_id}/decline",
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "You do not have a pending invitation to decline."
    )
    

async def test_group_call_leave_requires_authentication(api_client):
    response = await api_client.post(
        f"/api/v1/calls/{UUID(int=1)}/leave",
    )

    assert response.status_code == 401



async def test_joined_group_call_participant_can_get_livekit_token(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager
    from app.services.livekit_service import LiveKitService

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)
    from app.core.config import settings

    monkeypatch.setattr(settings, "LIVEKIT_URL", "wss://example.livekit.cloud")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "test-api-key")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "test-api-secret")
    monkeypatch.setattr(
        LiveKitService,
        "create_participant_token",
        lambda **kwargs: "test-livekit-token",
    )

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699303020",
        "livekit_owner",
        "+237699303021",
        "livekit_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699303021")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200

    token_response = await api_client.get(
        f"/api/v1/calls/{call_id}/livekit-token",
    )

    assert token_response.status_code == 200
    data = token_response.json()
    
    from app.core.config import settings

    monkeypatch.setattr(settings, "LIVEKIT_URL", "wss://example.livekit.cloud")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "test-api-key")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "test-api-secret")

    assert data["url"] == settings.LIVEKIT_URL
    assert data["token"] == "test-livekit-token"
    assert data["room_name"] == f"nextext-call-{call_id}"


async def test_non_member_cannot_get_livekit_token(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699303030",
        "livekit_nonmember_owner",
        "+237699303031",
        "livekit_nonmember_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    outsider = await register_and_login(
        api_client,
        "+237699303032",
        "livekit_outsider",
    )

    response = await api_client.get(
        f"/api/v1/calls/{call_id}/livekit-token",
    )

    assert response.status_code == 404


async def test_unjoined_group_member_cannot_get_livekit_token(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699303040",
        "livekit_unjoined_owner",
        "+237699303041",
        "livekit_unjoined_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699303041")

    response = await api_client.get(
        f"/api/v1/calls/{call_id}/livekit-token",
    )

    assert response.status_code == 409


async def test_participant_who_left_cannot_get_livekit_token(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699303050",
        "livekit_left_owner",
        "+237699303051",
        "livekit_left_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699303051")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200

    leave_response = await api_client.post(
        f"/api/v1/calls/{call_id}/leave",
    )
    assert leave_response.status_code == 200

    response = await api_client.get(
        f"/api/v1/calls/{call_id}/livekit-token",
    )

    assert response.status_code == 409


async def test_livekit_token_endpoint_rejects_missing_configuration(
    api_client,
    monkeypatch,
):
    from app.api.calls import manager
    from app.core.config import settings

    monkeypatch.setattr(manager, "is_connected", lambda user_id: False)

    owner, member, group = await create_group_conversation(
        api_client,
        "+237699303060",
        "livekit_config_owner",
        "+237699303061",
        "livekit_config_member",
    )

    call_response = await api_client.post(
        "/api/v1/calls/group",
        json={
            "conversation_id": group["id"],
            "call_type": "audio",
        },
    )
    assert call_response.status_code == 201

    call_id = call_response.json()["call"]["id"]

    await login_user(api_client, "+237699303061")

    join_response = await api_client.post(
        f"/api/v1/calls/{call_id}/join",
    )
    assert join_response.status_code == 200

    monkeypatch.setattr(settings, "LIVEKIT_URL", None)
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", None)
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", None)

    response = await api_client.get(
        f"/api/v1/calls/{call_id}/livekit-token",
    )

    assert response.status_code == 503
