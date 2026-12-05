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

```
def safe_path(requested: str, allowed_root: Path) -> Path:
    target = (allowed_root / requested).resolve()
    if not target.is_relative_to(allowed_root.resolve()):
        raise ValueError(f"Path outside allowed root: {requested}")
    return target
```

This prevents path traversal attacks like ../../etc/passwd.

## Authentication

For HTTP+SSE transports, the server must authenticate clients. Supported mechanisms include bearer tokens (simple shared secret, suitable for trusted networks), OAuth 2.0 (for multi-tenant environments), and mTLS (for service-to-service communication). Never embed secrets in the client. The client should obtain credentials from a secure store or user input.

## Rate Limiting

Servers exposed over HTTP should rate-limit per client. A single misbehaving client should not exhaust shared resources. Common patterns include token bucket per client IP, per-session quotas with reset windows, and circuit breaker on repeated errors.

## Logging

Log every tool invocation with its arguments and result. This enables auditing and incident response. Do not log secrets — redact tokens and passwords before writing to disk. Use structured logging (JSON lines) so that logs can be parsed and queried.

## Glossary

The following terms appear throughout the documentation. MCP is the protocol itself. A client is the application hosting the LLM. A server is a process exposing capabilities. A tool is a function callable by the LLM. A resource is data readable via URI. A prompt is a pre-written template. A transport is the framing layer. A capability is a declared feature. A session is a single connection lifetime. A notification is a fire-and-forget message.
