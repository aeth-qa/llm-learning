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
