---
name: laravel-go-ai
description: "Mistakes in AI features built with the Laravel for Go AI SDK (go.laravel.com/ai, 0.7.x) that compile and still behave wrongly or unsafely. Use when writing or reviewing agents, tools, tool approvals, stored conversations, structured output, embeddings and vector search, classification, media generation, per-user provider keys, or AI tests in a Laravel for Go app. Each rule shows the common version (a tool that reads another user's order, a refund the model runs without asking, an approval that runs twice, a search that answers from another user's documents, a test that passes because the fake said yes) and the version to write. Every Go example compiles against go.laravel.com v0.7.0, and the main claims were tested with the SDK's fakes and PostgreSQL with pgvector. Complements the ai-sdk skill a new app ships in .agents/skills/. Not for Laravel on PHP (use laravel-ai-sdk) or Laravel for Rust (use laravel-rust-ai)."
license: MIT
metadata:
  author: AsyrafHussin
  version: "1.1.0"
  laravelGoVersion: "0.7.x (tested 0.7.0)"
  goVersion: "1.27+"
---

# Laravel for Go AI

Mistakes in AI features built with the [Laravel for Go](https://laravel.com/go) AI SDK (`go.laravel.com/ai` and `go.laravel.com/aitest`, 0.7.x) that compile and still behave wrongly or unsafely. Contains 21 rules across 7 categories. Every Go example compiles against `go.laravel.com` v0.7.0, and each "Tested on go.laravel.com v0.7.0" note names the lab test that showed it.

**Version 1.1.0 (January 2027).** Laravel for Go is in beta, and a minor version before 1.0 may change the API; check APIs against the docs bundled with the version you install (`go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path; read `ai.md` there). To move an app to a new release, use the `upgrading-laravel-go` skill the app ships.

## When to Apply

- Adding or reviewing agents, tools, tool approvals or stored conversations
- Adding embeddings, vector columns, similarity search or RAG
- Adding classification, image, audio or transcription features
- Letting users bring their own provider keys
- Writing tests for AI features with `aitest`

## How This Skill Fits

A new app ships an `ai-sdk` skill in `.agents/skills/` that explains how the SDK works: providers, agents, tools, streaming, conversations, embeddings and fakes. This skill does not repeat it. It adds the mistakes that compile and still go wrong, each with the version to write and a lab test that proves the difference.

- **Writing**: before writing code in an area below, read its rules and follow their Correct examples
- **Reviewing**: follow "Reviewing AI Features" below
- Related skills: `laravel-go-best-practices` (handlers, data, jobs), `laravel-go-testing` (tests), `laravel-go-database` (PostgreSQL), `laravel-ai-sdk` (Laravel on PHP), `laravel-rust-ai` (Laravel for Rust)

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Tools | CRITICAL | `tools-` |
| 2 | Conversations and Approvals | CRITICAL | `conv-` |
| 3 | Retrieval and Attachments | CRITICAL | `rag-` |
| 4 | Output and Responses | HIGH | `output-` |
| 5 | Cost and Providers | HIGH | `cost-` |
| 6 | Testing | HIGH | `test-` |
| 7 | Classification and Media | MEDIUM | `media-` |

## Quick Reference

### 1. Tools (CRITICAL)

- `tools-scope-ids-to-the-user` - The model picks tool arguments; limit every ID by `models.CurrentUser(ctx)`
- `tools-approve-side-effects` - `.NeedsApproval()` on refunds, deletes and sends; a `NeedsApprovalWhen` predicate reads arguments the model chose
- `tools-untrusted-content-cannot-act` - An agent that reads comments, pages or uploads gets no acting tools; instructions are not secret
- `tools-errors-reach-the-model` - A tool's `err.Error()` is sent to the model; log the details, return a short message
- `tools-concurrency-for-reads-only` - `ToolConcurrency(n)` runs one step's calls at once; keep the default for tools that write

### 2. Conversations and Approvals (CRITICAL)

- `conv-pass-the-owner` - Without an owner any ID loads; a guest's owner is empty; routes behind `auth.Authenticate`
- `conv-decisions-from-the-server` - Client decisions can carry `arguments`; build `ai.Approve`/`ai.Deny` from a call ID and a yes or no; check the pausing agent
- `conv-approver-must-be-authorized` - When a manager must approve, check the manager and resume as the customer
- `conv-approvals-run-once` - A sealed token can be resumed again; resume stored turns (run once since v0.7.0, `409` after a crash mid-tool), check the agent, and key the tool's write on what it is for
- `conv-limit-and-prune-history` - 100 stored messages per turn by default; `MaxConversationMessages`, scheduled `PruneConversations`

### 3. Retrieval and Attachments (CRITICAL)

- `rag-scope-search-to-the-user` - `SimilaritySearch` ranks the whole table; `SimilaritySearchUsing` with the user from `ctx` and chosen columns
- `rag-attachments-from-trusted-paths` - `FromStorage`/`FromPath` read any path they get, again on every later turn since v0.7.0; attach by the user's record
- `rag-dimensions-match-the-column` - Set `LARAVEL_CLOUD_EMBEDDING_DIMENSIONS` to the column's size; the fake's 1536 hides a mismatch

### 4. Output and Responses (HIGH)

- `output-validate-in-the-schema` - `ai:"enum=..,min=..,max=.."` tags; handle `*ai.InvalidOutputError` after the one retry
- `output-response-sends-tool-results` - `res.Response()` includes `tool_calls` and `tool_results`; send the answer only

### 5. Cost and Providers (HIGH)

- `cost-bound-the-loop` - Few steps, `TokenBudgetExceeds`, `PruneMessages`; handle `*ai.TooManyStepsError`
- `cost-user-keys-without-fallback` - `ai.Anthropic(key)` per request; no `Failover` to the app's provider; key encrypted

### 6. Testing (HIGH)

- `test-prevent-stray-calls` - Unscripted fakes answer `Fake response.` and 0.9; script answers, `PreventStray`, assert inputs
- `test-script-tool-calls` - `aitest.Call` runs the real tool; script another user's ID and assert the result

### 7. Classification and Media (MEDIUM)

- `media-classify-with-thresholds` - `ai.Decide` flips at 0.5; act above a high threshold, review the middle
- `media-queue-and-store-private` - Images in a job with a longer `Timeout` than the call's; not on `ai.Disk("public")`

## Reviewing AI Features

1. **Build, vet and test**: `go build ./...`, `go vet ./...`, `go test ./...`. The compiler checks the SDK's types; it does not catch the mistakes below, which all compile
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| `ai.Function(` | Every ID or path in `In` is limited by the user from `ctx` | `tools-scope-ids-to-the-user` |
| Tools that create, update, delete, pay or send | `.NeedsApproval()`; limits inside the tool, not only in a predicate | `tools-approve-side-effects` |
| Agents whose prompt, tools or attachments carry text other people wrote | No acting tools on that agent, or approval on each; no secrets in `Instructions` | `tools-untrusted-content-cannot-act` |
| `return ..., err` and `fmt.Errorf(.. %s/%v/%w ..)` inside tool functions | A short message for the model; details in `slog.ErrorContext` | `tools-errors-reach-the-model` |
| `ToolConcurrency(` | Every tool on that agent only reads | `tools-concurrency-for-reads-only` |
| `.Continue(`, `.Resume(`, `Conversations().` | An owner is passed, and the route is behind `auth.Authenticate` | `conv-pass-the-owner` |
| `ai.Decisions` or `ai.ApprovalDecision` in request structs; `r.JSON[` near `Resume`/`ContinueWith` | Decisions built on the server from a call ID and a yes or no | `conv-decisions-from-the-server` |
| Approval routes for actions that need staff | The approver is checked; the turn resumes as the customer | `conv-approver-must-be-authorized` |
| `ContinueWith(`, `ApprovalToken` from clients; `.Resume(` without a check of the pausing agent; tools that `model.Create` | Stored turns with `Resume` after an agent check; writes with a unique key for what they are for | `conv-approvals-run-once` |
| `ForUser(`, `Conversation(` without `MaxConversationMessages`; no `PruneConversations` in the schedule | A history window and a retention period | `conv-limit-and-prune-history` |
| `ai.SimilaritySearch[` | Limited to the user; only needed columns | `rag-scope-search-to-the-user` |
| `ai.FromPath(`, `ai.FromStorage(`, `ai.FromDisk(`, `ai.FromURL(` with request input | A path from the user's own record; allow-listed URLs | `rag-attachments-from-trusted-paths` |
| `table.Vector(` | The size matches the configured embedding dimensions in `.env` | `rag-dimensions-match-the-column` |
| `AgentOf[`, `Output[`, `Structured[` | `ai:` limits on fields; `*ai.InvalidOutputError` handled | `output-validate-in-the-schema` |
| `res.Response()` | Tool results may go to the browser | `output-response-sends-tool-results` |
| `MaxSteps(` above 10; agents with tools and no `StopWhen` | A token budget, pruned messages, `*ai.TooManyStepsError` handled | `cost-bound-the-loop` |
| `ai.OpenAI(`, `ai.Anthropic(` and other runtime targets; `Failover(` | No app provider after a user's key; the key encrypted and never logged | `cost-user-keys-without-fallback` |
| `aitest.New(`, `aitest.Fake*(` | Scripted answers, `PreventStray*`, assertions on inputs | `test-prevent-stray-calls` |
| Agent tests with only `aitest.Text` / `aitest.Structured` | A scripted `aitest.Call` for the tool's dangerous case | `test-script-tool-calls` |
| `ai.Decide(`, `.Bool(`, `IsTrue()` before a write or delete | A high threshold and a review band | `media-classify-with-thresholds` |
| `ai.Image(`, `ai.Audio(` in handlers; `ai.Disk("public")` | A queued job with a longer `Timeout`; a private disk | `media-queue-and-store-private` |

3. **Report each finding** with the file and line, what happens (the data leaked, the action run, the cost), the rule, and the fix from the rule's Correct example.

## How to Use the Rules

Read individual rule files for the explanation and examples:

```
rules/tools-scope-ids-to-the-user.md
rules/conv-decisions-from-the-server.md
rules/rag-scope-search-to-the-user.md
```

Each rule file contains:
- Why it matters, with quotes from the docs (and a few source files) bundled with `go.laravel.com` v0.7.0
- The common version, as a complete Go file that compiles, and what it does (with the test that showed it)
- The version to write

## References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
