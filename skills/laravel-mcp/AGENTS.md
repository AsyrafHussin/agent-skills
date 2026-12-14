# Laravel MCP - Complete Guide

**Version:** 1.2.0
**Laravel Version:** 13.x
**PHP Version:** 8.3+
**Organization:** Laravel Community
**Date:** December 2026
**Targets:** `laravel/mcp` ^1.0, tested on 1.4 (1.4.0), MCP protocol revision `2026-07-28`

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the crate.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the module.

## Overview

Comprehensive guide for building MCP (Model Context Protocol) servers with Laravel. Contains 9 rules across 5 categories covering server creation, tool development, tool catalogs and progress, prompts, resources, skills, authentication, and testing.

### Key Features

- MCP protocol revision 2026-07-28 (server/discover, stateless requests)
- MCP server creation with web and local transport
- Tool development with JSON input/output schemas
- Tool annotations (IsReadOnly, IsDestructive, IsIdempotent, IsOpenWorld)
- Structured and streaming tool responses
- Searchable tool catalogs (ToolSearch) and Response::progress notifications
- Prompt templates with arguments and validation
- Resources and resource templates with URI patterns
- Embedded resource responses and client extension checks
- Agent Skills from directories or Skill::make
- OAuth 2.1 authentication via Passport
- Rate-limited OAuth dynamic client registration
- Sanctum token-based authentication
- Authorization with request user context
- MCP Inspector for interactive debugging
- Unit tests with assertOk, assertSee, assertHasErrors, structured content and progress assertions

## Categories

This guide is organized into 5 categories:

1. **Servers** (CRITICAL) — Creating and registering MCP servers
2. **Tools** (HIGH) — Building tools with schemas, validation, responses, catalogs, and progress
3. **Prompts, Resources & Skills** (MEDIUM) — Prompt templates, data resources, and Agent Skills
4. **Authentication** (HIGH) — OAuth 2.1, Sanctum, and authorization
5. **Testing** (HIGH) — MCP Inspector and unit tests

### References

