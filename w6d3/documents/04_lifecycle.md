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

```
# Discover tools
tools = await session.list_tools()

# Invoke a tool
result = await session.call_tool("add", {"a": 1, "b": 2})

# Read a resource
resource = await session.read_resource("memory://notes/42")
```

## Shutdown

The session ends when either side closes the transport. Clients should send a graceful close notification before disconnecting, giving the server a chance to flush state. Servers should handle abrupt disconnects gracefully. Resources tied to a session (open file handles, database connections) must be released in the finally block.

## Restart Behavior

If a server crashes, the client should detect the failure, log the error with the request that was in flight, decide whether to retry with exponential backoff or fail the operation, and reset the session state on restart. Do not assume the server remembers anything across restarts.
