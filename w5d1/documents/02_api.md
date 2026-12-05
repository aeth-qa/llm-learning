# Tools API

## Defining a Tool

A tool is a function with a typed signature. In the Python SDK, tools are defined using a decorator. The SDK inspects the function signature and docstring to build a JSON Schema automatically. Fields without defaults are required, fields with defaults are optional.

```
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("example")

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two integers and return the result.

    Args:
        a: first operand
        b: second operand
    """
    return a + b
```

## Input Schemas

Every tool exposes a JSON Schema describing its parameters. The schema is generated from type annotations and docstring Args, but can also be specified manually. The schema follows the JSON Schema draft-07 specification.

```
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
```

## Invocation Semantics

When the LLM selects a tool, the client sends a tools/call request. The server may respond with result (successful invocation with content blocks) or error (structured error with code and message). Multiple content blocks can be returned, allowing rich responses that include text, images, and audio.

## Tool Discovery

Before any invocation, the client calls tools/list to discover available tools. The result contains the tool name, description, and input schema. The client caches this list and refreshes it when the server sends a tools/list_changed notification.

```
{
  "tools": [
    {
      "name": "add",
      "description": "Add two integers",
      "inputSchema": {"type": "object", "properties": {}}
    }
  ]
}
```

## Best Practices

Give every tool a precise name and description, because the LLM selects tools based on these strings. Validate inputs server-side even if the schema declares types. Return structured errors rather than exceptions, so the LLM can react. Keep tools focused — a tool that does too much is harder to invoke correctly.
