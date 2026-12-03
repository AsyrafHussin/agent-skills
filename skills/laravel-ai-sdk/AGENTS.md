# Laravel AI SDK - Complete Guide

**Version:** 1.1.2
**Laravel Version:** 13.x
**PHP Version:** 8.3+
**Organization:** Laravel Community
**Date:** December 2026
**Targets:** `laravel/ai` ^1.0, tested on 1.4 (1.4.2)

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the crate.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the module.

## Overview

Comprehensive guide for building AI-powered features with the Laravel AI SDK (`laravel/ai`). Contains 19 rules across 7 categories covering agents, tools, tool approval, media generation, embeddings, files, infrastructure, and testing.

### Key Features

- Agent classes with instructions, tools, and structured output
- Conversation context with RemembersConversations and ownership checks
- Step middleware with PendingStep and Stop::when() / Stop::unless()
- Prompt caching attributes and token usage for cost tracking
- Streaming responses with SSE and Vercel AI SDK protocol
- Custom tools with JSON schema validation
- Human tool approval with Approvable and Decisions
- Provider tools: WebSearch, WebFetch, FileSearch, SimilaritySearch
- Image generation and audio TTS/STT
- Vector embeddings with caching and reranking
- File and vector store management for RAG
- Provider failover for resilience
- Comprehensive faking and assertion API for testing

## Categories

This guide is organized into 7 categories, prioritized by their impact on AI-powered applications:

1. **Agents** (CRITICAL) — Creating, configuring, and prompting AI agents
2. **Tools** (HIGH) — Custom tools, provider tools, and human tool approval
3. **Embeddings & Search** (HIGH) — Vector embeddings, similarity search, and reranking
4. **Media Generation** (MEDIUM) — Image generation, text-to-speech, and transcription
5. **Files & Storage** (MEDIUM) — File storage with providers and vector stores for RAG
6. **Infrastructure** (MEDIUM) — Provider failover for resilience
7. **Testing** (HIGH) — Faking AI responses and asserting prompts in tests

### References

