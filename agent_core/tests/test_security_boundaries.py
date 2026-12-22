import json

import pytest

from agent_core.core.agent import Agent
from agent_core.core.audit import InMemoryAuditSink
from agent_core.core.provider import AIProvider
from agent_core.core.registry import ToolRegistry, ToolSpec
from agent_core.core.types import (
    AgentError,
    Message,
    Principal,
    ProviderResponse,
    ToolCall,
    ToolError,
)


class SequenceProvider(AIProvider):
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, messages, tools):
        self.calls.append((list(messages), tuple(tools)))
        if not self.responses:
            raise AssertionError("Unexpected provider call")
        return self.responses.pop(0)


def make_principal(role="admin"):
    return Principal(id="test-principal", role=role)


def make_tool(
    name="read_item",
    handler=None,
    validate=None,
    roles=frozenset({"admin"}),
    read_only=True,
):
    return ToolSpec(
        name=name,
        description="Test tool",
        parameters={"type": "object"},
        validate=validate or (lambda args: args),
        handler=handler or (lambda **kwargs: {"result": "ok"}),
        allowed_roles=roles,
        read_only=read_only,
    )


def make_agent(provider, registry=None, audit=None, **kwargs):
    return Agent(
        provider=provider,
        registry=registry or ToolRegistry(),
        audit=audit or InMemoryAuditSink(),
        system_prompt="Test system prompt",
        **kwargs,
    )


# Agent input limits

def test_history_over_20_messages_is_rejected():
    provider = SequenceProvider([])
    agent = make_agent(provider)

    history = [Message("user", "hello") for _ in range(21)]

    with pytest.raises(AgentError) as exc:
        agent.run(make_principal(), "hello", history)

    assert exc.value.code == "invalid_history"
    assert provider.calls == []


@pytest.mark.parametrize("role", ["system", "tool"])
def test_untrusted_history_roles_are_rejected(role):
    provider = SequenceProvider([])
    agent = make_agent(provider)

    with pytest.raises(AgentError) as exc:
        agent.run(
            make_principal(),
            "hello",
            [Message(role, "untrusted content")],
        )

    assert exc.value.code == "invalid_history"
    assert provider.calls == []


def test_user_message_over_2000_characters_is_rejected():
    provider = SequenceProvider([])
    agent = make_agent(provider)

    with pytest.raises(AgentError) as exc:
        agent.run(make_principal(), "x" * 2001)

    assert exc.value.code == "invalid_message"
    assert provider.calls == []


def test_user_message_at_2000_characters_is_accepted():
    provider = SequenceProvider([ProviderResponse(content="accepted")])
    agent = make_agent(provider)

    result = agent.run(make_principal(), "x" * 2000)

    assert result.reply == "accepted"
    assert result.status == "completed"


# Oversized tool result handling

def test_tool_result_over_60000_chars_becomes_safe_tool_error():
    secret_result = "RESULT_SECRET_" + ("x" * 60000)

    registry = ToolRegistry()
    registry.register(
        make_tool(handler=lambda **kwargs: {"data": secret_result})
    )

    provider = SequenceProvider([
        ProviderResponse(
            content="",
            tool_calls=(ToolCall("call-1", "read_item", {}),),
        ),
        ProviderResponse(content="Handled safely"),
    ])

    audit = InMemoryAuditSink()
    agent = make_agent(
        provider,
        registry=registry,
        audit=audit,
        max_steps=2,
    )

    result = agent.run(make_principal(), "Read the item")

    assert result.reply == "Handled safely"
    assert result.tool_calls[0].ok is False
    assert result.tool_calls[0].error == "tool_result_too_large"

    tool_messages = [
        message
        for messages, _ in provider.calls
        for message in messages
        if message.role == "tool"
    ]

    assert len(tool_messages) == 1
    assert "tool_result_too_large" in tool_messages[0].content
    assert secret_result not in tool_messages[0].content


# Registry authorization and registration

def test_unauthorized_tool_is_not_exposed_to_model():
    registry = ToolRegistry()
    registry.register(make_tool(roles=frozenset({"owner"})))

    definitions = registry.definitions_for(make_principal("admin"))

    assert definitions == ()


def test_unauthorized_direct_execution_is_rejected():
    executed = []

    registry = ToolRegistry()
    registry.register(
        make_tool(
            roles=frozenset({"owner"}),
            handler=lambda **kwargs: executed.append(True) or {"ok": True},
        )
    )

    with pytest.raises(ToolError) as exc:
        registry.execute(make_principal("admin"), "read_item", {})

    assert exc.value.code == "tool_forbidden"
    assert executed == []


def test_unknown_tool_direct_execution_is_rejected():
    registry = ToolRegistry()

    with pytest.raises(ToolError) as exc:
        registry.execute(make_principal(), "unknown_tool", {})

    assert exc.value.code == "tool_not_allowed"


