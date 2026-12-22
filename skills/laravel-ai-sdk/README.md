# Laravel AI SDK

Comprehensive guide for building AI-powered features with the Laravel AI SDK (`laravel/ai`). 21 rules across 8 categories.

**Version:** 1.2.0 (December 2026)

**Targets:** `laravel/ai` ^1.0, tested on 1.7 (1.7.0)

## Overview

This skill provides guidance for:
- Creating and configuring AI agents
- Step middleware, prompt caching, and token usage
- Human approval for sensitive tools
- Building custom tools, using provider tools, and delegating to sub-agents
- Classifying text with typed, probability-backed answers
- Generating images, audio, and transcriptions
- Creating and querying vector embeddings
- Managing files and vector stores for RAG
- Testing AI features with fakes and assertions

## Categories

### 1. Agents (Critical)
Create agents with instructions, tools, structured output, streaming, step middleware, prompt caching, and usage tracking.

### 2. Tools (High)
Build custom tools with JSON schemas, require human approval for sensitive ones, use provider tools like WebSearch, WebFetch, FileSearch, and delegate to sub-agents.

### 3. Embeddings & Search (High)
Generate embeddings, cache them, query with pgvector, and rerank results.

### 4. Classification (Medium)
Ask yes/no, choice, and score questions and act on probability thresholds; `decide()` on strings and collections.

### 5. Media Generation (Medium)
Generate images and audio. Transcribe speech to text.

### 6. Files & Storage (Medium)
Store files with AI providers. Create vector stores for retrieval-augmented generation.

### 7. Infrastructure (Medium)
Automatic provider failover for resilience.

### 8. Testing (High)
Fake agents, classification, images, audio, embeddings, and vector stores. Assert prompts and generations.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `agent-create-configure` | Agents | CRITICAL |
| `agent-prompting` | Agents | CRITICAL |
| `agent-structured-output` | Agents | HIGH |
| `agent-streaming-async` | Agents | HIGH |
| `agent-middleware` | Agents | MEDIUM |
| `agent-caching-usage` | Agents | MEDIUM |
| `agent-anonymous` | Agents | MEDIUM |
| `tool-create` | Tools | HIGH |
| `tool-provider` | Tools | HIGH |
| `tool-approval` | Tools | HIGH |
| `tool-sub-agents` | Tools | HIGH |
| `embed-generate-cache` | Embeddings & Search | HIGH |
| `embed-rerank` | Embeddings & Search | MEDIUM |
| `classify-questions` | Classification | MEDIUM |
| `media-images` | Media Generation | MEDIUM |
| `media-audio-transcription` | Media Generation | MEDIUM |
| `files-vector-stores` | Files & Storage | MEDIUM |
| `infra-failover` | Infrastructure | MEDIUM |
| `test-agents` | Testing | HIGH |
| `test-media` | Testing | HIGH |
| `test-data` | Testing | HIGH |
