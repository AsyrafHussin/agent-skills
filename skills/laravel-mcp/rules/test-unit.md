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
