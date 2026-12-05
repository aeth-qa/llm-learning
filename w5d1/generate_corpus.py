# generate_corpus.py
"""Создаёт синтетический корпус MCP-документации в documents/.

Маркеры <<<CODE>>> и <<</CODE>>> заменяются на ``` при записи,
чтобы избежать конфликта с markdown-форматированием в чате.
"""
from pathlib import Path

DOCS = {
"01_concepts.md": """
# Introduction to MCP

## What is MCP

Model Context Protocol (MCP) is an open standard that enables LLM applications to connect to external data sources and tools. It defines a JSON-RPC based protocol between a client (the LLM application) and a server (the tool provider).

The protocol is designed to be transport-agnostic. The same server can be accessed via stdio for local tools, HTTP+SSE for remote tools, or any custom transport that implements the JSON-RPC framing.

## Why MCP

Before MCP, every LLM application had to implement its own adapter for each tool provider. This led to duplicated effort: the same GitHub integration would be written from scratch for Cursor, for Claude Desktop, for VS Code extensions, and for every other client.

MCP solves this by separating two concerns. The server side describes tools, resources, and prompts using a standardized schema. The client side consumes those descriptions and exposes them to the LLM.

## Core Primitives

The protocol defines three primitives. Tools are functions the LLM can call with arguments, producing results. Resources are data the LLM can read, identified by URI. Prompts are pre-written templates with typed arguments. A single MCP server may expose any combination of these primitives.

## Comparison with Alternatives

The following table compares MCP with other integration approaches. Custom adapters offer low reusability but require high effort per integration. OpenAPI with a custom layer sits in the middle. MCP aims for high reusability with low complexity, backed by a growing ecosystem.

| Approach | Reusability | Complexity | Ecosystem |
|----------|-------------|------------|-----------|
| Custom adapters | Low | High | Fragmented |
| OpenAPI + custom layer | Medium | Medium | Medium |
| MCP | High | Low | Growing |

The key insight is that MCP standardizes the wire protocol, so a server written once can be used by any compliant client.

## Ecosystem Status

As of late 2026, the ecosystem includes reference servers for filesystem, git, sqlite, and fetch. Third-party servers exist for GitHub, Slack, Postgres, Google Drive, and dozens of other services. The specification is developed in the open, with bi-weekly maintainer meetings and a public discussion forum.
""",

"02_api.md": """
# Tools API

## Defining a Tool

A tool is a function with a typed signature. In the Python SDK, tools are defined using a decorator. The SDK inspects the function signature and docstring to build a JSON Schema automatically. Fields without defaults are required, fields with defaults are optional.

<<<CODE>>>
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("example")

@mcp.tool()
def add(a: int, b: int) -> int:
    \"\"\"Add two integers and return the result.

    Args:
        a: first operand
        b: second operand
    \"\"\"
    return a + b
<<</CODE>>>

## Input Schemas

Every tool exposes a JSON Schema describing its parameters. The schema is generated from type annotations and docstring Args, but can also be specified manually. The schema follows the JSON Schema draft-07 specification.

<<<CODE>>>
@mcp.tool(
    name="custom_name",
    description="Custom description",
    input_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "minLength": 1}
        },
        "required": ["query"]
    }
)
def my_search(query: str) -> list:
    return []
<<</CODE>>>

## Invocation Semantics

When the LLM selects a tool, the client sends a tools/call request. The server may respond with result (successful invocation with content blocks) or error (structured error with code and message). Multiple content blocks can be returned, allowing rich responses that include text, images, and audio.

## Tool Discovery

Before any invocation, the client calls tools/list to discover available tools. The result contains the tool name, description, and input schema. The client caches this list and refreshes it when the server sends a tools/list_changed notification.

<<<CODE>>>
{
  "tools": [
    {
      "name": "add",
      "description": "Add two integers",
      "inputSchema": {"type": "object", "properties": {}}
    }
  ]
}
<<</CODE>>>

## Best Practices

Give every tool a precise name and description, because the LLM selects tools based on these strings. Validate inputs server-side even if the schema declares types. Return structured errors rather than exceptions, so the LLM can react. Keep tools focused — a tool that does too much is harder to invoke correctly.
""",

"03_transports.md": """
# Transports

## stdio Transport

The stdio transport is the default for local servers. The client spawns the server as a subprocess and communicates via stdin/stdout, with logs and diagnostics going to stderr. Messages are separated by newlines, and each line is a complete JSON-RPC message.

This is simple to implement but requires strict discipline in the server. Any accidental print() to stdout will corrupt the stream. Most SDKs redirect logging to stderr by default.

## HTTP+SSE Transport

The HTTP+SSE transport is used for remote servers. The client opens a long-lived SSE connection to receive messages from the server, and sends requests via HTTP POST. This allows the server to run on a different machine, behind a load balancer, or in a container. The trade-off is added network latency and the need to handle reconnection.

## Comparison

The following table compares the two standard transports across common dimensions. The choice depends on deployment topology, authentication requirements, and debugging workflow.

| Feature | stdio | HTTP+SSE |
|---------|-------|----------|
| Setup complexity | Low | Medium |
| Latency | Minimal | Network-dependent |
| Remote access | No | Yes |
| Multiplexing | Single client | Multiple clients |
| Debugging | Hard (stdio) | Easy (curl, browser) |
| Streaming | Native | Via SSE |
| Statefulness | Process-bound | Session-bound |
| Authentication | Inherited from OS | Explicit (OAuth, tokens) |
| Firewalls | N/A | May need config |
| Deployment | Local binary | Container / service |

## Choosing a Transport

Use stdio when the server runs on the same machine as the client, when setup simplicity matters, and when no authentication is required. Use HTTP+SSE when the server is shared across users or clients, when the server is deployed remotely, and when authentication and authorization are needed.

## Custom Transports

The protocol is transport-agnostic. A custom transport must frame JSON-RPC messages with explicit boundaries, preserve message order per session, signal connection close cleanly, and propagate errors as JSON-RPC error responses rather than transport errors.
""",

"04_lifecycle.md": """
# Lifecycle

## Initialization

Every session starts with an initialization handshake. The client sends initialize with its capabilities and protocol version. The server responds with its own capabilities and version. The handshake follows these steps in order:

1. Client sends initialize request with protocol version.
2. Server validates the version and responds with initialize result.
3. Client sends notifications/initialized to confirm.
4. Both sides proceed to normal operation.

If the protocol versions are incompatible, the server responds with an error and the client should disconnect.

## Version Negotiation

The protocol version is a date string like 2025-11-25. The client should send the latest version it supports. The server must accept that version or respond with an error indicating its own supported versions. Backward compatibility is not guaranteed across major protocol versions.

## Operation

After initialization, both sides exchange requests and notifications. The connection remains open for the duration of the session. The most common operations are tool discovery, tool invocation, and resource reading.

<<<CODE>>>
# Discover tools
tools = await session.list_tools()

# Invoke a tool
result = await session.call_tool("add", {"a": 1, "b": 2})

# Read a resource
resource = await session.read_resource("memory://notes/42")
<<</CODE>>>

## Shutdown

The session ends when either side closes the transport. Clients should send a graceful close notification before disconnecting, giving the server a chance to flush state. Servers should handle abrupt disconnects gracefully. Resources tied to a session (open file handles, database connections) must be released in the finally block.

## Restart Behavior

If a server crashes, the client should detect the failure, log the error with the request that was in flight, decide whether to retry with exponential backoff or fail the operation, and reset the session state on restart. Do not assume the server remembers anything across restarts.
""",

"05_security.md": """
# Security

## Trust Boundaries

MCP servers may run with different levels of privilege than their clients. The following table lists the main trust boundaries and their mitigations. Client-to-server boundaries need output sanitization. Server-to-OS boundaries need sandboxing. Server-to-network boundaries need egress rules. LLM-to-server boundaries need server-side validation.

| Boundary | Concern | Mitigation |
|----------|---------|------------|
| Client to Server | Server may return malicious content | Sanitize outputs in client UI |
| Server to OS | Server may perform dangerous operations | Run in sandbox, limit filesystem scope |
| Server to Network | Server may exfiltrate data | Network policies, egress rules |
| LLM to Server | LLM may be manipulated via prompt injection | Server-side validation, allow-lists |

## Input Validation

Every tool must validate its inputs, even if the schema declares types. The LLM may send unexpected values, and the client may be compromised. For filesystem tools specifically, path traversal must be blocked.

<<<CODE>>>
def safe_path(requested: str, allowed_root: Path) -> Path:
    target = (allowed_root / requested).resolve()
    if not target.is_relative_to(allowed_root.resolve()):
        raise ValueError(f"Path outside allowed root: {requested}")
    return target
<<</CODE>>>

This prevents path traversal attacks like ../../etc/passwd.

## Authentication

For HTTP+SSE transports, the server must authenticate clients. Supported mechanisms include bearer tokens (simple shared secret, suitable for trusted networks), OAuth 2.0 (for multi-tenant environments), and mTLS (for service-to-service communication). Never embed secrets in the client. The client should obtain credentials from a secure store or user input.

## Rate Limiting

Servers exposed over HTTP should rate-limit per client. A single misbehaving client should not exhaust shared resources. Common patterns include token bucket per client IP, per-session quotas with reset windows, and circuit breaker on repeated errors.

## Logging

Log every tool invocation with its arguments and result. This enables auditing and incident response. Do not log secrets — redact tokens and passwords before writing to disk. Use structured logging (JSON lines) so that logs can be parsed and queried.

## Glossary

The following terms appear throughout the documentation. MCP is the protocol itself. A client is the application hosting the LLM. A server is a process exposing capabilities. A tool is a function callable by the LLM. A resource is data readable via URI. A prompt is a pre-written template. A transport is the framing layer. A capability is a declared feature. A session is a single connection lifetime. A notification is a fire-and-forget message.
""",
}


def main():
    out = Path(__file__).parent / "documents"
    out.mkdir(exist_ok=True)
    total_raw = 0
    total_final = 0
    for name, content in DOCS.items():
        content = content.strip() + "\n"
        final = content.replace("<<<CODE>>>", "```").replace("<<</CODE>>>", "```")
        (out / name).write_text(final, encoding="utf-8")
        total_raw += len(content)
        total_final += len(final)
        code_blocks = content.count("<<<CODE>>>")
        print(f"  {name}: {len(final):>6} символов, code-блоков: {code_blocks}")
    print(f"\nВсего: {total_final} символов (~{total_final // 1800} страниц)")
    print(f"Файлов: {len(DOCS)}")


if __name__ == "__main__":
    main()