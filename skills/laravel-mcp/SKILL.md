---
name: laravel-mcp
description: Laravel MCP server development. Use when building MCP servers, tools, prompts, resources, or skills for AI client integration. Triggers on tasks involving laravel/mcp, MCP tools, MCP prompts, MCP resources, MCP skills, or AI client protocols. Not for Laravel for Rust or Laravel for Go apps (laravel-rust crate, go.laravel.com module).
license: MIT
metadata:
  author: Laravel Community
  version: "1.2.0"
  laravelVersion: "13.x"
  phpVersion: "8.3+"
---

# Laravel MCP

Comprehensive guide for building MCP (Model Context Protocol) servers with Laravel. Contains 9 rules across 5 categories for exposing tools, prompts, resources, and skills to AI clients.

**Version 1.2.0 (December 2026).** Targets `laravel/mcp` ^1.0, tested on 1.4 (1.4.0), MCP protocol revision `2026-07-28` (`server/discover`, no sessions; legacy `initialize` clients still served).

## When to Apply

Reference these guidelines when:
- Creating MCP servers (web or local)
- Building tools that AI clients can call
- Defining prompts for reusable AI interactions
- Exposing resources for AI context
- Serving Agent Skills from a server
- Protecting MCP servers with OAuth or Sanctum
- Testing MCP servers, tools, prompts, and resources
- Servers with many tools (searchable catalogs) or long-running tools (progress)

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the crate.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the module.

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Servers | CRITICAL | `server-` |
| 2 | Tools | HIGH | `tool-` |
| 3 | Prompts, Resources & Skills | MEDIUM | `prompt-`, `resource-`, `skill-` |
| 4 | Authentication | HIGH | `auth-` |
| 5 | Testing | HIGH | `test-` |

## Quick Reference

### 1. Servers (CRITICAL)

- `server-create-register` - Create and register web or local MCP servers; protocol 2026-07-28, stateless (no `sessionId()`)

### 2. Tools (HIGH)

- `tool-create` - Create tools with input/output schemas, constructor or `handle()` DI, and annotations
- `tool-responses` - Text, error, embedded resource, structured, streaming, and multi-content responses
- `tool-catalog-progress` - `ToolSearch` catalogs (`search_tools` / `execute_tools`) and `Response::progress()`

### 3. Prompts, Resources & Skills (MEDIUM)

- `prompt-create` - Create prompts with arguments, validation, and responses
- `resource-create` - Create resources and resource templates with URI patterns
- `skill-serve` - Serve Agent Skills from directories or `Skill::make()`; an invalid skill is left out and only reported to the log

### 4. Authentication (HIGH)

- `auth-protect` - Protect servers with OAuth 2.1, Sanctum, or custom auth; throttle `Mcp::oauthRoutes()`

### 5. Testing (HIGH)

- `test-unit` - MCP Inspector, `Server::tool()` unit tests, structured content and progress assertions (not raw JSON-RPC)

## Essential Patterns

### Creating an MCP Server

```php
<?php

namespace App\Mcp\Servers;

use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Attributes\Instructions;
use Laravel\Mcp\Server\Attributes\Name;
use Laravel\Mcp\Server\Attributes\Version;

#[Name('Weather Server')]
#[Version('1.0.0')]
#[Instructions('This server provides weather information.')]
class WeatherServer extends Server
{
    protected array $tools = [
        CurrentWeatherTool::class,
    ];

    protected array $resources = [];

    protected array $prompts = [];
}
```

### Registering in routes/ai.php

```php
use App\Mcp\Servers\WeatherServer;
use Laravel\Mcp\Facades\Mcp;

Mcp::web('/mcp/weather', WeatherServer::class);
Mcp::local('weather', WeatherServer::class);
```

### Creating a Tool

```php
<?php

namespace App\Mcp\Tools;

use Illuminate\Contracts\JsonSchema\JsonSchema;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Attributes\Description;
use Laravel\Mcp\Server\Tool;

#[Description('Fetches the current weather for a location.')]
class CurrentWeatherTool extends Tool
{
    public function handle(Request $request): Response
    {
        $location = $request->get('location');

        return Response::text("The weather in {$location} is sunny, 72°F.");
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'location' => $schema->string()
                ->description('The location to get the weather for.')
                ->required(),
        ];
    }
}
```

## How to Use

Read individual rule files for detailed explanations and code examples.

Each rule file contains:
- YAML frontmatter with metadata (title, impact, tags)
- Brief explanation of why it matters
- Bad Example with explanation
- Good Example with explanation
- Laravel 13 and PHP 8.3 specific context and references

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
