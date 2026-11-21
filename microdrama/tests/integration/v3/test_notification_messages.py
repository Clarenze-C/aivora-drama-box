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


def test_a_payload_failing_its_registered_schema_is_a_visible_render_failure() -> None:
    """C7/#476a: rendering validates against the registered payload schema —
    an empty gate.waiting payload raises MessageRenderError (the sender records
    FAILED_PERMANENT/RENDER_INVALID), never a rendered /gates/None link."""
    with pytest.raises(MessageRenderError, match="registered schema"):
        render_message("gate.waiting", {})
    with pytest.raises(MessageRenderError, match="registered schema"):
        render_message("gate.waiting", {"activation_id": str(uid("act"))})  # still not the schema
    # the committed valid examples still render (round-trip through their schemas)
    for name, payload in _payload_examples().items():
        assert render_message(name, payload).deep_link.startswith("https://")


def test_an_invalid_payload_never_reaches_the_transport_as_delivered(db) -> None:
    """End to end: an intent whose event payload violates its registered schema
    stops as FAILED_PERMANENT — the transport sends nothing, /gates/None never
    goes out, and the dead letter names the render defect."""
    with db.transaction() as tx:
        event = append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uid("season"),
            event_type="gate.waiting",
            payload={},  # the empty payload the review named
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
    assert transport.send_count == 0  # nothing went out — there is no message to send
    with db.transaction(readonly=True) as tx:
        intent = tx.fetchone(
            "SELECT * FROM notification_intents WHERE event_id=%s", (event.event_id,)
        )
        attempt = tx.fetchone(
            "SELECT a.* FROM notification_attempts a JOIN notification_intents i "
            "ON i.id=a.intent_id WHERE i.event_id=%s",
            (event.event_id,),
        )
    assert intent["state"] == "DEAD_LETTER"  # the intent stops visibly
    assert intent["dead_letter_reason"] == "PERMANENT_4XX"
    assert attempt["state"] == "FAILED_PERMANENT"
    assert attempt["error_kind"] == "RENDER_INVALID"
    assert attempt["provider_message_id"] is None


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


# --- the live outcome classification (C10/#476d) ------------------------------------------------------


class _FakeResponse:
    def __init__(self, body: str) -> None:
        self._body = body.encode()

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


def test_success_requires_ok_is_boolean_true(monkeypatch) -> None:
    """C10/#476d: success requires ``ok is True`` — a malformed body carrying
    "ok": "false" with a message_id is AMBIGUOUS (recoverable, never marked
    DELIVERED), while boolean true still delivers."""
    import urllib.request

    class _Creds:
        token = "scrubbed-token"
        chat_id = "-100200"

    def serve(body: str):
        return lambda request, timeout=None: _FakeResponse(body)

    transport = TelegramTransport(_Creds(), send_timeout_s=5)
    monkeypatch.setattr(
        urllib.request, "urlopen", serve('{"ok": "false", "result": {"message_id": 42}}')
    )
    truthy = transport.send("text", "https://x.example/gates/act")
    assert truthy.kind == "AMBIGUOUS" and truthy.error_kind == "MALFORMED"
    assert truthy.message_id is None
    monkeypatch.setattr(
        urllib.request, "urlopen", serve('{"ok": true, "result": {"message_id": 7}}')
    )
    ok = transport.send("text", "https://x.example/gates/act")
    assert ok.kind == "DELIVERED" and ok.message_id == 7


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


def test_the_cli_names_a_missing_credential_file_without_a_traceback(tmp_path) -> None:
    """C9/#476c: a missing credential file is the concise, NAMED startup error
    the A6a brief requires when the process itself boots — exit 2, one stderr
    line naming the file, no traceback, and no pool opened."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    env = {
        **{
            key: value
            for key, value in os.environ.items()
            if key.startswith("MICRODRAMA_") and key != "MICRODRAMA_EXECUTION_MODE"
        },
        "PYTHONPATH": str(Path(__file__).resolve().parents[3] / "src"),
        "MICRODRAMA_DATABASE_URL": "postgresql://invalid@invalid/invalid",
        "MICRODRAMA_EXECUTION_MODE": "CONTROLLED_ACCOUNT_TEST",
        "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "true",
        "MICRODRAMA_NOTIFICATION_TRANSPORT": "telegram",
        "MICRODRAMA_NOTIFICATION_TOKEN_PATH": str(tmp_path / "absent.token"),
        "MICRODRAMA_NOTIFICATION_CHAT_ID_PATH": str(tmp_path / "absent.chat"),
    }
    child = subprocess.run(  # noqa: S603 - fixed argv, test-owned interpreter
        [sys.executable, "-m", "microdrama.notifications", "--once"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert child.returncode == 2, (child.stdout, child.stderr)
    assert "absent.token" in child.stderr
    assert "token file is missing" in child.stderr
    assert "Traceback" not in child.stderr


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