- [Laravel MCP Documentation](https://laravel.com/docs/13.x/mcp)
- [Model Context Protocol](https://modelcontextprotocol.io/docs/getting-started/intro)
- [Laravel MCP Repository](https://github.com/laravel/mcp)
- [Laravel MCP Upgrade Guide](https://github.com/laravel/mcp/blob/v1.4.0/UPGRADE.md)

---

title: Create and Register MCP Servers
impact: CRITICAL
impactDescription: Foundation for all MCP client interactions
tags: server, create, register, web, local, routes
---

## Create and Register MCP Servers

**Impact: CRITICAL (Foundation for all MCP client interactions)**

MCP servers expose tools, prompts, and resources to AI clients. Create a server class with `make:mcp-server`, then register it in `routes/ai.php` as a web (HTTP) or local (Artisan CLI) server.

## Bad Example

```php
// Raw HTTP endpoints — no MCP protocol, not discoverable by AI clients
Route::post('/api/weather', function (Request $request) {
    $location = $request->input('location');
    $weather = WeatherService::get($location);

    return response()->json(['weather' => $weather]);
});

// AI clients can't discover this endpoint, its parameters, or its purpose
```

## Good Example

```php
// php artisan make:mcp-server WeatherServer

namespace App\Mcp\Servers;

use App\Mcp\Tools\CurrentWeatherTool;
use App\Mcp\Prompts\DescribeWeatherPrompt;
use App\Mcp\Resources\WeatherGuidelinesResource;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Attributes\Instructions;
use Laravel\Mcp\Server\Attributes\Name;
use Laravel\Mcp\Server\Attributes\Version;

#[Name('Weather Server')]
#[Version('1.0.0')]
#[Instructions('This server provides weather information and forecasts.')]
class WeatherServer extends Server
{
    protected array $tools = [
        CurrentWeatherTool::class,
    ];

    protected array $resources = [
        WeatherGuidelinesResource::class,
    ];

    protected array $prompts = [
        DescribeWeatherPrompt::class,
    ];
}
```

```php
// Register in routes/ai.php (publish with: php artisan vendor:publish --tag=ai-routes)

use App\Mcp\Servers\WeatherServer;
use Laravel\Mcp\Facades\Mcp;

// Web server — accessible via HTTP POST, ideal for remote AI clients
Mcp::web('/mcp/weather', WeatherServer::class);

// With middleware
Mcp::web('/mcp/weather', WeatherServer::class)
    ->middleware(['throttle:mcp']);

// Local server — runs as Artisan command, ideal for local AI assistants
Mcp::local('weather', WeatherServer::class);
```

## Why

- **Discoverable**: AI clients automatically discover tools, prompts, and resources
- **Protocol-compliant**: Follows the MCP specification — works with any MCP client
- **Two transports**: Web (HTTP) for remote clients, local (stdio) for CLI assistants
- **Middleware support**: Apply throttling, auth, and other middleware to web servers
- **Declarative**: PHP attributes configure name, version, and instructions
- **Protocol 2026-07-28**: Since laravel/mcp 1.0 the server speaks revision `2026-07-28`: clients call `server/discover` instead of the `initialize` handshake, every request carries its protocol version and client capabilities in `params._meta`, and web requests must send matching `MCP-Protocol-Version` / `Mcp-Method` / `Mcp-Name` headers. Legacy `initialize` clients (2025-11-25, 2025-06-18, 2025-03-26) still work
- **Stateless**: There are no MCP sessions: `Request::sessionId()`, `MCP-Session-Id`, and the `SessionInitialized` event were removed. Do not keep per-session state in a tool; pass your own identifier through the arguments or `_meta` if you need to correlate calls

Reference: [Laravel MCP — Creating Servers](https://laravel.com/docs/13.x/mcp#creating-servers) · [Upgrade guide — 1.0](https://github.com/laravel/mcp/blob/v1.4.0/UPGRADE.md)

---

title: Create Tools with Schemas and Configuration
impact: HIGH
impactDescription: Expose application functionality to AI clients
tags: tool, create, schema, input, output, validation, di, annotations
---

## Create Tools with Schemas and Configuration

**Impact: HIGH (Expose application functionality to AI clients)**

Tools let AI clients call your application code. Each tool has a description, input schema, optional output schema, validation, dependency injection, and annotations.

## Bad Example

```php
// Tool with no schema — AI client doesn't know what arguments to send
class WeatherTool extends Tool
{
    public function handle(Request $request): Response
    {
        // What arguments does this accept? No schema defined.
        $location = $request->get('location'); // AI client guesses
        return Response::text('Sunny');
    }
}
```

## Good Example

```php
// php artisan make:mcp-tool CurrentWeatherTool

namespace App\Mcp\Tools;

use App\Repositories\WeatherRepository;
use Illuminate\Contracts\JsonSchema\JsonSchema;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Attributes\Description;
use Laravel\Mcp\Server\Tool;

#[Description('Fetches the current weather forecast for a specified location.')]
class CurrentWeatherTool extends Tool
{
    public function __construct(
        protected WeatherRepository $weather,
    ) {}

    public function handle(Request $request): Response
    {
        $validated = $request->validate([
            'location' => 'required|string|max:100',
            'units' => 'in:celsius,fahrenheit',
        ], [
            'location.required' => 'You must specify a location. For example, "New York City" or "Tokyo".',
            'units.in' => 'You must specify either "celsius" or "fahrenheit" for the units.',
        ]);

        $weather = $this->weather->getForecastFor($validated['location']);

        return Response::text("The weather in {$validated['location']} is {$weather}.");
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'location' => $schema->string()
                ->description('The location to get the weather for.')
                ->required(),
            'units' => $schema->string()
                ->enum(['celsius', 'fahrenheit'])
                ->description('Temperature units.')
                ->default('celsius'),
        ];
    }

    public function outputSchema(JsonSchema $schema): array
    {
        return [
            'temperature' => $schema->number()
                ->description('Temperature value')
                ->required(),
            'conditions' => $schema->string()
                ->description('Weather conditions')
                ->required(),
        ];
    }
}
```

```php
// Customize name and title with attributes
use Laravel\Mcp\Server\Attributes\Name;
use Laravel\Mcp\Server\Attributes\Title;

#[Name('get-weather')]
#[Title('Get Weather Forecast')]
#[Description('Fetches the current weather forecast.')]
class CurrentWeatherTool extends Tool { /* ... */ }
```

```php
// Dependency injection — MCP tools are resolved by the container, so you can
// type-hint dependencies in the constructor (above) OR in handle() itself
use App\Repositories\WeatherRepository;

class CurrentWeatherTool extends Tool
{
    public function handle(Request $request, WeatherRepository $weather): Response
    {
        return Response::text($weather->getForecastFor($request->get('location')));
    }
}
```

```php
// Annotations — describe tool behavior to AI clients
use Laravel\Mcp\Server\Tools\Annotations\IsIdempotent;
use Laravel\Mcp\Server\Tools\Annotations\IsReadOnly;
use Laravel\Mcp\Server\Tools\Annotations\IsDestructive;
use Laravel\Mcp\Server\Tools\Annotations\IsOpenWorld;

#[IsReadOnly]
#[IsIdempotent]
class CurrentWeatherTool extends Tool { /* ... */ }

#[IsDestructive]
#[IsOpenWorld]
class DeleteRecordTool extends Tool { /* ... */ }
```

```php
// Conditional registration — show/hide tools based on state
class PremiumWeatherTool extends Tool
{
    public function shouldRegister(Request $request): bool
    {
        return $request?->user()?->subscribed() ?? false;
    }
}
```

```php
// Check what the client declared before relying on it
namespace App\Mcp\Tools;

use Laravel\Mcp\Enums\Extension;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Tool;

class ShowDashboardTool extends Tool
{
    public function handle(Request $request): Response
    {
        // Capabilities use dot notation
        if ($request->clientSupports('sampling.tools')) {
            // ...
        }

        // Extension IDs contain dots, which clientSupports() reads as nesting, so
        // clientSupports('extensions.io.modelcontextprotocol/ui') does not find the extension.
        // Use clientSupportsExtension() (laravel/mcp 1.4+) with the enum or the full ID.
        if ($request->clientSupportsExtension(Extension::Ui)) {
            // ...
        }

        return Response::text('Done.');
    }
}
```

## Why

- **Discoverable**: Input schema tells AI clients exactly what arguments to send
- **Validated**: Laravel validation with clear error messages guides AI clients to fix inputs
- **Type-safe**: Output schema lets AI clients parse structured results
- **Injectable**: Constructor and `handle()` method DI — no manual service resolution. A property such as `$this->weather` only exists if the constructor declares it (this differs from Laravel AI SDK tools, whose `handle()` accepts only the request)
- **Annotated**: Annotations help AI clients understand side effects before calling

Reference: [Laravel MCP — Tools](https://laravel.com/docs/13.x/mcp#tools)

---

title: Tool Responses
impact: HIGH
impactDescription: Return text, errors, structured data, and streaming content from tools
tags: tool, response, text, error, structured, streaming, image, audio, embedded-resource
---

## Tool Responses

**Impact: HIGH (Return text, errors, structured data, and streaming content from tools)**

Tools return `Response` instances with multiple content types: text, errors, images, audio, embedded resources, structured data, and streaming generators.

## Bad Example

```php
// Returning raw strings — no protocol compliance, no error handling
class WeatherTool extends Tool
{
    public function handle(Request $request): string
    {
        // Wrong return type, no error handling
        return 'Sunny, 72°F';
    }
}
```

## Good Example

```php
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;

// Text response
public function handle(Request $request): Response
{
    return Response::text('Weather Summary: Sunny, 72°F');
}
```

```php
// Error response — $this->weather comes from constructor injection
use App\Repositories\WeatherRepository;

public function __construct(
    protected WeatherRepository $weather,
) {}

public function handle(Request $request): Response
{
    if (! $this->weather->isAvailable()) {
        return Response::error('Unable to fetch weather data. Please try again.');
    }

    return Response::text($this->weather->get($request->get('location')));
}
```

```php
// Image and audio responses
public function handle(Request $request): Response
{
    return Response::image(
        file_get_contents(storage_path('weather/radar.png')),
        'image/png'
    );
}

// From filesystem disk — MIME type auto-detected
return Response::fromStorage('weather/radar.png');
return Response::fromStorage('weather/radar.png', disk: 's3');
```

```php
// Multiple content responses
public function handle(Request $request): array
{
    return [
        Response::text('Weather Summary: Sunny, 72°F'),
        Response::text("**Forecast**\n- Morning: 65°F\n- Afternoon: 78°F"),
    ];
}
```

```php
// Embedded resource (laravel/mcp 1.4+): the client gets the resource's URI, MIME type,
// annotations and contents in the response, without a separate resources/read call
namespace App\Mcp\Tools;

use App\Mcp\Resources\OrderResource;
use App\Mcp\Resources\ReturnPolicyResource;
use Illuminate\Contracts\JsonSchema\JsonSchema;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Tool;

class CheckReturnTool extends Tool
{
    public function handle(Request $request): array
    {
        ['order_id' => $orderId] = $request->validate([
            'order_id' => ['required', 'integer:strict'],
        ]);
        $report = "# Return check\n\nOrder {$orderId} can be returned.";

        return [
            Response::text('The order can be returned.'),

            // A resource class; `annotations` is merged over the resource's own annotations
            Response::embeddedResource(ReturnPolicyResource::class, annotations: ['priority' => 0.9]),

            // A resource template (shop://orders/{orderId}): pass its variables
            Response::embeddedResource(OrderResource::class, ['orderId' => $orderId]),

            // Text (or Response::blob()) with no resource class: give it a URI and an optional MIME type
            Response::text($report)->asResource("file:///reports/returns-{$orderId}.md", 'text/markdown'),
        ];
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'order_id' => $schema->integer()->required(),
        ];
    }
}
```

`embeddedResource()` calls the resource's `handle()` with a new request. That request carries the resource URI and the template variables read back from it as strings (here `orderId`), not the tool's arguments; the authenticated user is the same. It does not check the resource's `shouldRegister()`, and the resource does not have to be registered on the server, so a tool that embeds a restricted resource must check access itself. If the resource returns `Response::error()`, the embedded response is an error. Passing variables for a resource that is not a template throws `InvalidArgumentException`, which a tool call returns as an error result.

```php
// Structured response — parseable data for AI clients
public function handle(Request $request): Response
{
    return Response::structured([
        'temperature' => 22.5,
        'conditions' => 'Partly cloudy',
        'humidity' => 65,
    ]);
}

// Structured with custom text
return Response::make(
    Response::text('Weather is 22.5°C and sunny')
)->withStructuredContent([
    'temperature' => 22.5,
    'conditions' => 'Sunny',
]);
```

```php
// Streaming response — for long-running operations
use Generator;

public function handle(Request $request): Generator
{
    $locations = $request->array('locations');

    foreach ($locations as $index => $location) {
        yield Response::notification('processing/progress', [
            'current' => $index + 1,
            'total' => count($locations),
            'location' => $location,
        ]);

        yield Response::text($this->forecastFor($location));
    }
}
```

```php
// Metadata on responses
public function handle(Request $request): Response
{
    return Response::text('Sunny, 72°F')
        ->withMeta(['source' => 'weather-api', 'cached' => true]);
}

// Result-level metadata
return Response::make(
    Response::text('Sunny, 72°F')
)->withMeta(['request_id' => '12345']);
```

## Why

- **Protocol-compliant**: `Response` class handles MCP serialization correctly
- **Multiple formats**: Text, images, audio, structured data — all through one API
- **Embedded resources**: Send a resource's contents with the answer instead of a link the client has to read
- **Streaming**: Generators enable progress updates for long-running tools
- **Structured**: AI clients can parse structured responses programmatically
- **Metadata**: Attach source, caching, and tracking info to responses

Reference: [Laravel MCP — Tool Responses](https://laravel.com/docs/13.x/mcp#tool-responses)

---

title: Searchable Tool Catalogs and Progress Notifications
impact: MEDIUM
impactDescription: Keep large servers small in the client's context and report progress the standard way
tags: tool, catalog, tool-search, progress, streaming, notifications
---

## Searchable Tool Catalogs and Progress Notifications

**Impact: MEDIUM (Keep large servers small in the client's context and report progress the standard way)**

A server that advertises dozens of tools fills the AI client's context with schemas it rarely needs. Put the less common tools in a searchable catalog with `ToolSearch`: the client sees only `search_tools` and `execute_tools` for them. For long-running tools, yield `Response::progress()` so clients receive standard `notifications/progress` messages instead of a custom notification method they do not understand.

## Bad Example

```php
// Every tool advertised up front — each schema costs client context on every request
class SupportServer extends Server
{
    protected array $tools = [
        LookupOrderTool::class,
        CreateTicketTool::class,
        RefundHistoryTool::class,
        ShippingCarriersTool::class,
        InvoicePdfTool::class,
        // ...30 more rarely used tools
    ];
}

// Custom notification method for progress — generic MCP clients ignore it
public function handle(Request $request): Generator
{
    foreach ($request->array('invoices') as $index => $invoice) {
        yield Response::notification('invoices/progress', ['done' => $index + 1]);
        $this->export($invoice);
    }

    yield Response::text('Export finished.');
}
```

## Good Example

```php
namespace App\Mcp\Servers;

use App\Mcp\Tools\CreateTicketTool;
use App\Mcp\Tools\ExportInvoicesTool;
use App\Mcp\Tools\InvoicePdfTool;
use App\Mcp\Tools\LookupOrderTool;
use App\Mcp\Tools\RefundHistoryTool;
use App\Mcp\Tools\ShippingCarriersTool;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Tools\ToolSearch;

class SupportServer extends Server
{
    protected array $tools = [
        // Advertised directly: the tools most conversations need
        LookupOrderTool::class,
        CreateTicketTool::class,
        ExportInvoicesTool::class,   // a tool must be registered for tests and clients to call it

        // Found through search_tools and run through execute_tools
        ToolSearch::class => [
            RefundHistoryTool::class,
            ShippingCarriersTool::class,
            InvoicePdfTool::class,
        ],
    ];
}
```

```php
// config/mcp.php — limits for one execute_tools call (defaults shown)
'tool_search' => [
    'max_tool_calls' => 10,
    'max_output_bytes' => 65_536,
],
```

```php
// Standard progress notifications from a streaming tool
namespace App\Mcp\Tools;

use Generator;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Tool;

class ExportInvoicesTool extends Tool
{
    public function handle(Request $request): Generator
    {
        $invoices = $request->array('invoices');

        foreach ($invoices as $index => $invoice) {
            yield Response::progress(
                $index + 1,
                total: count($invoices),
                message: "Exporting invoice {$invoice}...",
            );

            $this->export($invoice);
        }

        yield Response::text('Export finished.');
    }

    protected function export(string $invoice): void
    {
        // ...
    }
}
```

```php
// Test the emitted progress
$response = SupportServer::tool(ExportInvoicesTool::class, ['invoices' => ['INV-1', 'INV-2']]);

$response
    ->assertOk()
    ->assertSentProgress(1, total: 2, message: 'Exporting invoice INV-1...')
    ->assertSentProgress(2, total: 2);
```

## Why

- **Smaller context**: Catalog tools are not listed up front; the client searches them by name, description, and input schema only when needed
- **Same rules**: Conditional registration (`shouldRegister()`) still applies when catalog tools are searched or executed
- **Bounded execution**: `mcp.tool_search.max_tool_calls` and `max_output_bytes` cap what one `execute_tools` call can run and return
- **Standard progress**: `Response::progress()` emits `notifications/progress` with the request's `_meta.progressToken` attached; if the client sent no token, the notifications are omitted, so never rely on them for results
- **Web streaming**: On `Mcp::web` servers a generator opens an SSE stream and sends each yielded message as an event

Reference: [Laravel MCP — Searchable Tool Catalogs](https://laravel.com/docs/13.x/mcp#searchable-tool-catalogs) · [Streaming Responses](https://laravel.com/docs/13.x/mcp#streaming-responses)

---

title: Create Prompts with Arguments
impact: MEDIUM
impactDescription: Reusable prompt templates for AI clients
tags: prompt, create, arguments, validation, response
---

## Create Prompts with Arguments

**Impact: MEDIUM (Reusable prompt templates for AI clients)**

Prompts are reusable templates that AI clients can invoke with arguments. They provide a standardized way to structure common queries.

## Bad Example

```php
// Hardcoded prompt in a tool — not reusable, not discoverable
class WeatherTool extends Tool
{
    public function handle(Request $request): Response
    {
        // Prompt logic mixed into tool — should be a separate prompt
        $tone = $request->get('tone', 'formal');
        $systemMessage = "Describe the weather in a {$tone} tone.";

        return Response::text($systemMessage);
    }
}
```

## Good Example

```php
// php artisan make:mcp-prompt DescribeWeatherPrompt

namespace App\Mcp\Prompts;

use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Attributes\Description;
use Laravel\Mcp\Server\Prompt;
use Laravel\Mcp\Server\Prompts\Argument;

#[Description('Generates a natural-language weather description in a given tone.')]
class DescribeWeatherPrompt extends Prompt
{
    public function arguments(): array
    {
        return [
            new Argument(
                name: 'tone',
                description: 'The tone to use (e.g., formal, casual, humorous).',
                required: true,
            ),
        ];
    }

    public function handle(Request $request): array
    {
        $validated = $request->validate([
            'tone' => 'required|string|max:50',
        ], [
            'tone.*' => 'Specify a tone like "formal", "casual", or "humorous".',
        ]);

        $tone = $validated['tone'];

        return [
            Response::text("You are a weather assistant. Describe the weather in a {$tone} tone.")->asAssistant(),
            Response::text('What is the current weather in New York City?'),
        ];
    }
}
```

```php
// Register in server
class WeatherServer extends Server
{
    protected array $prompts = [
        DescribeWeatherPrompt::class,
    ];
}
```

```php
// Customize name and title
use Laravel\Mcp\Server\Attributes\Name;
use Laravel\Mcp\Server\Attributes\Title;

#[Name('weather-assistant')]
#[Title('Weather Assistant Prompt')]
#[Description('Generates a weather description.')]
class DescribeWeatherPrompt extends Prompt { /* ... */ }
```

```php
// Dependency injection in prompts
use App\Repositories\WeatherRepository;

class DescribeWeatherPrompt extends Prompt
{
    public function __construct(
        private readonly WeatherRepository $weather,
    ) {}

    public function handle(Request $request, WeatherRepository $weather): Response
    {
        $isAvailable = $weather->isServiceAvailable();
        // ...
    }
}
```

```php
// Conditional prompt registration
class PremiumWeatherPrompt extends Prompt
{
    public function shouldRegister(Request $request): bool
    {
        return $request?->user()?->subscribed() ?? false;
    }
}
```

## Why

- **Reusable**: Define prompt templates once, invoke from any AI client
- **Typed arguments**: Arguments have names, descriptions, and required flags
- **Validated**: Laravel validation with clear error messages
- **Multi-message**: Return system and user messages with `asAssistant()`
- **Conditional**: Show/hide prompts based on user state or subscription

Reference: [Laravel MCP — Prompts](https://laravel.com/docs/13.x/mcp#prompts)

---

title: Create Resources and Resource Templates
impact: MEDIUM
impactDescription: Expose data and documents for AI client context
tags: resource, create, template, uri, mime, blob
---

## Create Resources and Resource Templates

**Impact: MEDIUM (Expose data and documents for AI client context)**

Resources provide data that AI clients read as context. Static resources have fixed URIs; resource templates use URI patterns with variables for dynamic content.

## Bad Example

```php
// Exposing data through tools instead of resources
// Tools are for actions — resources are for data
class GetGuidelinesTool extends Tool
{
    public function handle(Request $request): Response
    {
        // This is read-only data, not an action — should be a resource
        return Response::text(file_get_contents(storage_path('guidelines.md')));
    }
}
```

## Good Example

```php
// php artisan make:mcp-resource WeatherGuidelinesResource

namespace App\Mcp\Resources;

use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Attributes\Description;
use Laravel\Mcp\Server\Attributes\MimeType;
use Laravel\Mcp\Server\Attributes\Uri;
use Laravel\Mcp\Server\Resource;

#[Description('Comprehensive guidelines for using the Weather API.')]
#[Uri('weather://resources/guidelines')]
#[MimeType('text/plain')]
class WeatherGuidelinesResource extends Resource
{
    public function handle(Request $request): Response
    {
        $guidelines = file_get_contents(storage_path('weather/guidelines.md'));

        return Response::text($guidelines);
    }
}
```

```php
// Register in server
class WeatherServer extends Server
{
    protected array $resources = [
        WeatherGuidelinesResource::class,
    ];
}
```

```php
// Resource template — dynamic URIs with variables
use Illuminate\Support\Facades\Storage;
use Laravel\Mcp\Server\Contracts\HasUriTemplate;
use Laravel\Mcp\Support\UriTemplate;

#[Description('Access user files by ID')]
#[MimeType('text/plain')]
class UserFileResource extends Resource implements HasUriTemplate
{
    public function uriTemplate(): UriTemplate
    {
        return new UriTemplate('file://users/{userId}/files/{fileId}');
    }

    public function handle(Request $request): Response
    {
        $userId = $request->get('userId');
        $fileId = $request->get('fileId');

        $content = Storage::get("users/{$userId}/files/{$fileId}");

        return Response::text($content);
    }
}
```

```php
// Blob response for binary content (images, PDFs)
#[MimeType('image/png')]
class WeatherRadarResource extends Resource
{
    public function handle(Request $request): Response
    {
        return Response::blob(file_get_contents(storage_path('weather/radar.png')));
    }
}
```

```php
// Resource annotations
use Laravel\Mcp\Enums\Role;
use Laravel\Mcp\Server\Annotations\Audience;
use Laravel\Mcp\Server\Annotations\LastModified;
use Laravel\Mcp\Server\Annotations\Priority;

#[Audience(Role::User)]
#[LastModified('2026-01-12T15:00:58Z')]
#[Priority(0.9)]
class UserDashboardResource extends Resource { /* ... */ }
```

```php
// Conditional registration
class PremiumDataResource extends Resource
{
    public function shouldRegister(Request $request): bool
    {
        return $request?->user()?->subscribed() ?? false;
    }
}
```

## Why

- **Semantic**: Resources are data, tools are actions — AI clients understand the difference
- **Templates**: URI patterns enable dynamic resources without defining each one individually
- **Typed**: MIME type tells AI clients how to interpret the content
- **Annotated**: Priority and audience hints help AI clients choose relevant resources
- **Conditional**: Show resources based on auth state or subscription

Reference: [Laravel MCP — Resources](https://laravel.com/docs/13.x/mcp#resources)

---

title: Serve Agent Skills from an MCP Server
impact: MEDIUM
impactDescription: An invalid skill is left out of the list and only reported to the log
tags: skill, skills, skill-make, make-mcp-skill, extension, resources
---

## Serve Agent Skills from an MCP Server

**Impact: MEDIUM (An invalid skill is left out of the list and only reported to the log)**

Since laravel/mcp 1.3, a server can serve [Agent Skills](https://agentskills.io/specification) through the MCP Skills extension (`io.modelcontextprotocol/skills`). Clients find them with `skills/list` and `skills/get`, and read their files with `resources/read`. A skill comes from a directory holding a `SKILL.md`, or since 1.4 from `Skill::make()` with its contents.

Laravel MCP checks every skill when it builds the list. A skill that fails the check is passed to `report()` (by default, the log) and not served: `skills/list` and `resources/list` leave it out, and `skills/get` and `resources/read` do not return it. Common causes:

- the `name` is not lowercase letters or digits in hyphen-separated groups, or is longer than 64 characters
- the `name` does not match the directory name
- the directory or its `SKILL.md` does not exist
- `SKILL.md` does not start with a YAML frontmatter block, or the YAML does not parse
- the `description` is missing, not a string, or longer than 1024 characters (`compatibility` and `metadata` are checked too)
- a custom `#[Uri]` does not end in `/{name}/SKILL.md`
- the skill has more than 512 files or more than 16 MiB
- another skill already uses the same URI (the later one is dropped)

## Bad Example

```php
use App\Models\SkillRecord;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Skill;

class ProjectServer extends Server
{
    protected array $skills = [
        // resources/skills/returns/SKILL.md says `name: handle-returns`.
        // The name does not match the directory, so this skill is left out.
        'skills/returns',
    ];

    protected function boot(): void
    {
        // A title such as "Handle Returns" is not a valid skill name,
        // so each of these skills is left out too.
        foreach (SkillRecord::all() as $record) {
            $this->skills[] = Skill::make(
                name: $record->title,
                description: $record->description,
                instructions: $record->instructions,
            );
        }
    }
}
```

## Good Example

`resources/skills/handle-returns/SKILL.md`, with the policy in `resources/skills/handle-returns/references/policy.md`:

```markdown
---
name: handle-returns
description: Decide whether an order can be returned. Use when a customer asks to return an item.
---

# Handle Returns

Read [the policy](references/policy.md) before you answer.
```

```php
use App\Mcp\Skills\ReleaseChecklist;
use App\Models\SkillRecord;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Skill;

class ProjectServer extends Server
{
    protected array $skills = [
        'skills/handle-returns',      // relative paths resolve from resource_path()
        ReleaseChecklist::class,      // php artisan make:mcp-skill ReleaseChecklist
    ];

    protected function boot(): void
    {
        // $skills is read after boot() runs. Add to the list rather than assigning
        // a new array, which would drop the skills declared above.
        $this->skills = [
            ...$this->skills,
            ...SkillRecord::query()
                ->where('published', true)
                ->get()
                ->map(fn (SkillRecord $record) => Skill::make(
                    name: $record->slug,
                    description: $record->description,
                    instructions: $record->instructions,
                    files: [
                        'references/policy.md' => $record->policy,
                    ],
                ))
                ->all(),
        ];
    }
}
```

```php
// Validate the slug when the record is saved, so every stored skill has a valid name
$request->validate([
    'slug' => ['required', 'string', 'max:64', 'regex:/\A[a-z0-9]+(?:-[a-z0-9]+)*\z/', 'unique:skill_records'],
    'description' => ['required', 'string', 'max:1024'],
]);
```

```php
// A skill class can hide itself. shouldRegister() is resolved through the container,
// and a hidden skill is left out of skills/list, skills/get, resources/list and resources/read.
namespace App\Mcp\Skills;

use Laravel\Mcp\Request;
use Laravel\Mcp\Server\Attributes\Uri;
use Laravel\Mcp\Server\Skill;

#[Uri('skill://engineering/release-checklist/SKILL.md')] // default: skill://{name}/SKILL.md
class ReleaseChecklist extends Skill
{
    public function path(): string
    {
        return 'skills/release-checklist';
    }

    public function shouldRegister(Request $request): bool
    {
        return $request->user()?->can('prepare-releases') ?? false;
    }
}
```

```php
// Pest: the server only reports an invalid skill, so check each skill in a test.
// files() and uri() throw InvalidArgumentException when this skill is invalid on its own.
// A duplicate URI is only found when the server builds the whole list.
use App\Mcp\Skills\ReleaseChecklist;

test('release checklist skill is valid', function () {
    $skill = new ReleaseChecklist;

    expect($skill->files())->toContain('SKILL.md'); // a symlinked SKILL.md is not in files()
    expect($skill->uri())->toBe('skill://engineering/release-checklist/SKILL.md');
});
```

## Why

- **Left out, not an error**: An invalid skill only reaches `report()`, so the client sees fewer skills. Validate stored names when they are saved, and test skill classes with `files()` and `uri()`.
- **Name and directory**: The `name` in `SKILL.md` must equal the directory name. `Skill::make()` writes the frontmatter from `name` and `description`, and its generated `SKILL.md` replaces a `SKILL.md` key in `files`.
- **Discovery**: Only `SKILL.md` is listed in `resources/list`. The other files are read through `resources/read`. Dotfiles and symbolic links in a skill directory are not served, so keep `SKILL.md` a regular file.
- **Capability**: A non-empty `$skills` makes the server advertise the skills extension and the `resources` capability.
- **Hiding**: A skill class hides itself with `shouldRegister()`. A `Skill::make()` skill has no such method, so leave it out of the list in `boot()`.

Reference: [Laravel MCP — Skills](https://laravel.com/docs/13.x/mcp#skills)

---

title: Protect MCP Servers with Authentication
impact: HIGH
impactDescription: Secure MCP servers from unauthorized AI client access
tags: auth, oauth, sanctum, passport, authorization, middleware
---

## Protect MCP Servers with Authentication

**Impact: HIGH (Secure MCP servers from unauthorized AI client access)**

Protect web MCP servers with OAuth 2.1 (Passport), Sanctum tokens, or custom middleware. Use `$request->user()` for authorization within tools and resources.

## Bad Example

```php
// Unprotected MCP server — anyone can call your tools
Mcp::web('/mcp/admin', AdminServer::class);
// No auth middleware — all tools are publicly accessible
```

## Good Example

```php
// OAuth 2.1 with Passport — recommended for MCP specification compliance
use App\Mcp\Servers\WeatherServer;
use Illuminate\Support\Facades\Route;
use Laravel\Mcp\Facades\Mcp;

// Register OAuth discovery and client registration routes. Dynamic client
// registration is public by design (RFC 7591) and every call creates an OAuth
// client row, so rate-limit it...
Route::middleware('throttle:10,1')->group(function () {
    Mcp::oauthRoutes();
});

// ...or turn registration off when your clients are registered ahead of time
// Mcp::oauthRoutes(registration: false);

// Protect server with Passport auth
Mcp::web('/mcp/weather', WeatherServer::class)
    ->middleware('auth:api');
```

```php
// Sanctum — simpler, token-based authentication
Mcp::web('/mcp/weather', WeatherServer::class)
    ->middleware('auth:sanctum');

// AI clients send: Authorization: Bearer <token>
```

```php
// Custom middleware for custom token auth
Mcp::web('/mcp/weather', WeatherServer::class)
    ->middleware(['custom-api-auth', 'throttle:mcp']);
```

```php
// Authorization inside tools — check user permissions
use App\Repositories\WeatherRepository;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;

// WeatherRepository is injected into handle() by the container
public function handle(Request $request, WeatherRepository $weather): Response
{
    if (! $request->user()->can('read-weather')) {
        return Response::error('Permission denied.');
    }

    return Response::text($weather->get($request->get('location')));
}
```

```php
// Passport authorization view setup (AppServiceProvider::boot)
use Laravel\Passport\Passport;

public function boot(): void
{
    Passport::authorizationView(function ($parameters) {
        return view('mcp.authorize', $parameters);
    });
}

// Publish the view:
// php artisan vendor:publish --tag=mcp-views
```

## Why

- **MCP spec compliance**: OAuth 2.1 is the documented MCP authentication mechanism
- **Throttle registration**: The dynamic client registration route from `Mcp::oauthRoutes()` is unauthenticated and writes a new OAuth client per call; wrap it in `throttle` or pass `registration: false`
- **Sanctum fallback**: Use Sanctum if Passport is not already installed
- **Middleware**: Apply throttling, CORS, and custom middleware alongside auth
- **Authorization**: `$request->user()->can()` for fine-grained tool access control
- **Per-tool control**: Return `Response::error()` for unauthorized actions

Reference: [Laravel MCP — Authentication](https://laravel.com/docs/13.x/mcp#authentication) · [Rate Limiting OAuth Routes](https://laravel.com/docs/13.x/mcp#rate-limiting-oauth-routes)

---

title: Test MCP Servers with Inspector and Unit Tests
impact: HIGH
impactDescription: Verify MCP tools, prompts, and resources work correctly
tags: testing, inspector, unit-test, assert, tool, prompt, resource
---

## Test MCP Servers with Inspector and Unit Tests

**Impact: HIGH (Verify MCP tools, prompts, and resources work correctly)**

Use the MCP Inspector for interactive debugging and write unit tests with assertions for tools, prompts, and resources.

## Bad Example

```php
// Testing MCP tools by making raw HTTP calls — fragile and verbose
test('weather tool works', function () {
    // Since laravel/mcp 1.0 (protocol revision 2026-07-28) every Mcp::web route runs
    // ValidateMcpHeaders: a modern request must carry protocol metadata in params._meta
    // AND matching MCP-Protocol-Version, Mcp-Method and Mcp-Name headers, or it gets
    // HTTP 400 with JSON-RPC error -32020. Hand-built payloads like this drift out of date.
    $response = $this->postJson('/mcp/weather', [
        'jsonrpc' => '2.0',
        'method' => 'tools/call',
        'params' => ['name' => 'current-weather', 'arguments' => ['location' => 'NYC']],
        'id' => 1,
    ]);

    // Manual JSON-RPC parsing — error-prone
    $this->assertTrue($response->json('result.content.0.text') !== null);
});
```

## Good Example

```bash
# MCP Inspector — interactive testing and debugging
php artisan mcp:inspector mcp/weather    # Web server
php artisan mcp:inspector weather        # Local server named "weather"
```

```php
// Pest — test a tool
use App\Mcp\Servers\WeatherServer;
use App\Mcp\Tools\CurrentWeatherTool;

test('weather tool returns forecast', function () {
    $response = WeatherServer::tool(CurrentWeatherTool::class, [
        'location' => 'New York City',
        'units' => 'fahrenheit',
    ]);

    $response
        ->assertOk()
        ->assertSee('New York City');
});
```

```php
// PHPUnit — test a tool
use App\Mcp\Servers\WeatherServer;
use App\Mcp\Tools\CurrentWeatherTool;

class WeatherToolTest extends TestCase
{
    public function test_weather_tool_returns_forecast(): void
    {
        $response = WeatherServer::tool(CurrentWeatherTool::class, [
            'location' => 'New York City',
            'units' => 'fahrenheit',
        ]);

        $response
            ->assertOk()
            ->assertSee('The current weather in New York City is 72°F and sunny.');
    }
}
```

```php
// Test prompts and resources
$response = WeatherServer::prompt(DescribeWeatherPrompt::class, [
    'tone' => 'casual',
]);
$response->assertOk()->assertSee('casual');

$response = WeatherServer::resource(WeatherGuidelinesResource::class);
$response->assertOk();
```

```php
// Test as authenticated user
$response = WeatherServer::actingAs($user)->tool(
    CurrentWeatherTool::class,
    ['location' => 'NYC'],
);
$response->assertOk();

// Simulate a client that advertises capabilities (none by default)
$response = WeatherServer::withClientCapabilities([
    'sampling' => ['tools' => []],
])->tool(CurrentWeatherTool::class);
```

```php
// Structured content assertions (full set from laravel/mcp 1.2); paths use "dot" notation
$response = WeatherServer::tool(ForecastTool::class, ['locations' => ['New York City', 'Boston']]);

$response
    ->assertStructuredContentCount(2, 'data')
    ->assertStructuredContentPath('data.0.location', 'New York City')
    ->assertStructuredContentPath('data.0.temperature', fn (int $temperature): bool => $temperature > 70)
    ->assertStructuredContentStructure([
        'data' => [
            '*' => ['location', 'temperature'],
        ],
    ]);
```

```php
// Available assertions
$response->assertOk();                          // No errors
$response->assertHasErrors();                   // Has errors
$response->assertHasErrors(['Something went wrong.']);
$response->assertHasNoErrors();
$response->assertSee('expected text');           // Contains text
$response->assertName('current-weather');        // Tool name
$response->assertTitle('Current Weather Tool');  // Tool title
$response->assertDescription('Fetches...');      // Tool description

// Streaming notification assertions
$response->assertSentNotification('processing/progress', [
    'step' => 1,
    'total' => 5,
]);
$response->assertNotificationCount(5);

// Standard progress notifications from Response::progress (laravel/mcp 1.2.1+)
$response
    ->assertSentProgress(1, total: 2, message: 'Importing report.csv...')
    ->assertSentProgress(2, total: 2);

// JSON-RPC error code (and optional error data)
$response->assertErrorCode(-32602);

// Debug — inspect raw response
$response->dd();
$response->dump();
```

## Why

- **Inspector**: Interactive UI to test tools, prompts, and resources without writing code
- **First-class assertions**: `assertOk()`, `assertSee()`, `assertHasErrors()` — clean and readable
- **Protocol-proof**: `Server::tool()` / `prompt()` / `resource()` build valid requests for you; raw `postJson()` JSON-RPC must track the `_meta` fields and MCP headers that `ValidateMcpHeaders` checks since 1.0
- **Structured output**: `assertStructuredContent*()` checks paths, counts, and shape instead of matching JSON text
- **Auth testing**: `actingAs()` tests authorization logic in tools and resources
- **Streaming**: Assert notifications sent during long-running tool operations
- **Metadata**: Assert tool name, title, and description match expectations

Reference: [Laravel MCP — Testing](https://laravel.com/docs/13.x/mcp#testing-servers)

---

## How to Use This Guide

1. **For AI Agents**: Reference specific rules by category and rule name when generating or reviewing code
2. **For Developers**: Use as a comprehensive reference for Laravel MCP best practices
3. **For Code Review**: Check implementations against these patterns
4. **For Testing**: Use MCP Inspector and unit test patterns to verify all MCP primitives
