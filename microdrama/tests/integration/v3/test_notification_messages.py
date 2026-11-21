"""A6a P5: messages, deep links, credentials, the live switch (spec §8.5; A-T13).

Every registered bot event renders exactly one deep link and zero approval
affordances; ops edge events render nothing; the token and chat ID come from the
two FILE paths (a missing file is a named startup error); the fake transport is
the default and a live send needs the public-effect switch — OFFLINE_MOCK
refuses it at Settings construction and again at the transport factory.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid4, uuid5

import pytest

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode
from microdrama.contracts.errors import EffectDenied
from microdrama.contracts.examples import (
    buffer_low_payload,
    gate_waiting_payload,
    llm_route_edge_payload,
    slo_below_payload,
    summary_daily_payload,
    track_wait_started_job_payload,
    track_wait_started_route_payload,
)
from microdrama.contracts.v3 import BOT_EVENT_TYPES
from microdrama.core.clock import SystemClock, UuidIds
from microdrama.core.events import OutboxDispatcher, append_event
from microdrama.notifications import DramaboxBotHandler
from microdrama.notifications.__main__ import build_sender
from microdrama.notifications.credentials import (
    NotificationCredentialsError,
    load_bot_credentials,
)
from microdrama.notifications.messages import (
    MessageRenderError,
    render_message,
)
from microdrama.notifications.sender import NotificationSender
from microdrama.notifications.transport import (
    FakeTelegramTransport,
    TelegramTransport,
    build_transport,
    delivered,
)

NOW = datetime(2026, 11, 19, 7, 0, tzinfo=UTC)


def uid(name: str):
    return uuid5(NAMESPACE_URL, f"https://microdrama.invalid/a6a-messages/{name}")


def _payload_examples() -> dict[str, dict]:
    """One valid payload per bot event, from the committed example builders."""
    from microdrama.contracts.examples import (
        budget_threshold_payload,
        picks_waiting_payload,
        release_failed_payload,
        release_partial_payload,
        release_published_payload,
        review_ready_payload,
        track_blocked_payload,
    )

    builders = {
        "gate.waiting": gate_waiting_payload,
        "picks.waiting": picks_waiting_payload,
        "review.ready": review_ready_payload,
        "release.published": release_published_payload,
        "release.failed": release_failed_payload,
        "release.partial": release_partial_payload,
        "track.wait_started": track_wait_started_job_payload,
        "track.blocked": track_blocked_payload,
        "budget.threshold_reached": budget_threshold_payload,
        "buffer.low": buffer_low_payload,
        "slo.below": slo_below_payload,
        "summary.daily": summary_daily_payload,
    }
    return {name: builder().model_dump(mode="json") for name, builder in builders.items()}


# --- rendering: one deep link, zero approval affordances --------------------------------------------


def test_every_bot_event_renders_exactly_one_deep_link() -> None:
    examples = _payload_examples()
    assert set(examples) == set(BOT_EVENT_TYPES)
    for name, payload in examples.items():
        message = render_message(name, payload, base_url="https://dramabox.example")
        assert message.deep_link.startswith("https://dramabox.example/", 0), name
        # exactly one link in the text, and it is the deep link
        assert message.text.count("https://") == 1, name
        assert message.deep_link in message.text, name
        # zero approval affordances: no buttons, no keyboards, no callback data —
        # the message is two lines of plain text (title line + link)
        lines = message.text.splitlines()
        assert len(lines) == 2 and lines[1] == message.deep_link, name
        for forbidden in ("reply_markup", "callback_data", "keyboard", "approve", "reject"):
            assert forbidden not in message.text.lower(), name


def test_deep_link_paths_are_event_appropriate() -> None:
    examples = _payload_examples()
    gate = render_message("gate.waiting", examples["gate.waiting"])
    assert f"/gates/{examples['gate.waiting']['activation_id']}" in gate.deep_link
    summary = render_message("summary.daily", examples["summary.daily"])
    assert examples["summary.daily"]["link_path"] in summary.deep_link
    route = render_message(
        "track.wait_started", track_wait_started_route_payload().model_dump(mode="json")
    )
    assert route.deep_link.endswith("/llm-route")


def test_ops_edge_events_render_nothing() -> None:
    edge = llm_route_edge_payload().model_dump(mode="json")
    with pytest.raises(MessageRenderError):
        render_message("ops.llm_route_paused", edge)
    with pytest.raises(MessageRenderError):
        render_message("ops.llm_route_resumed", edge)
    with pytest.raises(MessageRenderError):
        render_message("llm.cancel_requested", {"invocation_id": str(uid("inv"))})


def test_the_wire_request_carries_no_approval_affordances(db) -> None:
    """Through the whole chain: the live transport's wire body is text+link only."""
    examples = _payload_examples()
    with db.transaction() as tx:
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uid("season"),
            event_type="gate.waiting",
            payload=examples["gate.waiting"],
            correlation_id=uuid4(),
            occurred_at=NOW,
        )
    OutboxDispatcher(
        db, transport="msg-test", publish=lambda e: None, handlers=(DramaboxBotHandler(),)
    ).dispatch_pending()
    transport = FakeTelegramTransport([delivered(1)])
    NotificationSender(
        db,
        transport=transport,
        clock=SystemClock(),
        ids=UuidIds(),
        deep_link_base="https://x.example",
    ).tick(NOW)
    (sent,) = transport.sent
    assert sent.deep_link in sent.text and sent.text.count("https://") == 1

    class _Creds:
        token = "scrubbed-token"
        chat_id = "-100200"

    wire = TelegramTransport(_Creds(), send_timeout_s=5).wire_body(sent.text, sent.deep_link)
    assert set(wire) == {"chat_id", "text", "link_preview_options"}
    assert "reply_markup" not in wire  # no keyboards, no buttons, no callback data
    assert wire["text"].count("https://") == 1


