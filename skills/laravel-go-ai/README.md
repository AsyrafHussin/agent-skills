# Laravel for Go AI

Mistakes in AI features built with the [Laravel for Go](https://laravel.com/go) AI SDK (`go.laravel.com/ai` and `go.laravel.com/aitest`, 0.5.x) that compile and still behave wrongly or unsafely, and the version to write. 21 rules across 7 categories.

**Version:** 1.0.0 (December 2026)

**Targets:** `go.laravel.com` 0.5.x on Go 1.27+; every Go example compiles against v0.5.0, and rules name the lab test behind each tested claim

## Overview

A new app ships an `ai-sdk` skill that explains the SDK. This skill covers what goes wrong when using it. Each of these compiles; the rules say which were tested on v0.5.0:

- A tool that trusts the `order_id` the model picked returns another user's order
- A refund tool runs the moment the model asks, and a comment with injected instructions makes an agent delete the user's notes
- A tool's error text, internal hosts included, is sent to the model
- A conversation continued without an owner shows one user's history to another
- A client's approval can carry `arguments` that replace the refund the user saw
- The customer approves a refund that needs a manager, and a sealed approval token works twice
- `res.Response()` sends tool results to the browser
- `MaxSteps(50)` lets one question run 50 paid model calls
- Failover from a user's own key to the app's provider bills the app
- `ai.SimilaritySearch` ranks every user's rows
- A `vector(1536)` column passes tests and fails against Laravel Cloud's 3,072-dimension vectors
- `ai.Decide` rejects a comment at probability 0.55
- `ai.FromStorage(in.Path)` sends any file the client names to the provider
- Unscripted fakes answer `Fake response.` and "yes, 0.9", so tests pass whatever the code sends

Not for Laravel on PHP (use `laravel-ai-sdk`) or Laravel for Rust (use `laravel-rust-ai`).

## Categories

### 1. Tools (Critical)
IDs from the model scoped to the user, approval for tools that change things, no acting tools on agents that read untrusted text, safe error messages, parallel calls only for reads.

### 2. Conversations and Approvals (Critical)
The owner on every conversation call, decisions built on the server, the right approver, approved calls that run once, the history window and pruning.

### 3. Retrieval and Attachments (Critical)
Similarity search limited to the user's rows, attachments found through the user's records, embedding dimensions that match the vector column.

### 4. Output and Responses (High)
Limits in the output schema with the invalid output error handled, responses that send only the answer.

### 5. Cost and Providers (High)
Step limits, token budgets and pruned messages, users' own keys without a fallback to the app's key.

### 6. Testing (High)
Scripted answers and stray-call failures for every fake, scripted tool calls that run the real tools.

### 7. Classification and Media (Medium)
Classification thresholds with a review band, media generated in queued jobs and stored privately.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `tools-scope-ids-to-the-user` | Tools | CRITICAL |
| `tools-approve-side-effects` | Tools | CRITICAL |
| `tools-untrusted-content-cannot-act` | Tools | CRITICAL |
| `tools-errors-reach-the-model` | Tools | HIGH |
| `tools-concurrency-for-reads-only` | Tools | HIGH |
| `conv-pass-the-owner` | Conversations and Approvals | CRITICAL |
| `conv-decisions-from-the-server` | Conversations and Approvals | CRITICAL |
| `conv-approver-must-be-authorized` | Conversations and Approvals | CRITICAL |
| `conv-approvals-run-once` | Conversations and Approvals | HIGH |
| `conv-limit-and-prune-history` | Conversations and Approvals | MEDIUM |
| `rag-scope-search-to-the-user` | Retrieval and Attachments | CRITICAL |
| `rag-attachments-from-trusted-paths` | Retrieval and Attachments | CRITICAL |
| `rag-dimensions-match-the-column` | Retrieval and Attachments | HIGH |
| `output-validate-in-the-schema` | Output and Responses | HIGH |
| `output-response-sends-tool-results` | Output and Responses | HIGH |
| `cost-bound-the-loop` | Cost and Providers | HIGH |
| `cost-user-keys-without-fallback` | Cost and Providers | HIGH |
| `test-prevent-stray-calls` | Testing | HIGH |
| `test-script-tool-calls` | Testing | HIGH |
| `media-classify-with-thresholds` | Classification and Media | MEDIUM |
| `media-queue-and-store-private` | Classification and Media | MEDIUM |

## Usage

```
Review this Laravel for Go agent and its tools for security problems
Add a refund tool with approval to my Laravel for Go support agent
Why does my pgvector insert fail in production but pass in tests?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-ai
```

## License

MIT
