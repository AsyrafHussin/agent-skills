---
title: Agent Middleware
impact: MEDIUM
impactDescription: Intercept, change, or stop each generation step before it reaches the provider
tags: agent, middleware, pending-step, stop, logging, pipeline
---

## Agent Middleware

**Impact: MEDIUM (Intercept, change, or stop each generation step before it reaches the provider)**

Agent middleware wraps each generation step, not the whole run: a run that calls tools twice and then answers takes three steps and invokes each middleware three times. Use it for logging, token budgets, trimming tools or messages, or ending a run early. Since `laravel/ai` 1.0 the `handle()` method receives a `Laravel\Ai\PendingStep`; the older `AgentPrompt` / `AgentResponse` signature no longer works.

## Bad Example

```php
// Logging scattered inside the agent, and middleware written for the pre-1.0 run-level API
use Laravel\Ai\Prompts\AgentPrompt;
use Laravel\Ai\Responses\AgentResponse;

class SupportAgent implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        Log::info('SupportAgent prompted'); // Runs whenever instructions are built, not per step
        return 'You answer support tickets.';
    }
}

class LogPrompts
{
    // Pre-1.0 signature: middleware no longer receives an AgentPrompt or an AgentResponse
    public function handle(AgentPrompt $prompt, Closure $next)
    {
        return $next($prompt)->then(function (AgentResponse $response) {
            // ...
        });
    }
}
```

## Good Example

```php
// php artisan make:agent-middleware LogPrompts

namespace App\Ai\Middleware;

use Closure;
use Illuminate\Support\Facades\Log;
use Laravel\Ai\Gateway\StepResponse;
use Laravel\Ai\PendingStep;

class LogPrompts
{
    public function handle(PendingStep $step, Closure $next)
    {
        Log::info('Agent step', [
            'step' => $step->number,
            'model' => $step->model,
            'input_tokens_so_far' => $step->usage->inputTokens,
        ]);

        // then() runs once the model has answered this step, before its tool calls run
        return $next($step)->then(function (StepResponse $response) {
            Log::info('Agent step answered', ['text' => $response->text]);
        });
    }
}
```

```php
// Change the step: each with*() / onlyTools() / withoutTools() call returns a copy
public function handle(PendingStep $step, Closure $next)
{
    if (! $step->isFirstStep()) {
        $step = $step->withoutTools('SearchKnowledgeBase');
    }

    return $next($step);
}
```

```php
// Attach middleware via HasMiddleware, and stop runs with the built-in Stop middleware
use App\Ai\Middleware\LogPrompts;
use Illuminate\Support\Facades\Cache;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Contracts\HasMiddleware;
use Laravel\Ai\Middleware\Stop;
use Laravel\Ai\PendingStep;
use Laravel\Ai\Promptable;

class SupportAgent implements Agent, HasMiddleware
{
    use Promptable;

    public function __construct(public int $ticketId) {}

    public function instructions(): string
    {
        return 'You answer support tickets.';
    }

    public function middleware(): array
    {
        return [
            new LogPrompts,

            // Stop before the next step when the user pressed "stop"...
            Stop::when(fn (PendingStep $step) => Cache::has("ticket:{$this->ticketId}:stopped")),

            // ...or once the run has used 50,000 input tokens
            Stop::unless(fn (PendingStep $step) => $step->usage->inputTokens < 50_000),
        ];
    }
}
```

## Why

- **Per step**: Middleware sees every model call in a tool loop, with `$step->number`, `isFirstStep()`, `$step->isFinalStep`, the completed `$step->steps`, and their combined `$step->usage`
- **Valid returns only**: Return `$next($step)`, a `StepResponse` (answer without calling the model, such as a cached reply), or `StepResult::stop()`; anything else throws a `LogicException`
- **Stop cleanly**: `Stop::when()` / `Stop::unless()` end the run before the next model call; the response keeps the completed steps and usage, and a stopped stream finishes with `cancelled`
- **Scoped changes**: `withMessages()` changes only what the current step sends; later steps and the stored conversation keep the full history
- **Reusable**: The same middleware class can be attached to many agents

Reference: [Laravel AI SDK — Middleware](https://laravel.com/docs/13.x/ai-sdk#middleware) · [Upgrade guide — Agent Middleware Wraps Each Generation Step](https://github.com/laravel/ai/blob/v1.4.2/UPGRADE.md)
