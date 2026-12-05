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
