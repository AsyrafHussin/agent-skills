# Laravel for Rust AI

AI features built with the [Laravel for Rust](https://laravel.com/rust) AI SDK (`laravel::ai`, `laravel-rust` 0.7.x): the mistakes that compile and still behave wrongly or unsafely, and the version to write. 18 rules across 9 categories.

**Version:** 1.1.0 (January 2027)

**Targets:** `laravel-rust` 0.7.x with the `ai` Cargo feature; every Rust example compiles against 0.7.0, and rules say which claims were tested (with the SDK's fakes, and PostgreSQL 18 with pgvector 1.0.0 for vector search)

## Overview

A new 0.7.0 app ships an `ai-sdk` skill that explains the SDK. This skill covers what goes wrong with it. Each of these compiles; the rules say which were tested on 0.7.0:

- A tool that loads a record by the ID the model passes returns another user's order
- A refund tool without `approve` runs the moment the model asks, and an approval predicate sees one call, so split refunds pass it
- A customer posting the decisions approves their own manager-level refund; `approve_all()` approves a call the reviewer never saw; a new message answers the waiting calls as denied, so a late decision gets `409`; an `edit` decision raises the amount without asking the approval predicate again; messages sent back by the browser can carry a tool call the model never made
- A query of the conversation tables by ID alone serves anyone's chat
- A structured-output run that paused for approval returns `Ok` with a placeholder built from the schema (`"example"`, `false`)
- `similar_to` without a user filter puts another user's document into the prompt
- A provider with a different default embedding size breaks every write and string search on a fixed `vector` column
- A tool returning a whole model, or the built-in `similarity_search` tool, sends internal notes to the model
- A `4xx` tool error built with `format!` shows internal details to the model; two calls in one step both pass a limit check
- A user's API key on a job struct sits in plain text in the jobs table
- `on_finish` on a stream is skipped when the browser disconnects
- `Attachment::from_path` with a request path sends the app's `.env` to the provider; a stored conversation sends the file as it is on each later turn
- `.decide(..)` acts at a probability of 0.5
- An unscripted prompt under a fake gets a made-up reply (`Fake response.`), and `.reply(..)` tests never run the tools

Not for Laravel on PHP (use `laravel-ai-sdk`) or Laravel for Go (use `laravel-go-ai`).

## Categories

### 1. Tools (Critical)
User-scoped records, approvals for side effects, only the needed fields, model-visible errors, sequential tools.

### 2. Conversations and Approvals (Critical)
Owner-checked conversations, approvals from stored state decided by an authorized reviewer.

### 3. Retrieval (Critical)
User filters before similarity ranking, dimensions pinned to the column, hints, re-embedding.

### 4. Output (High)
Checking why a run stopped, schema bounds, handling `InvalidOutput`.

### 5. Cost and Keys (High)
Step, token and history limits, pruning, per-run user API keys.

### 6. Streaming (High)
Work that must survive a disconnect, private broadcast channels.

### 7. Media (High)
Attachments from uploads and owned records, private storage, queued generation.

### 8. Testing (High)
Stray-prompt guards against made-up replies, scripted tool calls.

### 9. Classification (Medium)
Explicit thresholds before acting on a classification.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `tools-scope-records-to-user` | Tools | CRITICAL |
| `tools-approve-side-effects` | Tools | CRITICAL |
| `tools-return-only-needed-fields` | Tools | HIGH |
| `tools-model-visible-errors` | Tools | HIGH |
| `tools-sequential-shared-state` | Tools | HIGH |
| `conv-resume-through-owner` | Conversations and Approvals | CRITICAL |
| `conv-approvals-by-authorized-reviewer` | Conversations and Approvals | CRITICAL |
| `rag-scope-search-to-user` | Retrieval | CRITICAL |
| `rag-dimensions-and-reembedding` | Retrieval | HIGH |
| `output-check-paused-and-stopped` | Output | HIGH |
| `output-validate-and-handle-invalid` | Output | HIGH |
| `cost-bound-steps-and-history` | Cost and Keys | HIGH |
| `cost-user-api-keys` | Cost and Keys | HIGH |
| `stream-work-after-disconnect` | Streaming | HIGH |
| `media-attachments-from-trusted-sources` | Media | HIGH |
| `test-prevent-made-up-replies` | Testing | HIGH |
| `test-script-tool-calls` | Testing | HIGH |
| `classify-thresholds-for-actions` | Classification | MEDIUM |

## Usage

```
Review the tools on this Laravel for Rust agent
Add tool approvals for refunds to my Laravel for Rust support agent
Write tests for my Laravel for Rust RAG endpoint
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-ai
```

## License

MIT
