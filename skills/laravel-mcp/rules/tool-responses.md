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
