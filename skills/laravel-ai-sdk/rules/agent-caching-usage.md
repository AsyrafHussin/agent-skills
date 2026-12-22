---
title: Prompt Caching and Token Usage
impact: MEDIUM
impactDescription: Cut input cost with cache breakpoints and price each token category correctly
tags: agent, prompt-caching, usage, tokens, cost, anthropic, bedrock, openrouter, cache-messages
---

## Prompt Caching and Token Usage

**Impact: MEDIUM (Cut input cost with cache breakpoints and price each token category correctly)**

Every response carries a `usage` object. Since `laravel/ai` 1.0 the totals are `inputTokens` and `outputTokens` (renamed from `promptTokens` / `completionTokens`), and they include cached and reasoning tokens. OpenAI, Gemini, Groq, DeepSeek, and xAI cache repeated prompt prefixes automatically. The `anthropic` and `bedrock` providers cache only when asked, through the `CacheInstructions`, `CacheToolDefinitions`, and (since 1.7.0) `CacheMessages` attributes; `openrouter` honors `CacheInstructions` and `CacheMessages` but not `CacheToolDefinitions`; `laravel-cloud` honors all three for Claude models, which it sends through the Anthropic API.

## Bad Example

```php
// Pre-1.0 property names, and one rate applied to every input token
$response = (new SupportAgent)->prompt($ticket->body);

$cost = $response->usage->promptTokens * $inputRate      // Property no longer exists
    + $response->usage->completionTokens * $outputRate;  // Renamed to outputTokens

// Caching instructions that change on every request: a new cache entry is
// written (and paid for) each time and never read back
#[CacheInstructions]
class SupportAgent implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You answer support tickets. Today is '.now()->toDateString().'.';
    }
}
```

## Good Example

```php
// Stable instructions and tools: cache both so each conversation reads the prefix
use Laravel\Ai\Attributes\CacheInstructions;
use Laravel\Ai\Attributes\CacheToolDefinitions;
use Laravel\Ai\Attributes\Provider;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Enums\Lab;
use Laravel\Ai\Promptable;

#[Provider(Lab::Anthropic)]
#[CacheInstructions]
#[CacheToolDefinitions]
class SupportAgent implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You answer support tickets for an online store...';
    }
}

// Anthropic can keep the prefix for an hour instead of five minutes.
// An hour on instructions also needs an hour on tool definitions,
// or an InvalidArgumentException is thrown.
#[CacheInstructions('1h')]
#[CacheToolDefinitions('1h')]
class LongLivedSupportAgent implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You answer support tickets for an online store...';
    }
}

// Instructions that change per request: cache only the tool definitions
#[CacheToolDefinitions]
class DatedSupportAgent implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You answer support tickets. Today is '.now()->toDateString().'.';
    }
}
```

```php
// Long conversations and tool loops: also cache the message history (laravel/ai 1.7.0+)
use Laravel\Ai\Attributes\CacheMessages;
use Laravel\Ai\Concerns\RemembersConversations;
use Laravel\Ai\Contracts\Conversational;

#[Provider(Lab::Anthropic)]
#[CacheInstructions]
#[CacheToolDefinitions]
#[CacheMessages]
class ChatSupportAgent implements Agent, Conversational
{
    use Promptable, RemembersConversations;

    public function instructions(): string
    {
        return 'You answer support tickets for an online store...';
    }
}

// TTLs must not grow along the prompt: #[CacheMessages('1h')] next to a five-minute
// instructions or tool definitions cache throws an InvalidArgumentException
```

```php
// Price each input category separately; the cache counts are subsets of inputTokens
$usage = (new SupportAgent)->prompt($ticket->body)->usage;

$usage->inputTokens;            // Total, including cache reads and writes
$usage->outputTokens;           // Total, including reasoning tokens
$usage->cacheReadInputTokens;   // null when the provider does not report it
$usage->cacheWriteInputTokens;
$usage->reasoningTokens;

$cost = $usage->uncachedInputTokens() * $baseRate
    + ($usage->cacheReadInputTokens ?? 0) * $cacheReadRate
    + ($usage->cacheWriteInputTokens ?? 0) * $cacheWriteRate
    + $usage->outputTokens * $outputRate;
```

```php
// Failed streams still cost money: StepFailed carries the usage the provider reported before the stream failed
use Illuminate\Support\Facades\Event;
use Laravel\Ai\Events\StepFailed;

Event::listen(function (StepFailed $event) {
    if ($event->usage !== null) {
        // record $event->usage->inputTokens / outputTokens against $event->invocationId
    }
});
```

## Why

- **Cheaper repeats**: A cache breakpoint after the instructions and tool definitions lets every conversation read that prefix at the cache rate instead of paying full price again
- **Safe with failover**: Providers that do not support the attributes ignore them, so an agent can declare them while failing over to other providers
- **History too (1.7)**: `CacheMessages` caches the conversation so far: a top-level automatic `cache_control` on Anthropic and OpenRouter, and a cache point after the last message on Bedrock. Each new turn and each tool step then reads the earlier messages from the cache
- **Same TTL order**: A one-hour `CacheMessages` needs the instructions and tool definitions caches the provider honors to be one-hour too; on Anthropic and Bedrock a one-hour instructions cache also needs one-hour tool definitions
- **Only cache what repeats**: A prefix that changes on every request writes a new entry each time and is never read; use `CacheToolDefinitions` alone when the instructions embed the date or the user
- **Correct totals**: `inputTokens` / `outputTokens` replaced `promptTokens` / `completionTokens` in 1.0; stored `usage` rows written before the upgrade keep the old keys, so reports over history must read both
- **Failed steps (1.4.3)**: A step that fails mid-stream dispatches `StepFailed` with `usage` (and the stream's `Error` event carries `usage`) when the provider reported it, so cost tracking that reads only successful responses undercounts
- **Correct cost**: Cache reads, cache writes, and uncached input are billed at different rates; `uncachedInputTokens()` gives the base-rate share. Breakdown fields are `null`, not `0`, when a provider does not report them
- **Budgets**: Combine with `Stop::unless(fn (PendingStep $step) => $step->usage->inputTokens < 50_000)` middleware to stop further steps once a run passes the budget (the check runs before each step, so the step that crosses it still completes; see `agent-middleware`)

Reference: [Laravel AI SDK — Prompt Caching](https://laravel.com/docs/13.x/ai-sdk#prompt-caching) · [Usage](https://laravel.com/docs/13.x/ai-sdk#usage) · [Upgrade guide — Token Usage Includes All Tokens](https://github.com/laravel/ai/blob/v1.7.0/UPGRADE.md) · [`CacheMessages` (laravel/ai 1.7.0)](https://github.com/laravel/ai/blob/v1.7.0/src/Attributes/CacheMessages.php)
