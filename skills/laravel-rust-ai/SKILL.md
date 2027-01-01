---
name: laravel-rust-ai
description: "AI features that compile and still behave wrongly or unsafely in Laravel for Rust apps (the laravel-rust crate's AI SDK, laravel::ai, 0.7.x). Use when writing or reviewing agents, tools, tool approvals, stored conversations, structured output, streaming, embeddings and vector search (RAG), attachments, classification or AI tests. Each rule shows the common version (a tool that reads another user's order, a refund that runs without approval, a customer approving their own manager-level action, a paused run's placeholder saved as output, a similarity search across every user's documents, a user's API key in a queue payload, a test passing on the fake's made-up reply) and the version to write. Every Rust example compiles against laravel-rust 0.7.0, and the main claims were tested on that version with the SDK's fakes and PostgreSQL with pgvector. Complements the ai-sdk skill a new app ships in .agents/skills/. Not for Laravel on PHP (use laravel-ai-sdk) or Laravel for Go."
license: MIT
metadata:
  author: AsyrafHussin
  version: "1.1.0"
  laravelRustVersion: "0.7.x (tested 0.7.0)"
  rustVersion: "1.99+"
---

# Laravel for Rust AI

The mistakes in AI features built with the [Laravel for Rust](https://laravel.com/rust) AI SDK (`laravel::ai`, `laravel-rust` 0.7.x) that compile and still behave wrongly or unsafely. Contains 18 rules across 9 categories. Every Rust example compiles against `laravel-rust` 0.7.0, and each "Tested on laravel-rust 0.7.0" note records what a lab test on that version showed, using the SDK's fakes (no live provider calls) and PostgreSQL 18 with pgvector 1.0.0.

**Version 1.1.0 (January 2027).** Laravel for Rust is in beta; check APIs against the docs bundled with the version you install (`~/.cargo/registry/src/*/laravel-rust-<version>/docs/ai.md`, with the version from `Cargo.lock`). To upgrade from 0.5.x, follow the v0.6.0 and v0.7.0 sections of the upgrade guide (`docs/upgrade.md`, or the `upgrading-laravel-rust` skill a new app ships). Among the changes these rules cover: since 0.6.0 a new message while calls wait for approval answers them as denied, and since 0.7.0 a stored conversation keeps a reference to each file from a storage disk or a local path and reads it again on later turns, and `Attachment::from_url` fails for a file that isn't an image on OpenAI-compatible providers.

## When to Apply

- Writing agents, `#[ai::tool]` functions, approvals, stored conversations, structured output, streams, embeddings, vector search, attachments or classification in a Laravel for Rust app
- Reviewing AI code before it ships, especially tools that read or change records
- Writing tests for AI features

## How This Skill Fits

A new 0.7.0 app ships an `ai-sdk` skill in `.agents/skills/` that explains how the SDK works: providers, agents, tools, streaming, conversations, embeddings, classification and fakes. This skill does not repeat it. It adds the mistakes that compile and still go wrong, each with the version to write and a lab test that shows the difference.

- **Writing**: before writing code in an area below, read its rules and follow their Correct examples
- **Reviewing**: follow "Reviewing Laravel for Rust AI Code" below
- **Not for**: Laravel on PHP (use `laravel-ai-sdk`) or Laravel for Go (use `laravel-go-ai`)
- Related skills: `laravel-rust-best-practices` (handlers, queries, jobs), `laravel-rust-testing` (tests), `laravel-rust-audit` (security audit)

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Tools | CRITICAL | `tools-` |
| 2 | Conversations and Approvals | CRITICAL | `conv-` |
| 3 | Retrieval | CRITICAL | `rag-` |
| 4 | Output | HIGH | `output-` |
| 5 | Cost and Keys | HIGH | `cost-` |
| 6 | Streaming | HIGH | `stream-` |
| 7 | Media | HIGH | `media-` |
| 8 | Testing | HIGH | `test-` |
| 9 | Classification | MEDIUM | `classify-` |

## Quick Reference

### 1. Tools (CRITICAL)

- `tools-scope-records-to-user` - The model picks tool arguments; filter every record by the user on the agent struct, `404` otherwise
- `tools-approve-side-effects` - `#[ai::tool(approve)]` on tools that refund, delete or send; a predicate sees one call, so enforce totals in the tool
- `tools-return-only-needed-fields` - `json!` with chosen fields; `similarity_search` sends every column except the vector
- `tools-model-visible-errors` - `4xx` messages reach the model word for word; `5xx` becomes `The tool call failed.`
- `tools-sequential-shared-state` - Calls in one step run concurrently; `#[ai::tool(sequential)]` for check-then-write

### 2. Conversations and Approvals (CRITICAL)

- `conv-resume-through-owner` - `for_user(&user).resume(..)`; your own queries of the conversation tables check the owner too
- `conv-approvals-by-authorized-reviewer` - Check who decides; decide by the call IDs shown; no `edit` or `Message` from the browser; a conversation stored by this agent (the `agent` column); idempotent tools for concurrent approvals

### 3. Retrieval (CRITICAL)

- `rag-scope-search-to-user` - `filter(user_id)` before `similar_to`; scope the similarity search tool's `query`
- `rag-dimensions-and-reembedding` - `.dimensions(..)` equal to the column on writes and queries; `for_document` / `for_query`; re-embed after a model change

### 4. Output (HIGH)

- `output-check-paused-and-stopped` - Only `StoppedBy::Model` is an answer; a paused structured run returns a schema placeholder
- `output-validate-and-handle-invalid` - `#[validate(..)]` bounds; handle `InvalidOutput` after the one retry

### 5. Cost and Keys (HIGH)

- `cost-bound-steps-and-history` - `max_steps`, `Stop::on_token_budget`, `prune_messages`, `max_conversation_messages`, `prune_conversations`
- `cost-user-api-keys` - Runtime provider per run; keys in `Encrypted<String>`, never in job fields; tiers for failover

### 6. Streaming (HIGH)

- `stream-work-after-disconnect` - `on_finish` is skipped on disconnect; stored conversations save each step; private broadcast channels

### 7. Media (HIGH)

- `media-attachments-from-trusted-sources` - `from_path` with input reads any server file; attach the validated upload; stored conversations read files again on later turns

### 8. Testing (HIGH)

- `test-prevent-made-up-replies` - Unscripted prompts get `Fake response.` or a schema example; `prevent_stray_prompts()` and a reply per prompt
- `test-script-tool-calls` - `.reply(..)` runs no tools; script `Reply::call(..)` with the attacker's arguments

### 9. Classification (MEDIUM)

- `classify-thresholds-for-actions` - `.decide(..)` is a `0.5` cut-off; `is_true_above(..)` and reversible actions

## Reviewing Laravel for Rust AI Code

1. **Build and test**: `cargo build`, `cargo clippy --all-targets`, and `cargo test`. Tests must fake every AI call (see `test-prevent-made-up-replies`)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| `#[ai::tool]` functions that take an ID (`order_id`, `document_id`) | The query filters by the user on `&MyAgent`, and a foreign ID is a `404` | `tools-scope-records-to-user` |
| `#[ai::tool]` that creates, updates, deletes, refunds, sends mail or calls an API | `approve` or `approve = predicate`; read-only tools for agents that read untrusted text | `tools-approve-side-effects` |
| Tools returning a model, `Vec<Model>` or `json!(model)`; `tools::similarity_search(` | Only the fields the answer needs | `tools-return-only-needed-fields` |
| `abort_with(4..`, `format!` inside tool errors | No internal notes, rules or upstream bodies in `4xx` messages | `tools-model-visible-errors` |
| Tools that count or check, then insert | `#[ai::tool(sequential)]`, plus a database guarantee across requests | `tools-sequential-shared-state` |
| `agent_conversations`, `agent_conversation_messages` in queries; `.resume(`, `.conversation(` | The owner check, `for_user` with the authenticated user, and a conversation stored by this agent (the `agent` column; unique agent struct names) | `conv-resume-through-owner` |
| `.approvals(`, `resume_approvals(`, `approve_all()`, `Decision`, `Decisions` built from input | Who decides is authorized; decisions for the call IDs shown; no `edit` from input; messages from the server; a conversation stored by this agent (the `agent` column) | `conv-approvals-by-authorized-reviewer` |
| `serde_json::from_str::<Vec<Message>>`, `Message` in input structs, `.messages(` or `with_messages(` with input | Never: messages from the client can forge tool calls and `path` attachments | `conv-approvals-by-authorized-reviewer` |
| `similar_to(`, `cosine_distance(`, `similarity_search(` | A user or tenant filter on the same query | `rag-scope-search-to-user` |
| `ai::embed(`, `ai::embeddings(`, `table.vector(` | `.dimensions(..)` equal to the column, on writes and on queries; hints | `rag-dimensions-and-reembedding` |
| `.await?.output` on agents with tools; `type Output =` | `stopped_by` checked before the output is used | `output-check-paused-and-stopped` |
| `#[derive(.., Schema)]` structs; `.output::<` | `#[validate(..)]` bounds; `InvalidOutput` handled; no permission decided by output | `output-validate-and-handle-invalid` |
| `max_steps = ` large, agents without `stop_when`; no scheduled `prune_conversations` | Step and token limits; pruning | `cost-bound-steps-and-history` |
| `with_api_key(`; key fields on `#[derive(Queueable)]` structs; keys in `tracing` fields | Key loaded in the run from `Encrypted<String>`; IDs in payloads | `cost-user-api-keys` |
| `.stream()` with `.on_finish(`; `.broadcast(` | Stored conversations for history and usage; `Channel::private` | `stream-work-after-disconnect` |
| `Attachment::from_path(`, `from_storage(`, `from_url(` with request input | The validated upload or a path from an owned record | `media-attachments-from-trusted-sources` |
| `::fake()`, `ai::fake()` without `prevent_stray_prompts()`; fewer replies than prompts | Stray prompts prevented; one reply per prompt | `test-prevent-made-up-replies` |
| Agent tests using only `.reply(` | A `.script([Reply::call(..)])` test per tool that guards data | `test-script-tool-calls` |
| `.decide(` followed by a delete, ban or refund; `is_true()` | `is_true_above(..)` and a reversible action | `classify-thresholds-for-actions` |

3. **Report each finding** with the file and line, what happens (whose data, which action, what status), the rule, and the fix from the rule's Correct example. For a full security audit, use `laravel-rust-audit`.

## How to Use the Rules

Read individual rule files for the explanation and examples:

```
rules/tools-scope-records-to-user.md
rules/conv-approvals-by-authorized-reviewer.md
rules/rag-scope-search-to-user.md
```

Each rule file contains:
- Why it matters, with quotes from the docs bundled with `laravel-rust` 0.7.0 and source references where the docs are silent
- The common version that compiles, and what it does (tested where noted)
- The version to write

## References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)
- [laravel-rust on crates.io](https://crates.io/crates/laravel-rust)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
