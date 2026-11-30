---
title: Create Custom Tools
impact: HIGH
impactDescription: Give agents abilities beyond text generation
tags: tool, create, schema, handle, agent
---

## Create Custom Tools

**Impact: HIGH (Give agents abilities beyond text generation)**

Tools let agents call your application code — generate random numbers, query databases, send emails. Each tool has a description, input schema, and handle method.

## Bad Example

```php
// Putting tool logic inside the agent — unstructured and untestable
class SalesCoach implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        // Trying to describe tools in prose — model can't actually call them
        return 'You are a sales coach. When asked for random numbers, generate one between 1-100.';
    }
}
```

## Good Example

```php
// php artisan make:tool RandomNumberGenerator

namespace App\Ai\Tools;

use Illuminate\Contracts\JsonSchema\JsonSchema;
use Laravel\Ai\Contracts\Tool;
use Laravel\Ai\Tools\Request;
use Stringable;

class RandomNumberGenerator implements Tool
{
    public function description(): Stringable|string
    {
        return 'Generate a cryptographically secure random number within a range.';
    }

    public function handle(Request $request): Stringable|string
    {
        return (string) random_int($request['min'], $request['max']);
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'min' => $schema->integer()->min(0)->required(),
            'max' => $schema->integer()->required(),
        ];
    }
}
```

```php
// Register tools on an agent
use App\Ai\Tools\GetWeather;
use App\Ai\Tools\RandomNumberGenerator;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Contracts\HasTools;
use Laravel\Ai\Promptable;

class SalesCoach implements Agent, HasTools
{
    use Promptable;

    public function instructions(): string
    {
        return 'You are a sales coach.';
    }

    public function tools(): iterable
    {
        return [
            new RandomNumberGenerator,
            app(GetWeather::class), // resolved by the container so its constructor dependencies are injected
        ];
    }
}
```

```php
// Tool with dependencies — inject them through the constructor only
namespace App\Ai\Tools;

use App\Repositories\WeatherRepository;
use Illuminate\Contracts\JsonSchema\JsonSchema;
use Laravel\Ai\Contracts\Tool;
use Laravel\Ai\Tools\Request;
use Stringable;

class GetWeather implements Tool
{
    public function __construct(
        private readonly WeatherRepository $weather,
    ) {}

    public function description(): Stringable|string
    {
        return 'Get current weather for a location.';
    }

    // The Tool contract is handle(Request $request): Stringable|string; an extra
    // parameter here would be an incompatible signature (fatal error)
    public function handle(Request $request): Stringable|string
    {
        return $this->weather->getForecastFor($request['location']);
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'location' => $schema->string()
                ->description('City name or coordinates')
                ->required(),
        ];
    }
}
```

```php
// Validate arguments inside handle(); failures go back to the model as the tool result
public function handle(Request $request): Stringable|string
{
    $validated = $request->validate([
        'location' => 'required|string|max:100',
    ]);

    return $this->weather->getForecastFor($validated['location']);
}
```

## Why

- **Structured**: JSON schema defines exact inputs the model can send
- **Testable**: Tools are independent classes with clear inputs and outputs
- **DI support**: Dependencies go in the constructor; build the tool with `app(GetWeather::class)` (or inject it into the agent) so the container resolves them. Unlike Laravel MCP tools, `handle()` takes only the `Request`
- **Self-correcting**: `$request->validate()` failures and thrown exceptions are returned to the model as the tool result, so it can retry or explain
- **Composable**: Mix and match tools across different agents

Reference: [Laravel AI SDK — Tools](https://laravel.com/docs/13.x/ai-sdk#tools)