- [Laravel AI SDK Documentation](https://laravel.com/docs/13.x/ai-sdk)
- [Laravel AI SDK Repository](https://github.com/laravel/ai)
- [Laravel AI SDK Upgrade Guide](https://github.com/laravel/ai/blob/v1.4.2/UPGRADE.md)

---

title: Create and Configure Agents
impact: CRITICAL
impactDescription: Foundation for all AI interactions in Laravel
tags: agent, create, configure, attributes, provider, model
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

## Why

- **Provider-agnostic**: Switch between OpenAI, Anthropic, Gemini without code changes
- **Testable**: Agents can be faked in tests — raw API calls cannot
- **Declarative**: PHP attributes (`Provider`, `Model`, `MaxSteps`, `MaxTokens`, `Temperature`, `Timeout`, `TopP`) make configuration visible at the class level
- **Predictable cost**: The model behind `UseCheapestModel` / `UseSmartestModel` may change between SDK releases; pin it with `#[Model]` when behavior and pricing must stay fixed
- **Container-resolved**: `make()` injects dependencies automatically

Reference: [Laravel AI SDK — Agents](https://laravel.com/docs/13.x/ai-sdk#agents)

---

title: Prompting Agents and Conversation Context
impact: CRITICAL
impactDescription: Core interaction pattern for all AI agent usage
tags: agent, prompt, conversation, context, remember
---

## Prompting Agents and Conversation Context

**Impact: CRITICAL (Core interaction pattern for all AI agent usage)**

Prompt agents with `prompt()`, pass conversation history with the `Conversational` interface, or use `RemembersConversations` for automatic persistence.

## Bad Example

```php
// No conversation history — agent has no memory between requests
class ChatController extends Controller
{
    public function respond(Request $request)
    {
        // Every request starts fresh — no context from previous messages
        $response = (new SalesCoach)->prompt($request->input('message'));

        return response()->json(['reply' => (string) $response]);
    }
}
```

## Good Example

```php
// Prompt with make() for dependency injection
use App\Ai\Agents\SalesCoach;

$agent = SalesCoach::make(user: $user);
$response = $agent->prompt('Analyze this sales transcript...');

return (string) $response;
```

```php
// Override provider or model per-prompt
use Laravel\Ai\Enums\Lab;

$response = (new SalesCoach)->prompt(
    'Analyze this sales transcript...',
    provider: Lab::Anthropic,
    model: 'claude-sonnet-5',
    timeout: 120,
);
```

```php
// Attach files to a prompt
use Laravel\Ai\Files;

$response = (new SalesCoach)->prompt(
    'Analyze the attached sales transcript...',
    attachments: [
        Files\Document::fromStorage('transcript.pdf'),
        Files\Image::fromPath('/home/laravel/chart.png'),
        $request->file('transcript'),
    ],
);
```

```php
// Manual conversation context — implement Conversational
use Laravel\Ai\Contracts\Conversational;
use Laravel\Ai\Messages\Message;

class SalesCoach implements Agent, Conversational
{
    use Promptable;

    public function __construct(public User $user) {}

    public function instructions(): string
    {
        return 'You are a sales coach.';
    }

    public function messages(): iterable
    {
        return History::where('user_id', $this->user->id)
            ->latest()
            ->limit(50)
            ->get()
            ->reverse()
            ->map(fn ($msg) => new Message($msg->role, $msg->content))
            ->all();
    }
}
```

```php
// Automatic conversation persistence — RemembersConversations
use Laravel\Ai\Concerns\RemembersConversations;
use Laravel\Ai\Contracts\Conversational;

class SalesCoach implements Agent, Conversational
{
    use Promptable, RemembersConversations;

    public function instructions(): string
    {
        return 'You are a sales coach.';
    }
}

// Start a new conversation
$response = (new SalesCoach)->forUser($user)->prompt('Hello!');
$conversationId = $response->conversationId;

// Continue an existing conversation — continue() and continueOrStart() do NOT check
// that $user owns $conversationId, so verify ownership of a client-supplied ID first
use Laravel\Ai\Contracts\ConversationStore;

$store = app(ConversationStore::class);

abort_unless($store->conversationBelongsTo(
    $conversationId, $user->getMorphClass(), $user->getKey()
), 403);

$response = (new SalesCoach)
    ->continue($conversationId, as: $user)
    ->prompt('Tell me more about that.');

// Continue the given conversation, or start a new one when the ID is null
$response = (new SalesCoach)
    ->continueOrStart($conversationId, as: $user)
    ->prompt('Hello!');
```

## Why

- **Stateful conversations**: Users can have multi-turn conversations with agents
- **Automatic persistence**: `RemembersConversations` stores messages to database
- **Ownership is yours**: `continue()` / `continueOrStart()` trust the ID they are given; check `conversationBelongsTo()` (or a policy on the `Conversation` model) before continuing an ID from a request, or one user can read and extend another user's conversation
- **Flexible context**: Implement `messages()` for custom storage (Redis, external API, etc.)
- **Attachments**: Send documents and images alongside prompts

Reference: [Laravel AI SDK — Prompting](https://laravel.com/docs/13.x/ai-sdk#prompting) · [Inspecting Stored Conversations](https://laravel.com/docs/13.x/ai-sdk#inspecting-stored-conversations)

---

title: Structured Output with JSON Schema
impact: HIGH
impactDescription: Type-safe, parseable AI responses
tags: agent, structured-output, schema, json
---

## Structured Output with JSON Schema

**Impact: HIGH (Type-safe, parseable AI responses)**

Implement `HasStructuredOutput` to force agents to return data matching a defined JSON schema. Access the response like an array instead of parsing free-form text.

## Bad Example

```php
// Parsing free-form text — fragile and error-prone
$response = (new SalesCoach)->prompt('Rate this transcript 1-10 and give feedback.');

// Trying to extract structured data from prose
preg_match('/score[:\s]*(\d+)/i', (string) $response, $matches);
$score = (int) ($matches[1] ?? 0); // Unreliable
```

## Good Example

```php
// php artisan make:agent SalesCoach --structured

namespace App\Ai\Agents;

use Illuminate\Contracts\JsonSchema\JsonSchema;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Contracts\HasStructuredOutput;
use Laravel\Ai\Promptable;

class SalesCoach implements Agent, HasStructuredOutput
{
    use Promptable;

    public function instructions(): string
    {
        return 'You are a sales coach. Analyze transcripts and return structured feedback.';
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'feedback' => $schema->string()->required(),
            'score' => $schema->integer()->min(1)->max(10)->required(),
        ];
    }
}
```

```php
// Access structured response like an array
$response = (new SalesCoach)->prompt('Analyze this sales transcript...');

$score = $response['score'];       // int — guaranteed 1-10
$feedback = $response['feedback'];  // string — guaranteed present
```

## Why

- **Reliable parsing**: No regex or string matching — response is always valid JSON
- **Type guarantees**: Schema enforces types, ranges, and required fields
- **Testable**: Faking structured agents auto-generates matching fake data
- **API-ready**: Return structured responses directly from API endpoints

Reference: [Laravel AI SDK — Structured Output](https://laravel.com/docs/13.x/ai-sdk#structured-output)

---

title: Streaming, Broadcasting, and Queueing
impact: HIGH
impactDescription: Real-time and background AI processing
tags: agent, streaming, broadcast, queue, sse, vercel
---

## Streaming, Broadcasting, and Queueing

**Impact: HIGH (Real-time and background AI processing)**

Stream agent responses for real-time UX, broadcast to channels for live updates, or queue prompts for background processing.

## Bad Example

```php
// Blocking request — user waits for entire response before seeing anything
Route::post('/coach', function (Request $request) {
    $response = (new SalesCoach)->prompt($request->input('message'));

    // User stares at spinner for 10+ seconds
    return response()->json(['reply' => (string) $response]);
});
```

## Good Example

```php
// Stream — return SSE directly from route
use App\Ai\Agents\SalesCoach;

Route::get('/coach', function () {
    return (new SalesCoach)->stream('Analyze this sales transcript...');
});
```

```php
// Stream with completion callback
use Laravel\Ai\Responses\StreamedAgentResponse;

Route::get('/coach', function () {
    return (new SalesCoach)
        ->stream('Analyze this sales transcript...')
        ->then(function (StreamedAgentResponse $response) {
            // $response->text, $response->events, $response->usage
        });
});
```

```php
// Stream using Vercel AI SDK protocol (for Next.js/React frontends)
Route::get('/coach', function () {
    return (new SalesCoach)
        ->stream('Analyze this sales transcript...')
        ->usingVercelDataProtocol();
});
```

```php
// Iterate through stream events manually
$stream = (new SalesCoach)->stream('Analyze this transcript...');

foreach ($stream as $event) {
    // Process each chunk
}
```

```php
// Broadcast streamed events to a channel
use Illuminate\Broadcasting\Channel;

$stream = (new SalesCoach)->stream('Analyze this transcript...');

foreach ($stream as $event) {
    $event->broadcast(new Channel('channel-name'));
}

// Or queue the entire operation and broadcast automatically
(new SalesCoach)->broadcastOnQueue(
    'Analyze this transcript...',
    new Channel('channel-name'),
);
```

```php
// Queue — process in background with then/catch callbacks
use Laravel\Ai\Responses\AgentResponse;

Route::post('/coach', function (Request $request) {
    (new SalesCoach)
        ->queue($request->input('transcript'))
        ->then(function (AgentResponse $response) {
            // Handle response in background
        })
        ->catch(function (Throwable $e) {
            // Handle failure
        });

    return back();
});
```

## Why

- **Better UX**: Streaming shows tokens as they arrive — no waiting for full response
- **Scalable**: Queueing offloads long prompts to background workers
- **Real-time**: Broadcasting pushes updates to WebSocket clients
- **Protocol support**: Vercel AI SDK protocol for seamless React/Next.js integration

Reference: [Laravel AI SDK — Streaming](https://laravel.com/docs/13.x/ai-sdk#streaming)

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

---

title: Prompt Caching and Token Usage
impact: MEDIUM
impactDescription: Cut input cost with cache breakpoints and price each token category correctly
tags: agent, prompt-caching, usage, tokens, cost, anthropic, bedrock
---

## Prompt Caching and Token Usage

**Impact: MEDIUM (Cut input cost with cache breakpoints and price each token category correctly)**

Every response carries a `usage` object. Since `laravel/ai` 1.0 the totals are `inputTokens` and `outputTokens` (renamed from `promptTokens` / `completionTokens`), and they include cached and reasoning tokens. OpenAI, Gemini, Groq, DeepSeek, and xAI cache repeated prompt prefixes automatically; the `anthropic` and `bedrock` providers cache only when asked, through the `CacheInstructions` and `CacheToolDefinitions` attributes.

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

## Why

- **Cheaper repeats**: A cache breakpoint after the instructions and tool definitions lets every conversation read that prefix at the cache rate instead of paying full price again
- **Safe with failover**: Providers that do not support the attributes ignore them, so an agent can declare them while failing over to other providers
- **Only cache what repeats**: A prefix that changes on every request writes a new entry each time and is never read; use `CacheToolDefinitions` alone when the instructions embed the date or the user
- **Correct totals**: `inputTokens` / `outputTokens` replaced `promptTokens` / `completionTokens` in 1.0; stored `usage` rows written before the upgrade keep the old keys, so reports over history must read both
- **Correct cost**: Cache reads, cache writes, and uncached input are billed at different rates; `uncachedInputTokens()` gives the base-rate share. Breakdown fields are `null`, not `0`, when a provider does not report them
- **Budgets**: Combine with `Stop::unless(fn (PendingStep $step) => $step->usage->inputTokens < 50_000)` middleware to stop further steps once a run passes the budget (the check runs before each step, so the step that crosses it still completes; see `agent-middleware`)

Reference: [Laravel AI SDK — Prompt Caching](https://laravel.com/docs/13.x/ai-sdk#prompt-caching) · [Usage](https://laravel.com/docs/13.x/ai-sdk#usage) · [Upgrade guide — Token Usage Includes All Tokens](https://github.com/laravel/ai/blob/v1.4.2/UPGRADE.md)

---

title: Anonymous Agents
impact: MEDIUM
impactDescription: Quick AI interactions without dedicated agent classes
tags: agent, anonymous, inline, ad-hoc
---

## Anonymous Agents

**Impact: MEDIUM (Quick AI interactions without dedicated agent classes)**

Use the `agent()` function for one-off prompts that don't warrant a dedicated agent class. Supports instructions, messages, tools, and structured output inline.

## Bad Example

```php
// Creating a full agent class for a single-use, trivial prompt
// app/Ai/Agents/QuickTranslator.php — overkill for a one-liner
class QuickTranslator implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You translate text to French.';
    }
}

// Used exactly once
$response = (new QuickTranslator)->prompt('Hello, how are you?');
```

## Good Example

```php
use function Laravel\Ai\{agent};

// Simple anonymous agent
$response = agent(
    instructions: 'You are an expert at software development.',
)->prompt('Tell me about Laravel');
```

```php
// Anonymous agent with structured output
use Illuminate\Contracts\JsonSchema\JsonSchema;
use function Laravel\Ai\{agent};

$response = agent(
    schema: fn (JsonSchema $schema) => [
        'number' => $schema->integer()->required(),
    ],
)->prompt('Generate a random number less than 100');

$number = $response['number']; // int
```

```php
// Anonymous agent with tools and messages
use function Laravel\Ai\{agent};

$response = agent(
    instructions: 'You are a helpful assistant.',
    messages: $previousMessages,
    tools: [new MyCustomTool],
)->prompt('Search for relevant documents');
```

## Why

- **No boilerplate**: Skip creating a class for trivial, one-off prompts
- **Full-featured**: Supports instructions, tools, messages, and structured output
- **Inline**: Keep simple AI calls close to where they're used
- **Upgrade path**: Extract to a dedicated agent class when complexity grows

Reference: [Laravel AI SDK — Anonymous Agents](https://laravel.com/docs/13.x/ai-sdk#anonymous-agents)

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

---

title: Provider Tools
impact: HIGH
impactDescription: Built-in web search, URL fetching, file search, and similarity search
tags: tool, provider, web-search, web-fetch, file-search, similarity-search, rag
---

## Provider Tools

**Impact: HIGH (Built-in web search, URL fetching, file search, and similarity search)**

Provider tools are executed by the AI provider itself — web searching, URL fetching, and file searching. SimilaritySearch runs locally against your database for RAG.

## Bad Example

```php
// Building custom web search tool from scratch
class WebSearchTool implements Tool
{
    public function handle(Request $request): string
    {
        // Manual Google API integration — unnecessary
        $client = new \GuzzleHttp\Client();
        $response = $client->get('https://www.googleapis.com/customsearch/v1', [
            'query' => ['key' => config('services.google.key'), 'q' => $request['query']],
        ]);

        return (string) $response->getBody();
    }
}
```

## Good Example

```php
// WebSearch — provider searches the web for real-time info
use Laravel\Ai\Providers\Tools\WebSearch;

public function tools(): iterable
{
    return [
        new WebSearch,
    ];
}

// With limits and domain restrictions
(new WebSearch)->max(5)->allow(['laravel.com', 'php.net']);

// With location context
(new WebSearch)->location(city: 'New York', region: 'NY', country: 'US');
```

```php
// WebFetch — provider reads web page contents
use Laravel\Ai\Providers\Tools\WebFetch;

public function tools(): iterable
{
    return [
        (new WebFetch)->max(3)->allow(['docs.laravel.com']),
    ];
}
```

```php
// FileSearch — search files in vector stores (RAG)
use Laravel\Ai\Providers\Tools\FileSearch;

public function tools(): iterable
{
    return [
        new FileSearch(stores: ['store_1', 'store_2']),
    ];
}

// With metadata filters
use Laravel\Ai\Providers\Tools\FileSearchQuery;

new FileSearch(stores: ['store_id'], where: fn (FileSearchQuery $query) =>
    $query->where('author', 'Taylor Otwell')
        ->whereNot('status', 'draft')
        ->whereIn('category', ['news', 'updates'])
);
```

```php
// SimilaritySearch — search your own database with vector embeddings
use App\Models\Document;
use Laravel\Ai\Tools\SimilaritySearch;

public function tools(): iterable
{
    return [
        SimilaritySearch::usingModel(Document::class, 'embedding'),
    ];
}

// With similarity threshold and query constraints
SimilaritySearch::usingModel(
    model: Document::class,
    column: 'embedding',
    minSimilarity: 0.7,
    limit: 10,
    query: fn ($query) => $query->where('published', true),
);

// Custom closure for full control
new SimilaritySearch(using: function (string $query) {
    return Document::query()
        ->where('user_id', $this->user->id)
        ->whereVectorSimilarTo('embedding', $query)
        ->limit(10)
        ->get();
});
```

## Why

- **Zero setup**: WebSearch and WebFetch are provider-native — no API keys or configuration
- **Check the provider**: `WebSearch` runs on Anthropic, OpenAI, Azure, Gemini, xAI, Groq, OpenRouter (Groq: GPT-OSS models only, and it ignores `max`, `allow`, `location`); `WebFetch` only on Anthropic, Gemini, OpenRouter; `FileSearch` on OpenAI, Azure, Gemini, xAI (laravel/ai 1.4)
- **Domain safety**: Restrict web search and fetch to trusted domains
- **RAG-ready**: FileSearch + SimilaritySearch enable retrieval-augmented generation
- **Composable**: Combine provider tools with custom tools on the same agent

Reference: [Laravel AI SDK — Provider Tools](https://laravel.com/docs/13.x/ai-sdk#provider-tools)

---

title: Human Tool Approval
impact: HIGH
impactDescription: Pause the agent before a sensitive tool runs and resume only on a human decision
tags: tool, approval, approvable, decisions, human-in-the-loop, conversation, authorization
---

## Human Tool Approval

**Impact: HIGH (Pause the agent before a sensitive tool runs and resume only on a human decision)**

Tools that refund money, delete records, or send messages should not run on the model's word alone. Implement `Approvable` and use `InteractsWithApprovals`: the agent pauses before the call, returns its pending approvals, and resumes when you prompt the same conversation with a `Decisions` instance. The paused turn's history must be available on resume, so use a `Conversational` agent (such as `RemembersConversations`) or pass the history with `withMessages()`; otherwise an `ApprovalNotResumableException` is thrown.

## Bad Example

```php
// Irreversible tool runs as soon as the model calls it
class RefundOrder implements Tool
{
    public function handle(Request $request): Stringable|string
    {
        $order = $this->user->orders()->findOrFail($request['order_id']);

        // Approval is a second check, not the authorization: the policy still runs here
        Gate::forUser($this->user)->authorize('refund', $order);

        $order->refund(); // No human in the loop

        return 'Refunded.';
    }
}

// Resuming from a client-supplied conversation ID with no ownership check:
// paused turns are matched by conversation and tool call IDs, not by who paused them
$response = (new SupportAgent)
    ->continue($request->input('conversation_id'), as: $request->user())
    ->prompt(Decisions::from($request->input('decisions')));
```

## Good Example

```php
namespace App\Ai\Tools;

use App\Models\User;
use Illuminate\Contracts\JsonSchema\JsonSchema;
use Illuminate\Support\Facades\Gate;
use Laravel\Ai\Approvals\Approval;
use Laravel\Ai\Concerns\InteractsWithApprovals;
use Laravel\Ai\Contracts\Approvable;
use Laravel\Ai\Contracts\Tool;
use Laravel\Ai\Tools\Request;
use Stringable;

class RefundOrder implements Approvable, Tool
{
    use InteractsWithApprovals;

    // The model chooses the order ID: only ever look it up among the user's own orders
    public function __construct(private User $user) {}

    public function description(): Stringable|string
    {
        return 'Refund an order in full.';
    }

    public function handle(Request $request): Stringable|string
    {
        $order = $this->user->orders()->findOrFail($request['order_id']);

        // Approval is a second check, not the authorization: the policy still runs here
        Gate::forUser($this->user)->authorize('refund', $order);

        $order->refund();

        return "Refunded order [{$request['order_id']}].";
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'order_id' => $schema->integer()->required(),
        ];
    }

    // Optional: decide per call; approvable tools require approval by default
    protected function needsApproval(Request $request): Approval|bool
    {
        return $this->user->orders()->findOrFail($request['order_id'])->total < 1000
            ? false
            : Approval::required('Refunds of 1,000 or more need a supervisor.');
    }
}
```

```php
// Override per agent (the agent holds the signed-in user, e.g. a constructor User $user)
public function tools(): iterable
{
    return [
        (new SendTicketReply)->withoutApproval(),
        (new RefundOrder($this->user))->requireApproval('Refund review required.'),
    ];
}
```

```php
// First turn: the run pauses and returns the pending calls
$response = (new SupportAgent)
    ->forUser($user)
    ->prompt('Refund order 1234, the parcel never arrived.');

if ($response->hasPendingApprovals()) {
    foreach ($response->pendingApprovals as $approval) {
        // $approval->id, $approval->tool, $approval->arguments, $approval->reason
    }
}
```

```php
// Resume: check ownership, then send one decision per pending tool call ID
use Laravel\Ai\Approvals\Decision;
use Laravel\Ai\Approvals\Decisions;
use Laravel\Ai\Contracts\ConversationStore;

abort_unless(app(ConversationStore::class)->conversationBelongsTo(
    $conversationId, $user->getMorphClass(), $user->getKey()
), 403);

$response = (new SupportAgent)
    ->continue($conversationId, as: $user)
    ->prompt(
        Decisions::from([
            'call_abc' => Decision::approve(),
        ])->rejectRemaining('Not approved by the supervisor.'),
    );
```

```php
// After a page reload, list the pending calls without resuming the run (same ownership check first)
abort_unless(app(ConversationStore::class)->conversationBelongsTo(
    $conversationId, $user->getMorphClass(), $user->getKey()
), 403);

foreach (app(ConversationStore::class)->pendingApprovalsFor($conversationId) as $approval) {
    // $approval->id, $approval->tool, $approval->arguments, $approval->reason
}
```

## Why

- **Human in the loop**: The tool does not run until a person approves it; `Decision::edit([...])` can also change its arguments first
- **Authorize the resume**: Paused turns are matched by conversation and pending tool call IDs, not by participant, so verify `conversationBelongsTo()` (or a policy on the `Conversation` model) before continuing an ID from the request (the included database store implements it; a custom store needs the `VerifiesConversationOwnership` contract)
- **Every call needs a decision**: Unknown, missing, or already-resolved tool call IDs throw `ApprovalMismatchException`; use `approveRemaining()` / `rejectRemaining()` for the rest
- **Reject with or without a result**: `Decision::reject('reason')` returns the reason to the model so it can keep answering; a rejection without a result stops the run
- **Do not resubmit**: An approved tool's result is stored before the model continues; if generation then fails, continue with a normal text prompt instead of sending the same decisions again
- **Works everywhere**: `prompt`, `stream`, `queue`, and the broadcast methods all support approval (`tool_approval_request` stream event, `ToolApprovalRequested` event for queued runs)

Reference: [Laravel AI SDK — Human Tool Approval](https://laravel.com/docs/13.x/ai-sdk#human-tool-approval)

---

title: Generate and Cache Embeddings
impact: HIGH
impactDescription: Foundation for semantic search and RAG features
tags: embeddings, vector, generate, cache, pgvector, search
---

## Generate and Cache Embeddings

**Impact: HIGH (Foundation for semantic search and RAG features)**

Generate vector embeddings from text, store them in pgvector columns, and cache to avoid redundant API calls.

## Bad Example

```php
// Generating embeddings on every request — wasteful and slow
class SearchController extends Controller
{
    public function search(Request $request)
    {
        // Calls embedding API every time, even for identical queries
        $embedding = Http::post('https://api.openai.com/v1/embeddings', [
            'input' => $request->input('query'),
            'model' => 'text-embedding-3-small',
        ])->json('data.0.embedding');

        // Manual similarity calculation
        // ...
    }
}
```

## Good Example

```php
// Generate embeddings with Stringable helper
use Illuminate\Support\Str;

$embeddings = Str::of('Napa Valley has great wine.')->toEmbeddings();
```

```php
// Batch generation for multiple inputs
use Laravel\Ai\Embeddings;

$response = Embeddings::for([
    'Napa Valley has great wine.',
    'Laravel is a PHP framework.',
])->generate();

$response->embeddings; // [[0.123, 0.456, ...], [0.789, 0.012, ...]]
```

```php
// Specify dimensions and provider
use Laravel\Ai\Enums\Lab;

$response = Embeddings::for(['Napa Valley has great wine.'])
    ->dimensions(1536)
    ->generate(Lab::OpenAI, 'text-embedding-3-small');
```

```php
// Cache embeddings to avoid redundant API calls
$response = Embeddings::for(['Napa Valley has great wine.'])
    ->cache()
    ->generate();

// Cache with custom duration
$response = Embeddings::for(['Napa Valley has great wine.'])
    ->cache(seconds: 3600)
    ->generate();

// Cache via Stringable
$embeddings = Str::of('Napa Valley has great wine.')->toEmbeddings(cache: true);
$embeddings = Str::of('Napa Valley has great wine.')->toEmbeddings(cache: 3600);
```

```php
// Enable global caching in config/ai.php (cached for 30 days)
'caching' => [
    'embeddings' => [
        'cache' => true,
        'store' => env('CACHE_STORE', 'database'),
        // true (default): one cache key per input, so a later batch reuses inputs it has
        // seen even when the set or order changes; false: one key for the whole batch
        'individually' => true,
    ],
],
```

```php
// Store and query embeddings — see laravel-best-practices/eloquent-vector-search
use App\Models\Document;

Document::create([
    'title' => 'Wine Guide',
    'content' => $content,
    'embedding' => Str::of($content)->toEmbeddings(),
]);

$results = Document::query()
    ->whereVectorSimilarTo('embedding', 'best wineries in Napa Valley')
    ->limit(10)
    ->get();
```

## Why

- **Simple API**: `Str::of(...)->toEmbeddings()` — one line to generate
- **Caching**: Avoid paying for identical embedding requests; the key covers provider, model, dimensions, and input, and per-input keys (`individually`) let overlapping batches hit the cache
- **Batch support**: Generate multiple embeddings in a single API call
- **Provider-agnostic**: OpenAI, OpenAI Compatible, Gemini, Azure, Bedrock, Cohere, Mistral, Jina, VoyageAI, Ollama, OpenRouter (provider support table, laravel/ai 1.4)

Reference: [Laravel AI SDK — Embeddings](https://laravel.com/docs/13.x/ai-sdk#embeddings)

---

title: Rerank Documents by Relevance
impact: MEDIUM
impactDescription: Improve search quality with semantic reranking
tags: rerank, search, relevance, collection, cohere, jina
---

## Rerank Documents by Relevance

**Impact: MEDIUM (Improve search quality with semantic reranking)**

Rerank search results using semantic understanding to surface the most relevant documents. Works with arrays, Eloquent collections, and closures.

## Bad Example

```php
// Relying solely on keyword matching — misses semantic relevance
$posts = Post::where('title', 'like', '%PHP%')
    ->orWhere('body', 'like', '%PHP%')
    ->orderBy('created_at', 'desc')
    ->get();
// "PHP frameworks" query returns all posts mentioning PHP, in wrong order
```

## Good Example

```php
// Rerank an array of strings
use Laravel\Ai\Reranking;

$response = Reranking::of([
    'Django is a Python web framework.',
    'Laravel is a PHP web application framework.',
    'React is a JavaScript library for building user interfaces.',
])->rerank('PHP frameworks');

$response->first()->document; // "Laravel is a PHP web application framework."
$response->first()->score;    // 0.95
$response->first()->index;    // 1 (original position)
```

```php
// Limit results
$response = Reranking::of($documents)
    ->limit(5)
    ->rerank('search query');
```

```php
// Rerank Eloquent collections — single field
$posts = Post::all()->rerank('body', 'Laravel tutorials');

// Multiple fields (sent as JSON)
$posts = Post::all()->rerank(['title', 'body'], 'Laravel tutorials');

// Custom closure to build the document string
$posts = Post::all()->rerank(
    fn ($post) => $post->title . ': ' . $post->body,
    'Laravel tutorials',
);
```

```php
// Specify provider and limit
use Laravel\Ai\Enums\Lab;

$reranked = $posts->rerank(
    by: 'content',
    query: 'Laravel tutorials',
    limit: 10,
    provider: Lab::Cohere,
);
```

## Why

- **Semantic relevance**: Reranking understands meaning, not just keywords
- **Collection macro**: Works directly on Eloquent collections — `$posts->rerank(...)`
- **Flexible input**: Single field, multiple fields, or custom closure
- **Provider support**: Cohere, Jina, VoyageAI, Bedrock, OpenRouter (provider support table, laravel/ai 1.4)

Reference: [Laravel AI SDK — Reranking](https://laravel.com/docs/13.x/ai-sdk#reranking)

---

title: Image Generation
impact: MEDIUM
impactDescription: Generate images from text prompts
tags: image, generate, store, queue, openai, gemini
---

## Image Generation

**Impact: MEDIUM (Generate images from text prompts)**

Use `Laravel\Ai\Image` to generate images from text prompts. Supports aspect ratios, quality settings, reference images, storage, and background queueing.

## Bad Example

```php
// Manual API call — provider-specific, no storage helpers
$response = Http::withToken(config('services.openai.key'))
    ->post('https://api.openai.com/v1/images/generations', [
        'prompt' => 'A donut on a kitchen counter',
        'size' => '1024x1024',
    ]);

$imageUrl = $response->json('data.0.url');
// Now manually download and store...
```

## Good Example

```php
use Laravel\Ai\Image;

// Generate an image
$image = Image::of('A donut sitting on the kitchen counter')->generate();
$rawContent = (string) $image;
```

```php
// Aspect ratio and quality
$image = Image::of('A donut sitting on the kitchen counter')
    ->quality('high')
    ->landscape()  // or ->portrait(), ->square()
    ->timeout(120)
    ->generate();
```

```php
// Reference images for style transfer
use Laravel\Ai\Files;

$image = Image::of('Update this photo to impressionist style.')
    ->attachments([
        Files\Image::fromStorage('photo.jpg'),
        Files\Image::fromUrl('https://example.com/reference.jpg'),
    ])
    ->landscape()
    ->generate();
```

```php
// Store to filesystem
$path = $image->store();
$path = $image->storeAs('image.jpg');
$path = $image->storePublicly();
$path = $image->storePubliclyAs('image.jpg');
```

```php
// Queue image generation for background processing
use Laravel\Ai\Responses\ImageResponse;

Image::of('A donut sitting on the kitchen counter')
    ->portrait()
    ->queue()
    ->then(function (ImageResponse $image) {
        $path = $image->store();
    });
```

## Why

- **Fluent API**: Chain aspect ratio, quality, and timeout in one expression
- **Storage built-in**: `store()` and `storeAs()` save to your configured disk
- **Queueable**: Offload generation to background workers
- **Provider support**: OpenAI, Gemini, xAI, Azure, Bedrock, OpenRouter (provider support table, laravel/ai 1.4)

Reference: [Laravel AI SDK — Images](https://laravel.com/docs/13.x/ai-sdk#images)

---

title: Audio Generation and Transcription
impact: MEDIUM
impactDescription: Text-to-speech and speech-to-text
tags: audio, tts, transcription, stt, voice, diarize
---

## Audio Generation and Transcription

**Impact: MEDIUM (Text-to-speech and speech-to-text)**

Generate audio from text (TTS) and transcribe audio to text (STT). Supports voice selection, instructions, diarization, storage, and queueing.

## Bad Example

```php
// Manual TTS API call — no storage, no voice control
$response = Http::withToken(config('services.openai.key'))
    ->post('https://api.openai.com/v1/audio/speech', [
        'model' => 'tts-1',
        'input' => 'Hello world',
        'voice' => 'alloy',
    ]);

file_put_contents(storage_path('audio.mp3'), $response->body());
```

## Good Example

```php
// Text-to-speech
use Laravel\Ai\Audio;

$audio = Audio::of('I love coding with Laravel.')->generate();
$rawContent = (string) $audio;
```

```php
// Voice selection and instructions
$audio = Audio::of('I love coding with Laravel.')
    ->female()  // or ->male(), ->voice('voice-id')
    ->instructions('Said like a pirate')
    ->generate();
```

```php
// Store audio
$path = $audio->store();
$path = $audio->storeAs('audio.mp3');
$path = $audio->storePublicly();
```

```php
// Queue audio generation
use Laravel\Ai\Responses\AudioResponse;

Audio::of('I love coding with Laravel.')
    ->queue()
    ->then(function (AudioResponse $audio) {
        $path = $audio->store();
    });
```

```php
// Speech-to-text transcription
use Laravel\Ai\Transcription;

$transcript = Transcription::fromPath('/home/laravel/audio.mp3')->generate();
$transcript = Transcription::fromStorage('audio.mp3')->generate();
$transcript = Transcription::fromUpload($request->file('audio'))->generate();

return (string) $transcript;
```

```php
// Diarization — segment transcript by speaker
$transcript = Transcription::fromStorage('audio.mp3')
    ->diarize()
    ->generate();
```

```php
// Queue transcription
use Laravel\Ai\Responses\TranscriptionResponse;

Transcription::fromStorage('audio.mp3')
    ->queue()
    ->then(function (TranscriptionResponse $transcript) {
        // Process transcript
    });
```

## Why

- **Fluent API**: Voice, instructions, and quality in a single chain
- **Multiple sources**: Generate from text, transcribe from path, storage, or upload
- **Diarization**: Speaker-segmented transcripts for meetings and interviews
- **Queueable**: Offload long audio processing to background workers
- **Provider support**: TTS via OpenAI, ElevenLabs, Gemini, Mistral, OpenRouter. STT via OpenAI, OpenAI Compatible, ElevenLabs, Groq, Mistral, Gemini, OpenRouter (provider support table, laravel/ai 1.4)

Reference: [Laravel AI SDK — Audio](https://laravel.com/docs/13.x/ai-sdk#audio)

---

title: Files and Vector Stores for RAG
impact: MEDIUM
impactDescription: Store files with providers and build searchable knowledge bases
tags: files, vector-stores, rag, document, storage
---

## Files and Vector Stores for RAG

**Impact: MEDIUM (Store files with providers and build searchable knowledge bases)**

Store files with AI providers for repeated use in conversations. Create vector stores to build searchable document collections for retrieval-augmented generation (RAG).

## Bad Example

```php
// Re-uploading the same file on every prompt
$response = (new DocumentAnalyzer)->prompt(
    'Summarize this document.',
    attachments: [
        // This uploads the file every single time
        Files\Document::fromStorage('report.pdf'),
    ],
);
```

## Good Example

```php
// Store a file once with the provider
use Laravel\Ai\Files\Document;
use Laravel\Ai\Files\Image;

$stored = Document::fromPath('/path/to/report.pdf')->put();
$stored = Document::fromStorage('report.pdf', disk: 'local')->put();
$stored = Document::fromUrl('https://example.com/doc.pdf')->put();
$stored = Document::fromUpload($request->file('document'))->put();
$stored = Image::fromPath('/path/to/photo.jpg')->put();

$fileId = $stored->id;
```

```php
// Reference stored file in conversations — no re-upload
$response = (new DocumentAnalyzer)->prompt(
    'Summarize this document.',
    attachments: [
        Document::fromId($fileId),
    ],
);
```

```php
// Delete a stored file
Document::fromId('file-id')->delete();
```

```php
// Create a vector store for RAG
use Laravel\Ai\Stores;

$store = Stores::create(
    name: 'Knowledge Base',
    description: 'Documentation and reference materials.',
    expiresWhenIdleFor: days(30),
);
```

```php
// Add files to a vector store — auto-indexed for searching
$store = Stores::get('store_id');

$document = $store->add(Document::fromPath('/path/to/doc.pdf'));
$document = $store->add(Document::fromStorage('manual.pdf'));
$document = $store->add($request->file('document'));

// Add with metadata for filtering
$store->add(Document::fromPath('/path/to/doc.pdf'), metadata: [
    'author' => 'Taylor Otwell',
    'department' => 'Engineering',
    'year' => 2026,
]);
```

```php
// Remove file from store
$store->remove('file_id');

// Remove and delete permanently
$store->remove('file_id', deleteFile: true);
```

```php
// Use vector store with FileSearch provider tool
use Laravel\Ai\Providers\Tools\FileSearch;

public function tools(): iterable
{
    return [
        new FileSearch(stores: ['store_id']),
    ];
}
```

## Why

- **Efficiency**: Store once, reference by ID — no repeated uploads
- **RAG**: Vector stores + FileSearch enable knowledge-base-powered agents
- **Metadata filtering**: Filter search results by author, date, department, etc.
- **Provider support**: File storage via OpenAI, Anthropic, Gemini, Azure, OpenRouter; searching vector stores with `FileSearch` via OpenAI, Azure, Gemini, xAI (laravel/ai 1.4)
- **Gemini imports block**: Adding a file to a Gemini store waits for the import to finish and throws `AiException` on failure or after five minutes, so add Gemini files from a queued job

Reference: [Laravel AI SDK — Files](https://laravel.com/docs/13.x/ai-sdk#files)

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
- **Zero code changes**: Same agent, same prompt — just pass an array
- **Per-provider config**: Each fallback can have its own options via `providerOptions()`
- **Works everywhere**: Agents, images, audio, embeddings — all support failover

Reference: [Laravel AI SDK — Failover](https://laravel.com/docs/13.x/ai-sdk#failover) · [Upgrade guide — 1.4](https://github.com/laravel/ai/blob/v1.4.2/UPGRADE.md)

---

title: Testing Agents
impact: HIGH
impactDescription: Fake agent responses and assert prompts in tests
tags: testing, agent, fake, assert, mock
---

## Testing Agents

**Impact: HIGH (Fake agent responses and assert prompts in tests)**

Use `Agent::fake()` to prevent real API calls in tests and control agent responses. Assert that agents were prompted with expected inputs.

## Bad Example

```php
// Calling real AI providers in tests — slow, expensive, non-deterministic
test('coach analyzes transcript', function () {
    $response = (new SalesCoach)->prompt('Analyze this...');

    // Flaky: different response every run, costs money, requires API key
    expect((string) $response)->toContain('feedback');
});
```

## Good Example

```php
use App\Ai\Agents\SalesCoach;
use Laravel\Ai\Prompts\AgentPrompt;

// Auto-generate fixed response for every prompt
test('coach analyzes transcript', function () {
    SalesCoach::fake();

    $response = SalesCoach::make()->prompt('Analyze this transcript...');

    // Assert the agent was prompted
    SalesCoach::assertPrompted('Analyze this transcript...');
});
```

```php
// Provide specific responses
test('coach returns expected feedback', function () {
    SalesCoach::fake([
        'Great job on the opening.',
        'Second response for next prompt.',
    ]);

    $response = SalesCoach::make()->prompt('Analyze this...');

    expect((string) $response)->toBe('Great job on the opening.');
});
```

```php
// Dynamic responses based on prompt content
test('coach responds contextually', function () {
    SalesCoach::fake(function (AgentPrompt $prompt) {
        return 'Response for: ' . $prompt->prompt;
    });

    $response = SalesCoach::make()->prompt('Analyze this...');

    expect((string) $response)->toBe('Response for: Analyze this...');
});
```

```php
// Assert with closures for flexible matching
test('coach receives transcript', function () {
    SalesCoach::fake();

    SalesCoach::make()->prompt('Analyze the Q4 sales transcript...');

    SalesCoach::assertPrompted(function (AgentPrompt $prompt) {
        return $prompt->contains('Q4');
    });

    SalesCoach::assertNotPrompted('Missing prompt');
    SalesCoach::assertNeverPrompted(); // fails — was prompted
});
```

```php
// Assert queued agent invocations
use Laravel\Ai\QueuedAgentPrompt;

test('coach is queued', function () {
    SalesCoach::fake();

    SalesCoach::make()->queue('Analyze this...');

    SalesCoach::assertQueued(function (QueuedAgentPrompt $prompt) {
        return $prompt->contains('Analyze');
    });
});
```

```php
// Prevent stray prompts — fail if any agent is called without a fake
test('no unexpected agent calls', function () {
    SalesCoach::fake()->preventStrayPrompts();

    // SalesCoach::make()->prompt('...'); // OK — has fake
    // (new OtherAgent)->prompt('...');   // Would throw — no fake
});
```

**Structured output agents auto-generate fake data matching the schema.**

## Why

- **Fast**: No API calls, no network latency
- **Deterministic**: Same response every run
- **Free**: No API costs in test suites
- **Assertable**: Verify exactly what was prompted and how many times
- **Safe**: `preventStrayPrompts()` catches accidental real API calls

Reference: [Laravel AI SDK — Testing Agents](https://laravel.com/docs/13.x/ai-sdk#testing-agents)

---

title: Testing Images, Audio, and Transcriptions
impact: HIGH
impactDescription: Fake media generation in tests
tags: testing, image, audio, transcription, fake, assert
---

## Testing Images, Audio, and Transcriptions

**Impact: HIGH (Fake media generation in tests)**

Fake image, audio, and transcription generation to avoid real API calls. Assert that media was generated with expected parameters.

## Bad Example

```php
// Real image generation in tests — slow and expensive
test('generates product image', function () {
    $image = Image::of('Product photo')->generate();
    // Real API call, costs money, slow
    expect((string) $image)->not->toBeEmpty();
});
```

## Good Example

```php
use Laravel\Ai\Image;
use Laravel\Ai\Prompts\ImagePrompt;

// Fake image generation
test('generates product image', function () {
    Image::fake();

    Image::of('A sunset over the ocean')->landscape()->generate();

    Image::assertGenerated(function (ImagePrompt $prompt) {
        return $prompt->contains('sunset') && $prompt->isLandscape();
    });

    // assertNotGenerated() takes a closure (same for Audio, Transcription, Embeddings)
    Image::assertNotGenerated(fn (ImagePrompt $prompt) => $prompt->contains('Missing prompt'));
});

test('skips image generation for drafts', function () {
    Image::fake();

    // ...code path that must not generate anything

    Image::assertNothingGenerated();
});
```

```php
// Fake with specific responses
test('stores generated image', function () {
    Image::fake([
        base64_encode($firstImage),
        base64_encode($secondImage),
    ]);

    $image = Image::of('A donut')->generate();
    $path = $image->store();
});
```

```php
// Assert queued image generations
use Laravel\Ai\Prompts\QueuedImagePrompt;

test('queues image generation', function () {
    Image::fake();

    Image::of('A donut')->queue();

    Image::assertQueued(fn (QueuedImagePrompt $prompt) => $prompt->contains('donut'));
});
```

```php
// Prevent stray image generations
test('no unexpected generations', function () {
    Image::fake()->preventStrayImages();
});
```

```php
use Laravel\Ai\Audio;
use Laravel\Ai\Prompts\AudioPrompt;

// Fake audio generation
test('generates welcome audio', function () {
    Audio::fake();

    Audio::of('Welcome to our app.')->female()->generate();

    Audio::assertGenerated(function (AudioPrompt $prompt) {
        return $prompt->contains('Welcome') && $prompt->isFemale();
    });

    Audio::assertNotGenerated(fn (AudioPrompt $prompt) => $prompt->contains('Goodbye'));
});
```

```php
use Laravel\Ai\Transcription;
use Laravel\Ai\Prompts\TranscriptionPrompt;

// Fake transcription
test('transcribes uploaded audio', function () {
    Transcription::fake(['Transcribed text from the audio file.']);

    $transcript = Transcription::fromStorage('audio.mp3')->diarize()->generate();

    Transcription::assertGenerated(function (TranscriptionPrompt $prompt) {
        return $prompt->isDiarized();
    });
});
```

## Why

- **Fast**: No image/audio generation — tests run in milliseconds
- **Deterministic**: Controlled fake responses every run
- **Assertable**: Verify prompts, aspect ratios, voices, and diarization settings; `assertNotGenerated()` / `assertNotQueued()` take a closure, not a string (only agents' `assertNotPrompted()` also accepts a string)
- **Prevent leaks**: `preventStrayImages()` / `preventStrayAudio()` catch accidental real calls

Reference: [Laravel AI SDK — Testing](https://laravel.com/docs/13.x/ai-sdk#testing)

---

title: Testing Embeddings, Reranking, Files, and Vector Stores
impact: HIGH
impactDescription: Fake data operations in tests
tags: testing, embeddings, reranking, files, vector-stores, fake, assert
---

## Testing Embeddings, Reranking, Files, and Vector Stores

**Impact: HIGH (Fake data operations in tests)**

Fake embeddings, reranking, file storage, and vector store operations to avoid real API calls and provider dependencies in tests.

## Bad Example

```php
// Real embedding generation in tests — slow, costs money, needs API key
test('stores document with embedding', function () {
    $embedding = Str::of($content)->toEmbeddings(); // Real API call
    Document::create(['content' => $content, 'embedding' => $embedding]);
});
```

## Good Example

```php
use Laravel\Ai\Embeddings;
use Laravel\Ai\Prompts\EmbeddingsPrompt;

// Fake embeddings — auto-generates vectors of proper dimensions
test('generates document embeddings', function () {
    Embeddings::fake();

    $response = Embeddings::for(['Laravel is great.'])->generate();

    Embeddings::assertGenerated(function (EmbeddingsPrompt $prompt) {
        return $prompt->contains('Laravel');
    });
});
```

```php
// Fake with specific vectors
test('generates specific embeddings', function () {
    Embeddings::fake([
        [$firstEmbeddingVector],
        [$secondEmbeddingVector],
    ]);

    $response = Embeddings::for(['Input text.'])->generate();
});
```

```php
// Prevent stray embedding calls
test('no unexpected embeddings', function () {
    Embeddings::fake()->preventStrayEmbeddings();
});
```

```php
use Laravel\Ai\Reranking;
use Laravel\Ai\Prompts\RerankingPrompt;
use Laravel\Ai\Responses\Data\RankedDocument;

// Fake reranking
test('reranks search results', function () {
    Reranking::fake();

    $response = Reranking::of(['Doc A', 'Doc B'])->rerank('query');

    Reranking::assertReranked(function (RerankingPrompt $prompt) {
        return $prompt->contains('query');
    });
});

// Fake with specific ranked results
test('returns expected ranking', function () {
    Reranking::fake([
        [
            new RankedDocument(index: 0, document: 'First', score: 0.95),
            new RankedDocument(index: 1, document: 'Second', score: 0.80),
        ],
    ]);
});
```

```php
use Laravel\Ai\Files;
use Laravel\Ai\Contracts\Files\StorableFile;
use Laravel\Ai\Files\Document;

// Fake file operations
test('stores document with provider', function () {
    Files::fake();

    Document::fromString('Hello, Laravel!', mimeType: 'text/plain')
        ->as('hello.txt')
        ->put();

    Files::assertStored(fn (StorableFile $file) =>
        (string) $file === 'Hello, Laravel!' &&
        $file->mimeType() === 'text/plain'
    );

    Files::assertNothingDeleted();
});
```

```php
use Laravel\Ai\Stores;

// Fake vector store operations (also fakes file operations)
test('creates knowledge base store', function () {
    Stores::fake();

    $store = Stores::create('Knowledge Base');

    Stores::assertCreated('Knowledge Base');

    // Assert files added to store
    $store->add(Document::fromString('Content', 'text/plain')->as('doc.txt'));
    $store->assertAdded(fn (StorableFile $file) => $file->name() === 'doc.txt');
});
```

## Why

- **Fast**: No embedding API calls or provider connections
- **Deterministic**: Controlled fake vectors and rankings
- **Comprehensive**: Fake files, stores, and all data operations in one test
- **Assertable**: Verify what was generated, stored, added, and removed

Reference: [Laravel AI SDK — Testing](https://laravel.com/docs/13.x/ai-sdk#testing)

---

## How to Use This Guide

1. **For AI Agents**: Reference specific rules by category and rule name when generating or reviewing code
2. **For Developers**: Use as a comprehensive reference for Laravel AI SDK best practices
3. **For Code Review**: Check implementations against these patterns
4. **For Testing**: Use faking patterns to test all AI features without real API calls