def test_mutating_tool_registration_is_rejected():
    registry = ToolRegistry()

    with pytest.raises(ValueError):
        registry.register(make_tool(read_only=False))

    assert registry.names() == ()


def test_handler_internal_exception_is_not_exposed():
    internal_secret = "DATABASE_PASSWORD_SECRET"

    def failing_handler(**kwargs):
        raise RuntimeError(internal_secret)

    registry = ToolRegistry()
    registry.register(make_tool(handler=failing_handler))

    with pytest.raises(ToolError) as exc:
        registry.execute(make_principal(), "read_item", {})

    assert exc.value.code == "tool_failed"
    assert internal_secret not in str(exc.value)


def test_handler_receives_only_validated_arguments():
    received = []

    def validate(arguments):
        if set(arguments) != {"item_id", "ignored"}:
            raise ValueError("Unexpected arguments")
        if not isinstance(arguments["item_id"], int):
            raise ValueError("Invalid item id")
        return {"item_id": arguments["item_id"]}

    def handler(**kwargs):
        received.append(kwargs)
        return {"ok": True}

    registry = ToolRegistry()
    registry.register(make_tool(handler=handler, validate=validate))

    result = registry.execute(
        make_principal(),
        "read_item",
        {"item_id": 42, "ignored": "untrusted"},
    )

    assert result == {"ok": True}
    assert received == [{"item_id": 42}]


def test_invalid_arguments_never_reach_handler():
    executed = []

    def validate(arguments):
        raise ValueError("Invalid input")

    registry = ToolRegistry()
    registry.register(
        make_tool(
            validate=validate,
            handler=lambda **kwargs: executed.append(True) or {"ok": True},
        )
    )

    with pytest.raises(ToolError) as exc:
        registry.execute(make_principal(), "read_item", {"bad": True})

    assert exc.value.code == "invalid_tool_arguments"
    assert executed == []


def test_non_dict_validator_output_is_rejected():
    registry = ToolRegistry()
    registry.register(
        make_tool(validate=lambda arguments: ["not", "a", "dict"])
    )

    with pytest.raises(ToolError) as exc:
        registry.execute(make_principal(), "read_item", {})

    assert exc.value.code == "invalid_tool_arguments"


# Audit privacy

def test_audit_does_not_store_message_arguments_or_tool_result():
    message_secret = "PRIVATE_USER_MESSAGE_9F2A"
    argument_secret = "PRIVATE_ARGUMENT_8B3C"
    result_secret = "PRIVATE_TOOL_RESULT_7D4E"

    registry = ToolRegistry()
    registry.register(
        make_tool(
            validate=lambda arguments: {"query": arguments["query"]},
            handler=lambda **kwargs: {"result": result_secret},
        )
    )

    provider = SequenceProvider([
        ProviderResponse(
            content="",
            tool_calls=(
                ToolCall(
                    "call-private",
                    "read_item",
                    {"query": argument_secret},
                ),
            ),
        ),
        ProviderResponse(content="Completed"),
    ])

    audit = InMemoryAuditSink()
    agent = make_agent(
        provider,
        registry=registry,
        audit=audit,
        max_steps=2,
    )

    result = agent.run(make_principal(), message_secret)

    assert result.reply == "Completed"

    serialized_events = json.dumps(
        [
            {
                "run_id": event.run_id,
                "event": event.event,
                "principal_id": event.principal_id,
                "role": event.role,
                "data": event.data,
            }
            for event in audit.events
        ],
        default=str,
    )

    assert message_secret not in serialized_events
    assert argument_secret not in serialized_events
    assert result_secret not in serialized_events

    tool_events = [
        event for event in audit.events
        if event.event == "tool_call"
    ]

    assert len(tool_events) == 1
    assert tool_events[0].data["args_sha256"]
    assert tool_events[0].data["ok"] is True
    assert "query" not in tool_events[0].data


def test_audit_argument_digest_is_not_raw_argument():
    secret = "RAW_ARGUMENT_SECRET"

    registry = ToolRegistry()
    registry.register(make_tool())

    provider = SequenceProvider([
        ProviderResponse(
            content="",
            tool_calls=(
                ToolCall("call-2", "read_item", {"value": secret}),
            ),
        ),
        ProviderResponse(content="Done"),
    ])

    audit = InMemoryAuditSink()
    agent = make_agent(
        provider,
        registry=registry,
        audit=audit,
        max_steps=2,
    )

    agent.run(make_principal(), "Run test")

    tool_event = next(
        event for event in audit.events
        if event.event == "tool_call"
    )

    assert tool_event.data["args_sha256"] != secret
    assert len(tool_event.data["args_sha256"]) == 64