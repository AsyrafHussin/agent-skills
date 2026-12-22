---
title: Create and Configure Agents
impact: CRITICAL
impactDescription: Foundation for all AI interactions in Laravel
tags: agent, create, configure, attributes, provider, model, laravel-cloud, open-responses
---

## Create and Configure Agents

**Impact: CRITICAL (Foundation for all AI interactions in Laravel)**

Agents are dedicated PHP classes that encapsulate instructions, tools, and output schemas for interacting with AI providers. Create agents with `make:agent` and configure them with PHP attributes.

## Bad Example

```php
// Hardcoded API calls scattered across controllers
class ChatController extends Controller
{
    public function respond(Request $request)
    {
        $client = new \GuzzleHttp\Client();
        $response = $client->post('https://api.openai.com/v1/chat/completions', [
            'headers' => ['Authorization' => 'Bearer ' . config('services.openai.key')],
            'json' => [
                'model' => 'gpt-4',
                'messages' => [
                    ['role' => 'system', 'content' => 'You are a sales coach.'],
                    ['role' => 'user', 'content' => $request->input('message')],
                ],
            ],
        ]);

        // Provider-specific, untestable, no structure
        return json_decode($response->getBody(), true);
    }
}
```

## Good Example

```php
// Generate with artisan
// php artisan make:agent SalesCoach
// php artisan make:agent SalesCoach --structured

namespace App\Ai\Agents;

use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Promptable;

class SalesCoach implements Agent
{
    use Promptable;

    public function __construct(public User $user) {}

    public function instructions(): string
    {
        return 'You are a sales coach, analyzing transcripts and providing feedback.';
    }
}
```

```php
// Configure with PHP attributes — provider, model, steps, tokens, temperature, timeout, top-p
use Laravel\Ai\Attributes\MaxSteps;
use Laravel\Ai\Attributes\MaxTokens;
use Laravel\Ai\Attributes\Model;
use Laravel\Ai\Attributes\Provider;
use Laravel\Ai\Attributes\Temperature;
use Laravel\Ai\Attributes\Timeout;
use Laravel\Ai\Attributes\TopP;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Enums\Lab;
use Laravel\Ai\Promptable;

#[Provider(Lab::Anthropic)]
#[Model('claude-sonnet-5')]
#[MaxSteps(10)]
#[MaxTokens(4096)]
#[Temperature(0.7)]
#[Timeout(120)]
#[TopP(0.9)]
class SalesCoach implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You are a sales coach.';
    }
}
```

```php
// Auto-select cheapest or smartest model
use Laravel\Ai\Attributes\UseCheapestModel;
use Laravel\Ai\Attributes\UseSmartestModel;

#[UseCheapestModel]
class SimpleSummarizer implements Agent { /* ... */ }

#[UseSmartestModel]
class ComplexReasoner implements Agent { /* ... */ }
```

```php
// Provider-specific options (reasoning effort, penalties)
use Laravel\Ai\Contracts\HasProviderOptions;
use Laravel\Ai\Enums\Lab;

class SalesCoach implements Agent, HasProviderOptions
{
    use Promptable;

    public function providerOptions(Lab|string $provider): array
    {
        return match ($provider) {
            Lab::OpenAI => ['reasoning' => ['effort' => 'low']],
            Lab::Anthropic => ['thinking' => ['budget_tokens' => 1024]],
            default => [],
        };
    }
}
```

```php
// config/ai.php: providers added in laravel/ai 1.5. An app that published config/ai.php
// before 1.5 must add these entries itself: without them the provider still resolves, but the
// env values are never read (Laravel Cloud runs with no key, Open Responses with no URL)
'laravel-cloud' => [
    'driver' => 'laravel-cloud',
    'key' => env('LARAVEL_CLOUD_MODEL_GATEWAY_API_KEY'),
    'url' => env('LARAVEL_CLOUD_MODEL_GATEWAY_URL', 'https://gateway.laravel.cloud'),
],

'open-responses' => [
    'driver' => 'open-responses',
    'url' => env('OPEN_RESPONSES_URL'),
    'key' => env('OPEN_RESPONSES_API_KEY'),
    'models' => ['text' => ['default' => env('OPEN_RESPONSES_MODEL')]], // required: no built-in default
],
```

```php
// Laravel Cloud AI gateway: one key, models named by lab
use Laravel\Ai\Attributes\Model;
use Laravel\Ai\Attributes\Provider;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Enums\Lab;
use Laravel\Ai\Promptable;

#[Provider(Lab::LaravelCloud)]
#[Model('anthropic/claude-sonnet-5-5')]
class SalesCoach implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You are a sales coach.';
    }
}
```

## Why

- **Provider-agnostic**: Switch between OpenAI, Anthropic, Gemini without code changes
- **Testable**: Agents can be faked in tests — raw API calls cannot
- **Declarative**: PHP attributes (`Provider`, `Model`, `MaxSteps`, `MaxTokens`, `Temperature`, `Timeout`, `TopP`) make configuration visible at the class level
- **Predictable cost**: The model behind `UseCheapestModel` / `UseSmartestModel` and each provider's default changes between SDK releases (1.4.3 moved Anthropic's smartest model from `claude-opus-5-5` to `claude-fable-5-2`); pin it with `#[Model]` when behavior and pricing must stay fixed
- **New providers (1.5)**: `Lab::LaravelCloud` runs text (Claude models through the Anthropic API, other models through Open Responses) and, since 1.7, embeddings and classification through one gateway key; it rejects provider file IDs and remote file URLs, so attach local or stored files. `Lab::OpenResponses` talks to any server that implements the Open Responses API and needs a configured default model
- **Container-resolved**: `make()` injects dependencies automatically

Reference: [Laravel AI SDK — Agents](https://laravel.com/docs/13.x/ai-sdk#agents)
