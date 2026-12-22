---
title: Provider Failover
impact: MEDIUM
impactDescription: Automatic fallback when AI providers fail
tags: failover, provider, resilience, fallback
---

## Provider Failover

**Impact: MEDIUM (Automatic fallback when AI providers fail)**

Pass an array of providers (optionally with a model per provider) to fail over automatically when a provider is rate-limited, overloaded, out of credits, or unreachable. Works with agents, images, and the other AI SDK features. Failover is not a general retry: ordinary errors such as a bad request or validation error are thrown, not failed over.

## Bad Example

```php
// Manual try/catch failover — verbose and fragile
try {
    $response = (new SalesCoach)->prompt(
        'Analyze this...',
        provider: Lab::OpenAI,
    );
} catch (\Exception $e) {
    try {
        $response = (new SalesCoach)->prompt(
            'Analyze this...',
            provider: Lab::Anthropic,
        );
    } catch (\Exception $e) {
        // Give up
        throw $e;
    }
}
```

## Good Example

```php
// Automatic failover — pass array of providers
use App\Ai\Agents\SalesCoach;
use Laravel\Ai\Enums\Lab;

$response = (new SalesCoach)->prompt(
    'Analyze this sales transcript...',
    provider: [Lab::OpenAI, Lab::Anthropic],
);
```

```php
// Pick the model for each provider in the chain — key by the Lab enum's value
// (enum cases cannot be PHP array keys)
$response = (new SalesCoach)->prompt(
    'Analyze this sales transcript...',
    provider: [
        Lab::Gemini->value => 'gemini-3-flash-preview',
        Lab::DeepSeek->value => 'deepseek-v4-pro',
    ],
);
```

```php
// Only FailoverableException types move to the next provider
use Laravel\Ai\Exceptions\FailoverableException;
use Laravel\Ai\Exceptions\InsufficientCreditsException;

try {
    $response = (new SalesCoach)->prompt('Analyze this...', provider: [Lab::OpenAI, Lab::Anthropic]);
} catch (InsufficientCreditsException $e) {
    // Every provider in the chain was out of credits or quota
    report($e);
} catch (FailoverableException $e) {
    // Every provider was rate-limited, overloaded, or unreachable
    report($e);
}
```

```php
// Failover for image generation
use Laravel\Ai\Image;

$image = Image::of('A donut sitting on the kitchen counter')
    ->generate(provider: [Lab::Gemini, Lab::xAI]);
```

```php
// Per-provider options with failover
use Laravel\Ai\Contracts\HasProviderOptions;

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

// Each fallback provider receives its own configuration
$response = (new SalesCoach)->prompt(
    'Analyze this...',
    provider: [Lab::OpenAI, Lab::Anthropic],
);
```

## Why

- **Resilience**: Failover happens only on a `FailoverableException`: `RateLimitedException`, `ProviderOverloadedException`, `InsufficientCreditsException`, or `ProviderConnectionException` (connection failure). Bad requests and validation errors are not failed over
- **Model per provider**: A plain list uses each provider's default model; an associative array keyed by `Lab::X->value` picks the model for each step of the chain
- **1.4 change**: OpenAI billing, spend-limit, and quota errors (HTTP 429) now throw `InsufficientCreditsException` instead of `RateLimitedException` and are not retried after `Retry-After`; code that catches `RateLimitedException` for these should catch `InsufficientCreditsException` (catching `FailoverableException` is unaffected)
- **OpenRouter errors in a 200 (1.4.3)**: OpenRouter can report an upstream failure inside an HTTP 200 body; before 1.4.3 every such error threw a plain `AiException`, which stops the chain. Since 1.4.3 code 429 throws `RateLimitedException` and overload codes throw `ProviderOverloadedException`, so the next provider is tried
- **Zero code changes**: Same agent, same prompt — just pass an array
- **Per-provider config**: Each fallback can have its own options via `providerOptions()`
- **Works everywhere**: Agents, images, audio, embeddings — all support failover

Reference: [Laravel AI SDK — Failover](https://laravel.com/docs/13.x/ai-sdk#failover) · [Upgrade guide — 1.4](https://github.com/laravel/ai/blob/v1.7.0/UPGRADE.md)