# --- credentials: FILE paths, named errors, nothing echoed -------------------------------------------


def test_credentials_load_from_files_and_errors_name_the_path_only(tmp_path) -> None:
    token_file = tmp_path / "bot.token"
    chat_file = tmp_path / "bot.chat_id"
    with pytest.raises(NotificationCredentialsError, match="token file is missing"):
        load_bot_credentials(token_file, chat_file)
    token_file.write_text("123:abc\n")
    with pytest.raises(NotificationCredentialsError, match="chat ID file is missing"):
        load_bot_credentials(token_file, chat_file)
    chat_file.write_text("  \n")
    with pytest.raises(NotificationCredentialsError, match="exactly one line"):
        load_bot_credentials(token_file, chat_file)
    chat_file.write_text("-100200\n")
    credentials = load_bot_credentials(token_file, chat_file)
    assert credentials.chat_id == "-100200"
    # no error message ever echoed a secret: re-check the two missing-file cases
    with pytest.raises(NotificationCredentialsError) as excinfo:
        load_bot_credentials(tmp_path / "absent", chat_file)
    assert "123:abc" not in str(excinfo.value)


def test_missing_credentials_is_a_named_startup_error_not_a_traceback(tmp_path) -> None:
    settings = Settings(
        execution_mode=ExecutionMode.CONTROLLED_ACCOUNT_TEST,
        public_actions_enabled=True,
        notification_transport="telegram",
        notification_token_path=tmp_path / "absent.token",
        notification_chat_id_path=tmp_path / "absent.chat",
    )
    with pytest.raises(NotificationCredentialsError, match="absent.token"):
        build_transport(settings)


# --- the live switch: fake default, OFFLINE_MOCK refuses live ----------------------------------------


def test_offline_mock_refuses_the_live_transport_at_settings_construction() -> None:
    with pytest.raises(ValueError, match="PUBLIC_ACTION.*telegram|telegram.*PUBLIC_ACTION"):
        Settings(execution_mode=ExecutionMode.OFFLINE_MOCK, notification_transport="telegram")


def test_offline_mock_refuses_the_live_transport_at_the_factory() -> None:
    # an unvalidated path (constructed by hand, not via Settings validation) is
    # still refused at the factory: the switch is re-checked, never trusted
    settings = Settings.model_construct(
        execution_mode=ExecutionMode.OFFLINE_MOCK,
        public_actions_enabled=False,
        notification_transport="telegram",
        notification_send_timeout_s=10,
    )
    with pytest.raises(EffectDenied):
        build_transport(settings)


def test_live_transport_constructs_only_with_public_actions(tmp_path) -> None:
    (tmp_path / "bot.token").write_text("t\n")
    (tmp_path / "bot.chat").write_text("1\n")
    settings = Settings(
        execution_mode=ExecutionMode.CONTROLLED_ACCOUNT_TEST,
        public_actions_enabled=True,
        notification_transport="telegram",
        notification_token_path=tmp_path / "bot.token",
        notification_chat_id_path=tmp_path / "bot.chat",
    )
    transport = build_transport(settings)
    assert isinstance(transport, TelegramTransport)
    # construction read the files; no network was touched (the offline guard of
    # the suite would have raised otherwise) — the live send stays a documented
    # validation task, never a build step


def test_the_default_composition_is_the_fake_transport(db) -> None:
    settings = Settings()
    sender = build_sender(db, settings)
    assert isinstance(sender._transport, FakeTelegramTransport)
    # A6c wired the production arm: under offline Settings nothing is enabled,
    # so the arm composes the same fake transport (the live transport needs a
    # current qualification — proven in test_production_composition.py)
    production = build_sender(db, settings, composition="production")
    assert isinstance(production._transport, FakeTelegramTransport)
    with pytest.raises(SystemExit, match="unknown composition"):
        build_sender(db, settings, composition="staging")
