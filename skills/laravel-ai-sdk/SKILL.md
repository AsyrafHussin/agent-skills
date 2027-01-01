---
name: laravel-ai-sdk
description: "Laravel AI SDK for building AI-powered features. Use when creating agents or sub-agents, classifying text, generating images or audio, working with embeddings, vector search, or testing AI features. Triggers on tasks involving laravel/ai, AI agents, sub-agents, tool-calling, classification or decide(), structured output, streaming, prompt caching, embeddings, reranking, or AI faking in tests. Not for Laravel for Rust or Laravel for Go apps (laravel-rust crate, go.laravel.com module): use laravel-rust-ai or laravel-go-ai."
license: MIT
metadata:
  author: Laravel Community
  version: "1.2.3"
  laravelVersion: "13.x"
  phpVersion: "8.3+"
---

# Laravel AI SDK

Comprehensive guide for building AI-powered features with the Laravel AI SDK (`laravel/ai`). Contains 21 rules across 8 categories covering agents, tools, sub-agents, tool approval, classification, media generation, embeddings, vector stores, and testing.

**Version 1.2.3 (December 2026).** Targets `laravel/ai` ^1.0, tested on 1.7 (1.7.0).

## When to Apply

Reference these guidelines when:
- Creating AI agents with instructions, tools, and structured output
- Prompting agents with conversation context
- Streaming or queueing agent responses
- Writing step middleware, stopping runs, or tracking token usage and cost
- Requiring human approval before a tool runs
- Delegating to specialist sub-agents
- Classifying text into yes/no answers, choices, or scores
- Generating images, audio, or transcriptions
- Creating and querying vector embeddings
- Building RAG (retrieval-augmented generation) features
- Testing AI features with fakes and assertions

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: it assumes a Laravel PHP backend. Use the `ai-sdk` skill the app ships in `.agents/skills/`, the version-matched docs bundled with the crate, and `laravel-rust-ai` for the mistakes that compile.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: it assumes a Laravel PHP backend. Use the `ai-sdk` skill the app ships in `.agents/skills/`, the version-matched docs bundled with the module, and `laravel-go-ai` for the mistakes that compile.

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Agents | CRITICAL | `agent-` |
| 2 | Tools | HIGH | `tool-` |
| 3 | Embeddings & Search | HIGH | `embed-` |
| 4 | Classification | MEDIUM | `classify-` |
| 5 | Media Generation | MEDIUM | `media-` |
| 6 | Files & Storage | MEDIUM | `files-` |
| 7 | Infrastructure | MEDIUM | `infra-` |
| 8 | Testing | HIGH | `test-` |

## Quick Reference

### 1. Agents (CRITICAL)

- `agent-create-configure` - Create agents with artisan, PHP attribute configuration, Laravel Cloud and Open Responses providers
- `agent-prompting` - Prompt agents, conversation context, RemembersConversations, ownership check before `continue()`, conversation titles
- `agent-structured-output` - Structured output with JSON schema
- `agent-streaming-async` - Streaming, broadcasting, and queueing responses; cut-off streams throw
- `agent-middleware` - Step middleware (`PendingStep`), `then()` on `StepResponse`, `Stop::when()` / `Stop::unless()`
- `agent-caching-usage` - `#[CacheInstructions]` / `#[CacheToolDefinitions]` / `#[CacheMessages]`, `inputTokens` / `outputTokens`, cost per token category, usage of failed steps
- `agent-anonymous` - Anonymous agents and `Str::summarize()` for quick interactions

### 2. Tools (HIGH)

- `tool-create` - Create custom tools with schema and `handle(Request $request)`; dependencies via the constructor
- `tool-provider` - Provider tools: WebSearch, WebFetch, FileSearch, SimilaritySearch, which providers run them, and the warning when one is dropped
- `tool-approval` - Human approval with `Approvable`, `InteractsWithApprovals`, `Decisions`, and a conversation ownership check
- `tool-sub-agents` - Agents as tools with `CanActAsTool`; no approvals inside sub-agents; usage and streaming

### 3. Embeddings & Search (HIGH)

- `embed-generate-cache` - Generate, store, and cache vector embeddings
- `embed-rerank` - Rerank documents and collections by relevance

### 4. Classification (MEDIUM)

- `classify-questions` - `Classification` with `Boolean` / `Choice` / `Score`, thresholds, `decide()` on strings and collections, faking

### 5. Media Generation (MEDIUM)

- `media-images` - Generate, store, and queue images; OpenAI edit masks
- `media-audio-transcription` - Text-to-speech and speech-to-text, including from a URL

### 6. Files & Storage (MEDIUM)

- `files-vector-stores` - File storage, vector stores for RAG, and listing store documents

### 7. Infrastructure (MEDIUM)

- `infra-failover` - Failover on `FailoverableException` only, model per provider, OpenRouter errors in a 200

### 8. Testing (HIGH)

- `test-agents` - Fake agents (closure receives the prompt string), assert prompts, prevent stray prompts
- `test-media` - Fake images, audio, and transcriptions
- `test-data` - Fake embeddings, reranking, files, and vector stores (including `documents()` and `withDocuments()`)

## Essential Patterns

### Creating an Agent

```php
<?php

namespace App\Ai\Agents;

use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Promptable;

class SalesCoach implements Agent
{
    use Promptable;

    public function instructions(): string
    {
        return 'You are a sales coach, analyzing transcripts and providing feedback.';
    }
}
```

### Prompting

```php
use App\Ai\Agents\SalesCoach;

$response = SalesCoach::make()->prompt('Analyze this sales transcript...');

return (string) $response;
```

### Generating Images

```php
use Laravel\Ai\Image;

$image = Image::of('A donut sitting on the kitchen counter')
    ->landscape()
    ->generate();

$path = $image->store();
```

### Generating Embeddings

```php
use Illuminate\Support\Str;

$embeddings = Str::of('Napa Valley has great wine.')->toEmbeddings();
```

### Testing

```php
use App\Ai\Agents\SalesCoach;

SalesCoach::fake(['First response', 'Second response']);

SalesCoach::make()->prompt('Analyze this...');

SalesCoach::assertPrompted('Analyze this...');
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
