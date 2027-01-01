# Laravel for Rust AI - Complete Guide

**Version:** 1.1.0
**Laravel for Rust:** 0.7.x (tested 0.7.0)
**Rust:** 1.99+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

AI features built with the Laravel for Rust AI SDK (`laravel::ai`, the `laravel-rust` crate's `ai` feature) that compile and still behave wrongly or unsafely. Contains 18 rules across 9 categories. Each rule shows the common version and the version to write. Every Rust example compiles against `laravel-rust` 0.7.0, and each "Tested on laravel-rust 0.7.0" note records what a lab test on that version showed, using the SDK's fakes (no live provider calls).

Laravel for Rust is in beta: check APIs against the docs bundled with the installed version (`~/.cargo/registry/src/*/laravel-rust-<version>/docs`, with the version from `Cargo.lock`). To upgrade from 0.5.x, follow the v0.6.0 and v0.7.0 sections of the upgrade guide (`docs/upgrade.md`, or the `upgrading-laravel-rust` skill a new app ships). This guide complements the `ai-sdk` skill a new app ships in `.agents/skills/`, which explains how the SDK works. It is not for Laravel on PHP (use `laravel-ai-sdk`) or Laravel for Go (use `laravel-go-ai`).

## Categories

This guide is organized into 9 categories:

1. **Tools** (CRITICAL) — User-scoped records, approvals for side effects, only the needed fields, model-visible errors, sequential tools
2. **Conversations and Approvals** (CRITICAL) — Owner-checked conversations, approvals from stored state decided by an authorized reviewer
3. **Retrieval** (CRITICAL) — User filters before similarity ranking, dimensions pinned to the column, document and query hints, re-embedding
4. **Output** (HIGH) — Checking why a run stopped, schema bounds, handling InvalidOutput
5. **Cost and Keys** (HIGH) — Step, token and history limits, pruning stored conversations, per-run user API keys
6. **Streaming** (HIGH) — Work that must survive a disconnect, stored conversations for streamed chats, private broadcast channels
7. **Media** (HIGH) — Attachments from uploads and owned records, private storage and queued generation
8. **Testing** (HIGH) — Stray-prompt guards against made-up replies, scripted tool calls
9. **Classification** (MEDIUM) — Explicit thresholds before acting on a classification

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

### References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)
- [laravel-rust on crates.io](https://crates.io/crates/laravel-rust)


---

## Scope Every Record a Tool Loads to the Current User

**Impact: CRITICAL (Prevents an agent from reading or changing another user's records when the model names their ID)**

## Why It Matters

- **Tool arguments come from the model, and the model follows text**: the user's prompt (asking about order 7), a document or web page the agent read, or an earlier tool result can all steer which ID the model passes. Treat every tool argument like a request parameter from an untrusted client
- **The docs' first tool example loads by ID alone**: `Order::find_or_fail(order_id as i64)` in the "Defining tools" section returns any order. A tool "runs inside the active Laravel application context, so it can query your database and models directly", with no user scope unless you add one
- **Carry the user on the agent**: tools can "borrow the running agent instance as a leading `&MyAgent` parameter", and that parameter is not in the schema the model sees. Put the user's ID on the agent struct when the handler builds it from `Authenticated<User>`, and filter by it in every tool
- **Not found, not forbidden**: return `404` for a record the user does not own, so the model (and the user) cannot tell other users' IDs exist. A `4xx` error "and argument validation errors are returned to the model as a failed tool result so the model can recover" (see `tools-model-visible-errors`)
- **Tested on laravel-rust 0.7.0**: with a scripted tool call for another user's order, the Incorrect tool returned that order's status to the model; the Correct tool returned a failed tool result with the not-found message and no status

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct SupportAgent {
    pub user_id: u64,
}

/// Look up an order's current status.
#[ai::tool]
async fn lookup_order(
    /// Numeric order ID to inspect.
    #[validate(min = 1)]
    order_id: u64,
) -> laravel::Result<Value> {
    // ❌ Any order: the model picks order_id, and a prompt or a document it read can pick someone else's
    let order = Order::find_or_fail(order_id).await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 4)]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about the customer's orders.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct SupportAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(
    agent: &SupportAgent,
    /// Numeric order ID to inspect.
    #[validate(min = 1)]
    order_id: u64,
) -> laravel::Result<Value> {
    // ✅ Only the user's own orders; any other ID is a 404 the model sees as a failed tool call
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 4)]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about the customer's orders.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

Build the agent from the authenticated user, never from input: `SupportAgent { user_id: user.id }` in a handler that takes `Authenticated(user): Authenticated<User>`. Sub-agents get the same treatment: capture the ID in the closure passed to `tools::agent` ("capture context from the parent agent (such as a `tenant_id` or `user_id`) and forward it to the specialist").

## Why

- **The scope lives in code the model cannot change**: the user ID comes from the agent struct, not from the tool's arguments
- **Prompt injection cannot widen access**: whatever ID the model is talked into, the query only finds the user's own rows

Reference: `<docs>/ai.md` (Defining tools, Injecting the agent and services, Concurrency and errors, Sub-agents) · Internal: `tools-approve-side-effects`, `rag-scope-search-to-user`, `tools-return-only-needed-fields`

---

## Gate Tools That Change Things Behind an Approval

**Impact: CRITICAL (Prevents a model, or text it read, from issuing refunds, deleting data or sending email on its own)**

## Why It Matters

- **A tool runs as soon as the model asks**: "When the model calls `lookup_order`, Laravel validates the arguments, runs the function, feeds the tool's output back to the model". For a tool that refunds, deletes or sends, that means the model alone decides
- **The model reads untrusted text**: user messages, uploaded files, web pages (`web_fetch`), retrieved documents and tool results can all contain instructions. An agent that reads such content and holds tools that act with the user's authority can be talked into acting. Give it read-only tools, or gate every tool that acts
- **Approval pauses the run**: "Add `approve` to `#[ai::tool]` to always require approval before the tool executes", or pass `approve = predicate` so "Returning `None` runs the tool immediately, while returning `Some(Approval::required(..))` pauses the step loop". The paused response has `is_awaiting_approval()` true and lists `pending_approvals`; returned from a handler it is "`202 Accepted` JSON containing `pending_approvals`"
- **Other calls in the same step still run**: only the gated call waits; calls in the same step that need no approval run straight away (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1394-1402`)
- **A predicate sees one call at a time**: `approve = predicate` gets the arguments of a single call. Three refunds of $50 each pass an over-$50 check, in one step or across turns, and add up to more than the order. Enforce totals inside the tool, in a transaction with the order row locked
- **Who approves matters**: see `conv-approvals-by-authorized-reviewer`. The predicate only runs on the model's proposed arguments, not on arguments edited during approval
- **Tested on laravel-rust 0.7.0**: with a scripted `issue_refund` call for 9,000 cents, the Incorrect tool wrote the refund row and the run finished; the Correct tool paused with one pending approval for `issue_refund` and wrote nothing. Three scripted 5,000-cent calls on a 9,000-cent order all paused; approving all three wrote 5,000 and 4,000 cents and returned the `409` message for the third. Approving the same call twice wrote one refund, also after the order was fully refunded. On separate (unpinned) database connections, two concurrent approvals of different 5,000-cent calls on a 9,000-cent order wrote 5,000 and 4,000 with the Correct tool, and 5,000 and 5,000 with `lock_for_update` removed

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use laravel::model::create;

use crate::models::{Order, Refund};

pub struct BillingAgent {
    pub user_id: u64,
}

/// Refund part or all of one of the customer's orders.
#[ai::tool]
async fn issue_refund(
    agent: &BillingAgent,
    #[validate(min = 1)] order_id: u64,
    #[validate(min = 1)] amount_cents: i64,
) -> laravel::Result<String> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    let amount = amount_cents.min(order.total_cents);

    // ❌ Runs the moment the model asks
    create!(Refund { order_id: order.id, amount_cents: amount }).await?;

    Ok(format!("Refunded {amount} cents on order #{order_id}."))
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![issue_refund]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, ToolContext, Tools};
use laravel::db::{self, values};

use crate::models::Order;

pub struct BillingAgent {
    pub user_id: u64,
}

/// Refund part or all of one of the customer's orders.
// ✅ Every refund pauses until someone approves it
#[ai::tool(approve)]
async fn issue_refund(
    agent: &BillingAgent,
    ctx: ToolContext,
    #[validate(min = 1)] order_id: u64,
    #[validate(min = 1)] amount_cents: i64,
) -> laravel::Result<String> {
    let user_id = agent.user_id;

    db::transaction(async |_| {
        // ✅ The order row stays locked until the commit, so two refunds cannot both see the same balance
        let order = Order::query()
            .filter(Order::id.eq(order_id) & Order::user_id.eq(user_id))
            .lock_for_update()
            .first_or_fail()
            .await?;

        // ✅ One refund per tool call: approving the same call again issues nothing
        let already_issued = db::table("refunds")
            .filter(db::col("order_id").eq(order.id) & db::col("tool_call_id").eq(ctx.tool_call_id.as_str()))
            .exists()
            .await?;

        if already_issued {
            return Ok("This refund was already issued.".to_owned());
        }

        let refunded: i64 = db::table("refunds")
            .filter(db::col("order_id").eq(order.id))
            .sum("amount_cents")
            .await?
            .unwrap_or(0);

        // ✅ Never more than what is left, however many calls the model makes
        let amount = amount_cents.min(order.total_cents - refunded);

        if amount <= 0 {
            return Err(laravel::abort_with(409, "This order is already fully refunded."));
        }

        let now = laravel::now();
        db::table("refunds")
            .insert(values! {
                order_id: order.id,
                tool_call_id: ctx.tool_call_id.as_str(),
                amount_cents: amount,
                created_at: now.clone(),
                updated_at: now,
            })
            .await?;

        Ok(format!("Refunded {amount} cents on order #{order_id}."))
    })
    .await
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![issue_refund]
    }
}
```

The `refunds` table has a unique index on `(order_id, tool_call_id)` (`table.unique(["order_id", "tool_call_id"])`), so a write that slips past the check fails instead of refunding twice. The key is only as good as the provider's tool call IDs: when an OpenAI-compatible endpoint (such as Ollama) sends none, the SDK uses `call_0`, `call_1`, .. or an empty ID (source: `laravel-rust-ai-0.7.0/src/ai/providers/openai_compatible.rs:605`, `:711`), and two different calls can share a key; with such a provider, do not rely on it. An `approve = predicate` (such as the docs' `requires_manager_approval`) is fine for actions where splitting cannot add up, such as a read-only export; for money, gate every call. Inside a transaction Laravel does not rerun a statement after a lost connection; see `jobs-payloads-retries-idempotency` in `laravel-rust-best-practices` for writes outside one.

## Why

- **A person sees the arguments before anything happens**: `pending_approvals` carries the tool name, the proposed arguments and the reason
- **The total is enforced where the money moves**: approvals, retries and split calls cannot refund more than the order

Reference: `<docs>/ai.md` (Requiring approval, Inspecting and resuming approvals, Returning responses from handlers) · Internal: `conv-approvals-by-authorized-reviewer`, `output-check-paused-and-stopped`

---

## Return Only the Fields the Model Needs from a Tool

**Impact: HIGH (Prevents internal notes, other columns and IDs from reaching the provider and the user through the model)**

## Why It Matters

- **Whatever a tool returns goes to the provider, and the model may repeat it**: Laravel "runs the function, feeds the tool's output back to the model". A model returned whole is serialized with every field that `Serialize` includes, such as internal notes, flags and foreign keys. The model can quote any of it to the user, and a prompt can ask it to
- **The similarity search tool strips only the vector**: `tools::similarity_search` "returns matching records to the agent with the vector column stripped", so every other column goes to the model. "If you'd like to choose which fields the agent receives, pass a closure to `tools::similarity_search_using`"
- **Instructions are not a secret store either**: the model can repeat its instructions when asked. Keep API keys, other users' data and anything the user may not see out of `instructions()` and out of tool results
- **Same rule as for the browser**: send a response struct or `json!` with chosen fields, as `http-responses-send-only-needed` in `laravel-rust-best-practices` does for props
- **Tested on laravel-rust 0.7.0**: the Incorrect order tool and the plain `similarity_search` tool both returned the `internal_note` / `internal_notes` text and the `user_id` to the model; the Correct tools returned only the chosen fields

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools, tools};

use crate::models::{Document, Order};

pub struct SupportAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(agent: &SupportAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<Order> {
    // ❌ The whole row: internal_note, user_id and every other column go to the model
    Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await
}

#[ai::agent(max_steps = 4)]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about the customer's orders and help documents.".into()
    }

    fn tools(&self) -> Tools<Self> {
        let user_id = self.user_id;

        ai::tools![
            lookup_order,
            // ❌ Every column except the embedding, including internal_notes
            tools::similarity_search(Document::embedding)
                .query(move |q| q.filter(Document::user_id.eq(user_id)))
                .description("Search the customer's help documents."),
        ]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools, tools};
use serde_json::{Value, json};

use crate::models::{Document, Order};

pub struct SupportAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(agent: &SupportAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<Value> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    // ✅ Only what the answer needs
    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 4)]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about the customer's orders and help documents.".into()
    }

    fn tools(&self) -> Tools<Self> {
        let user_id = self.user_id;

        ai::tools![
            lookup_order,
            // ✅ The closure chooses the fields, and the query is scoped to the user
            tools::similarity_search_using(
                "search_documents",
                "Search the customer's help documents.",
                move |query| async move {
                    let documents = Document::query()
                        .filter(Document::user_id.eq(user_id))
                        .similar_to(Document::embedding, query, 0.5)
                        .limit(5)
                        .get()
                        .await?;

                    Ok(documents
                        .into_iter()
                        .map(|document| json!({ "title": document.title, "content": document.content }))
                        .collect::<Vec<_>>())
                },
            ),
        ]
    }
}
```

## Why

- **Nothing reaches the model by accident**: a new column on the model does not start flowing to the provider
- **Smaller tool results cost less**: every step resends earlier tool results as input tokens

Reference: `<docs>/ai.md` (Defining tools, Similarity search tool) · Internal: `tools-scope-records-to-user`, `rag-scope-search-to-user`

---

## Keep Internal Details Out of 4xx Tool Errors

**Impact: HIGH (Prevents fraud rules, internal notes and upstream error bodies from reaching the user through the model)**

## Why It Matters

- **4xx messages go to the model word for word**: errors with a `4xx` status (such as `laravel::abort_with(409, ..)`) "and argument validation errors are returned to the model as a failed tool result so the model can recover". The tool result is the error's message, and the model can repeat it to the user
- **5xx is masked**: "Any `5xx` or unexpected error is reported through `laravel::report`" and the model gets `The tool call failed.` instead. So a database error with `?` is safe to return; a `4xx` you build with `format!` is not
- **Write 4xx messages for the user**: say what happens next (for example, that the order needs a manual review), and log the details with `tracing` for your team
- **Tested on laravel-rust 0.7.0**: the Incorrect tool's failed tool result contained the order's internal note; the Correct tool's contained only the generic message. A tool returning a `500` error produced the tool result `The tool call failed.`

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};

use crate::models::Order;

pub struct BillingAgent {
    pub user_id: u64,
}

/// Check whether one of the customer's orders can be refunded.
#[ai::tool]
async fn check_refund(agent: &BillingAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<String> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    if let Some(note) = order.internal_note {
        // ❌ The model sees the internal note and can quote it to the customer
        return Err(laravel::abort_with(409, format!("Refund blocked: {note}")));
    }

    Ok("The order can be refunded.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![check_refund]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools};

use crate::models::Order;

pub struct BillingAgent {
    pub user_id: u64,
}

/// Check whether one of the customer's orders can be refunded.
#[ai::tool]
async fn check_refund(agent: &BillingAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<String> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    if order.internal_note.is_some() {
        // ✅ The details stay in the logs; the model gets a message it can pass on
        tracing::info!(order_id = order.id, "refund held for manual review");

        return Err(laravel::abort_with(409, "This order needs a manual review before a refund."));
    }

    Ok("The order can be refunded.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![check_refund]
    }
}
```

## Why

- **The model can recover without learning internals**: it still knows the refund is not possible right now
- **Unexpected failures stay masked and reported**: let them bubble up with `?` instead of wrapping them in a `4xx`

Reference: `<docs>/ai.md` (Concurrency and errors) · Internal: `tools-return-only-needed-fields`

---

## Mark Tools That Check Then Write as Sequential

**Impact: HIGH (Prevents two tool calls in one step from both passing a limit check and both writing)**

## Why It Matters

- **Calls in one step run at the same time**: "When a model requests several tool calls in one step, Laravel runs them concurrently and returns their results in the order the model requested them." A tool that reads a count, checks a limit and then inserts can run twice side by side: both reads see the old count, and both insert
- **`sequential` stops the overlap**: "To force a specific tool to run alone without overlapping other tool calls in the same step, mark it `sequential`." In 0.7.0, one sequential call in a step makes every call in that step run one at a time (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1415-1422`). `tool_call_concurrency` only caps how many run together
- **It covers one run only**: two requests (two runs) can still overlap. A limit that must hold across requests needs a database guarantee as well, such as a unique index or a row lock in a transaction (see `data-transactions` in `laravel-rust-best-practices`)
- **Tested on laravel-rust 0.7.0**: with a scripted step asking for two `reserve_seat` calls and a limit of one seat per user, the Incorrect tool stored two seats; the Correct tool stored one, and the second call returned the `409` message to the model

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use laravel::model::create;

use crate::models::Seat;

pub struct BookingAgent {
    pub user_id: u64,
}

const SEATS_PER_USER: u64 = 1;

/// Reserve a seat at an event for the customer.
#[ai::tool]
async fn reserve_seat(
    agent: &BookingAgent,
    /// Event name.
    event: String,
) -> laravel::Result<String> {
    // ❌ Two calls in one step both count 0 here, then both insert
    let taken = Seat::query().filter(Seat::user_id.eq(agent.user_id)).count().await?;

    if taken >= SEATS_PER_USER {
        return Err(laravel::abort_with(409, "You already have a seat."));
    }

    create!(Seat { user_id: agent.user_id, event: event.clone() }).await?;

    Ok(format!("Reserved a seat at {event}."))
}

#[ai::agent(max_steps = 4)]
impl Agent for BookingAgent {
    fn instructions(&self) -> String {
        "Help the customer book event seats.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![reserve_seat]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools};
use laravel::model::create;

use crate::models::Seat;

pub struct BookingAgent {
    pub user_id: u64,
}

const SEATS_PER_USER: u64 = 1;

/// Reserve a seat at an event for the customer.
// ✅ Calls in the same step run one after another, so the second sees the first seat
#[ai::tool(sequential)]
async fn reserve_seat(
    agent: &BookingAgent,
    /// Event name.
    event: String,
) -> laravel::Result<String> {
    let taken = Seat::query().filter(Seat::user_id.eq(agent.user_id)).count().await?;

    if taken >= SEATS_PER_USER {
        return Err(laravel::abort_with(409, "You already have a seat."));
    }

    create!(Seat { user_id: agent.user_id, event: event.clone() }).await?;

    Ok(format!("Reserved a seat at {event}."))
}

#[ai::agent(max_steps = 4)]
impl Agent for BookingAgent {
    fn instructions(&self) -> String {
        "Help the customer book event seats.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![reserve_seat]
    }
}
```

## Why

- **Read-check-write stays in order within a run**: the model cannot get past a limit by asking for several calls at once
- **Read-only tools stay concurrent**: mark only the tools that need it

Reference: `<docs>/ai.md` (Concurrency and errors) · Internal: `tools-approve-side-effects`

---

## Load Conversations Only Through Their Owner

**Impact: CRITICAL (Prevents one user from reading or continuing another user's chat by its ID)**

## Why It Matters

- **The SDK checks the owner on the prompt path**: continue a chat with `.for_user(&user).resume(&conversation_id)`; "Laravel verifies that the stored conversation's `(participant_type, participant_id)` matches the caller before loading any messages. If another user tries to resume someone else's conversation ID, Laravel aborts with `404 Not Found`." Always pass the authenticated user, never an owner taken from the request
- **Your own queries get no check**: the conversation tables are yours to "query directly (for example, to render a user's conversation sidebar, inspect token usage, or find turns awaiting approval)". A query by conversation ID alone serves any conversation to anyone who has the ID, and an ID is not a secret (it travels in URLs, logs and the browser's history)
- **Use the SDK's own identity**: `Participant::participant_identity` returns the same `(participant_type, participant_id)` pair that `for_user(&user)` stores, so your check matches the SDK's
- **Tested on laravel-rust 0.7.0**: another logged-in user got `200` and the messages of a stored conversation from the Incorrect handler, and `404` from the Correct one, while the owner got `200` from both; resuming that conversation with `.for_user(&other)` returned `404`

## Incorrect

```rust
use laravel::db;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::User;

#[derive(Serialize, db::FromRow)]
pub struct ChatMessage {
    pub role: String,
    pub content: String,
}

pub async fn index(
    Authenticated(_user): Authenticated<User>,
    Params(conversation): Params<String>,
) -> laravel::Result<Json<Vec<ChatMessage>>> {
    // ❌ Any logged-in user who has the ID reads the whole chat
    let messages = db::table("agent_conversation_messages")
        .select(["role", "content"])
        .filter(db::col("conversation_id").eq(&conversation))
        .order_by(db::col("id"))
        .get()
        .await?;

    Ok(Json(messages))
}
```

## Correct

```rust
use laravel::ai::Participant;
use laravel::db;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::User;

#[derive(Serialize, db::FromRow)]
pub struct ChatMessage {
    pub role: String,
    pub content: String,
}

pub async fn index(
    Authenticated(user): Authenticated<User>,
    Params(conversation): Params<String>,
) -> laravel::Result<Json<Vec<ChatMessage>>> {
    // ✅ The same owner pair that for_user(&user) stores
    let (participant_type, participant_id) = (&user).participant_identity();

    let owned = db::table("agent_conversations")
        .filter(
            db::col("id").eq(&conversation)
                & db::col("participant_type").eq(participant_type)
                & db::col("participant_id").eq(participant_id),
        )
        .exists()
        .await?;

    if !owned {
        laravel::abort!(404);
    }

    // ✅ The user's and the assistant's turns only: tool rows hold raw tool results
    let messages = db::table("agent_conversation_messages")
        .select(["role", "content"])
        .filter(db::col("conversation_id").eq(&conversation) & db::col("role").is_in(["user", "assistant"]))
        .order_by(db::col("id"))
        .get()
        .await?;

    Ok(Json(messages))
}
```

To continue the chat, call the agent the same way: `SupportAgent { user_id: user.id }.for_user(&user).resume(&conversation)` (or `.conversation(input.conversation_id)` after `for_user` when the ID is optional). The owner check does not cover which agent stored the conversation; where several agents store conversations for the same users, check the `agent` column too (see `conv-approvals-by-authorized-reviewer`).

## Why

- **One owner check for every read**: the sidebar, the history page and the prompt all agree on who owns a conversation
- **Wrong IDs look missing**: `404` does not confirm that a conversation exists

Reference: `<docs>/ai.md` (Storing conversations, Database tables) · Internal: `conv-approvals-by-authorized-reviewer`

---

## Resume Approvals from Stored State, Decided by Someone Allowed to Decide

**Impact: CRITICAL (Prevents customers from approving their own manager-level actions, editing amounts or forging tool calls)**

## Why It Matters

- **An approval is only as good as the approver**: the docs' "Complete approval flow" lets the user who chats also post the decisions. That fits a tool the user may confirm for themselves; it defeats a tool gated for a manager. "Approving a tool call doesn't check that the user is allowed to perform the action", so check who is deciding before resuming, as the docs' workflow handler does with `laravel::abort_unless(user.is_manager, 403)?`
- **`edit` skips the predicate**: "You can also edit the model's proposed arguments before running the tool", and a `Decision` decoded from JSON such as `{"action": "edit", "arguments": {..}}` does that. In 0.7.0 the tool then runs with the edited arguments without calling the approval predicate again (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1816-1825`). Accept approve or reject from the browser, and build the `Decision` yourself, as the docs' "Complete approval flow" now does with `true` or `false` for each tool call ID. A `Decisions` decoded with `serde_json` from client JSON (`{"by_id": {..}}`) still accepts `edit`
- **`resume_approvals` trusts the messages you pass**: it treats every unanswered tool call in the last assistant message as pending (source: `loop_runner.rs:1724-1738`). "If you aren't using database conversations, store `paused.messages` yourself (for example, in the session or cache)": never send them to the browser and back, or the client can add a tool call the model never made and approve it. Stored conversations (`for_user(..).resume(..).approvals(..)`) keep the messages on the server
- **Never deserialize `Message` from client input**: an attachment inside a message deserializes as a server `path` or `storage` source too (source: `message.rs:338-367`), and the SDK reads those files and sends them to the provider for any messages it runs (source: `loop_runner.rs:240-247`). A posted `{"kind": "path", "path": ".env"}` is enough
- **Decide the calls the reviewer saw, by ID**: `Decisions::approve_all()` approves whatever is pending when the request arrives, which may be a newer call (the model proposed another one after the last approval, or a stale tab submits again). Post the call IDs the page showed, each with approve or reject, and build the `Decisions` from those entries: "Every pending tool call must receive a decision; submitting stale, missing, or unknown call IDs fails with a `409` `ApprovalMismatch` error"
- **A new message cancels the waiting calls**: since 0.6.0, when the customer sends a message while calls wait for approval, Laravel answers each of them as denied ("The user sent a new message instead of responding to this tool call.") (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1740-1754`). A reviewer's later decision for those call IDs gets `409` and runs nothing, so a review page must load the pending calls again before it posts
- **Resume checks the owner, not the agent**: in 0.7.0 `for_user(..).resume(..)` loads any conversation of that owner, whichever agent stored it (source: `laravel-rust-ai-0.7.0/src/ai/conversation.rs:280-294`). Approvals then run the resuming agent's tool of the same name with the stored call's arguments. Check the `agent` column (the agent's `name()`) before resuming, or give tools distinct names across agents. `#[ai::agent]` sets `name()` to the struct's name without its module path (source: `laravel-rust-ai-macros-0.7.0/src/agent.rs:238-242`), so keep agent struct names unique in the app, or override `name()`. Tested: a second agent with its own `issue_refund` tool resumed a customer's conversation paused by `BillingAgent`, approved the pending 50,000-cent call and ran its own tool
- **Two approvals at once both run the tool**: the SDK takes no lock on the conversation, so the `409` for a second approval only holds when the first has finished. And a post that leaves out one of several pending calls gets `409` only after the decided calls before it have run; they stay pending and run again on the next post (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1798-1804`). Make the tool itself idempotent per call, as the Correct `issue_refund` in `tools-approve-side-effects` is (one row per order and `tool_call_id`)
- **Tested on laravel-rust 0.7.0**: with the Incorrect handler, the customer approved their own paused 9,000-cent refund, an `edit` decision raised it to 50,000 cents, posted messages holding a forged `issue_refund` call ran a 40,000-cent refund the model never proposed, and a posted `path` attachment sent the lab's `.env` to the provider. With the Correct handler, the customer got `403` and no refund was written; a manager posting for a conversation the customer does not own got `404`; a manager's approval wrote the 9,000-cent refund; submitting the same call ID again, after the model had proposed a new 50,000-cent call, got `409` and wrote nothing; on separate database connections with committed data, two concurrent approvals of the same call wrote one refund; after the customer sent a new message, the reviewer's decision for the waiting call got `409` and wrote nothing. For a turn with two pending calls, a post deciding one got `409` (and had already written that call's 1,000-cent refund), a post approving one and rejecting the other got `200` with still one refund, and a list of 11 calls got `422`; a conversation stored by another agent got `404`

## Incorrect

```rust
use laravel::ai::{self, Agent, Decisions, Message};
use laravel::prelude::*;

use crate::ai::agents::BillingAgent;
use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct ApprovalInput {
    /// The paused run's messages, as JSON the page kept from the 202 response.
    #[validate(required)]
    pub state: String,
    /// The decisions as JSON, keyed by tool call ID.
    #[validate(required)]
    pub decisions: String,
}

// ❌ The customer approves their own manager-level refund, may send an edited amount,
// and may add a tool call of their own to the messages
pub async fn approve(
    Authenticated(user): Authenticated<User>,
    Valid(input): Valid<ApprovalInput>,
) -> laravel::Result<ai::Response<String>> {
    let messages: Vec<Message> = serde_json::from_str(&input.state)?;
    let decisions: Decisions = serde_json::from_str(&input.decisions)?;

    BillingAgent { user_id: user.id }
        .resume_approvals(messages, decisions)
        .await
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Decision, Decisions};
use laravel::db;
use laravel::prelude::*;

use crate::ai::agents::BillingAgent;
use crate::models::User;

#[laravel::input]
pub struct ReviewedCall {
    /// A pending call the review page showed.
    #[validate(required, max_length(255))]
    pub call_id: String,
    // ✅ Approve or reject; the reviewer cannot change the arguments
    pub approve: bool,
}

#[laravel::input]
#[validate(authenticated)]
pub struct RefundReview {
    #[validate(required)]
    pub customer_id: u64,
    // ✅ One entry per call shown, and a bounded list
    #[validate(required, min_items(1), max_items(10))]
    pub calls: Vec<ReviewedCall>,
}

pub async fn review(
    Authenticated(reviewer): Authenticated<User>,
    Params(conversation): Params<String>,
    Valid(input): Valid<RefundReview>,
) -> laravel::Result<ai::Response<String>> {
    // ✅ Only managers decide refunds
    laravel::abort_unless(reviewer.is_manager, 403)?;

    let customer = User::find_or_fail(input.customer_id).await?;

    // ✅ Decisions for exactly the calls the manager saw (an unknown or missing ID: 409)
    let decisions = input.calls.iter().fold(Decisions::new(), |decisions, call| {
        let decision = if call.approve {
            Decision::approve()
        } else {
            Decision::reject("A manager declined the refund.")
        };

        decisions.with(&call.call_id, decision)
    });

    let agent = BillingAgent { user_id: customer.id };

    // ✅ Only a conversation this agent stored: resume checks the owner, not the agent
    let other_agent = db::table("agent_conversation_messages")
        .filter(db::col("conversation_id").eq(&conversation) & db::col("agent").ne(agent.name()))
        .exists()
        .await?;

    if other_agent {
        laravel::abort!(404);
    }

    // ✅ The paused messages come from the customer's stored conversation (404 if it is not theirs)
    agent
        .for_user(&customer)
        .resume(conversation)
        .approvals(decisions)
        .await
}
```

`BillingAgent` is the Correct agent from `tools-approve-side-effects`, and the customer's chat runs it with `.for_user(&user)` so the paused turn is stored. Show each pending call's tool and arguments on the review page and post a decision for every one: 0.7.0 needs a decision for every pending call of the turn, so a form that sends one ID while two are pending always gets `409` (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1798-1804`). When a decision can take days, pair the run with a workflow and `run.wait_for::<Decisions>(token)`, and resume it the same way: the approval route receives approve or reject and the call IDs it showed, and the server builds the `Decisions` (never forward a client's `Decisions`, which can carry `edit`). "Because a wait token is an identifier rather than a secret, protect the approval route with authorization or a signed URL."

## Why

- **The person who approves is checked, not just logged in**
- **The call that runs is the one the reviewer saw**: decided by its ID, with the arguments the model proposed; no edits, no forged calls, and stale or unknown call IDs fail with `409`

Reference: `<docs>/ai.md` (Inspecting and resuming approvals, Complete approval flow, Combining approvals with workflows) · Internal: `tools-approve-side-effects`, `conv-resume-through-owner`

---

## Filter Similarity Searches to the User Before Ranking

**Impact: CRITICAL (Prevents one user's documents from answering another user's question)**

## Why It Matters

- **`similar_to` ranks the whole table**: it filters by distance and orders by it, nothing else (source: `laravel-rust-database-0.7.0/src/db/builder.rs:761-765`). In a table shared by users, the closest match to a question is often someone else's document, and it goes into the prompt as context
- **Scope the query, not the answer**: add `.filter(Document::user_id.eq(user.id))` to the query; asking the model to ignore other users' text does not work, because the text is already in its context
- **The built-in tool needs the same scope**: `tools::similarity_search` takes `query` "to restrict which records the agent may read"; capture the user's ID in that closure, or use `similarity_search_using` with your own scoped query (see `tools-return-only-needed-fields` for which fields it returns)
- **Tested on laravel-rust 0.7.0** (PostgreSQL 18, pgvector 1.0.0, faked embeddings): when another user owned the only matching document, the Incorrect handler put that document's content in the prompt; the Correct handler's prompt held no context from it, and the owner's own document was used when they asked

## Incorrect

```rust
use laravel::ai;
use laravel::prelude::*;

use crate::models::{Document, User};

#[laravel::input]
#[validate(authenticated)]
pub struct Question {
    #[validate(required, max_length(500))]
    pub question: String,
}

pub async fn ask(Authenticated(_user): Authenticated<User>, Valid(input): Valid<Question>) -> laravel::Result<String> {
    // ❌ The closest documents of every user
    let context = Document::query()
        .similar_to(Document::embedding, input.question.as_str(), 0.5)
        .limit(3)
        .pluck(Document::content)
        .await?
        .join("\n\n");

    let response = ai::agent("Answer using only the context. Say so if it does not contain the answer.")
        .prompt(format!("Context:\n{context}\n\nQuestion: {}", input.question))
        .await?;

    Ok(response.output)
}
```

## Correct

```rust
use laravel::ai;
use laravel::prelude::*;

use crate::models::{Document, User};

#[laravel::input]
#[validate(authenticated)]
pub struct Question {
    #[validate(required, max_length(500))]
    pub question: String,
}

pub async fn ask(Authenticated(user): Authenticated<User>, Valid(input): Valid<Question>) -> laravel::Result<String> {
    // ✅ Only the user's documents are ranked
    let context = Document::query()
        .filter(Document::user_id.eq(user.id))
        .similar_to(Document::embedding, input.question.as_str(), 0.5)
        .limit(3)
        .pluck(Document::content)
        .await?
        .join("\n\n");

    let response = ai::agent("Answer using only the context. Say so if it does not contain the answer.")
        .prompt(format!("Context:\n{context}\n\nQuestion: {}", input.question))
        .await?;

    Ok(response.output)
}
```

For an agent, scope the built-in tool in `fn tools(&self)`: `let user_id = self.user_id;` then `tools::similarity_search(Document::embedding).query(move |q| q.filter(Document::user_id.eq(user_id)))`. Retrieved documents are untrusted text in the prompt: an agent that reads them should not hold tools that act without approval (see `tools-approve-side-effects`).

## Why

- **Ranking happens inside the user's rows**: another user's document cannot be the best match
- **The scope is code, not an instruction to the model**

Reference: `<docs>/ai.md` (Querying embeddings, Similarity search tool) · Internal: `tools-return-only-needed-fields`, `rag-dimensions-and-reembedding`

---

## Pin Embedding Dimensions to the Column, and Re-embed When the Model Changes

**Impact: HIGH (Prevents failed writes and failed searches after a provider change, and silent nonsense results after a model change)**

## Why It Matters

- **The column has a fixed size**: "The column's dimensions must match the vectors your model returns." Without `.dimensions(..)`, the size is whatever the configured provider returns by default, so changing `AI_EMBEDDINGS_PROVIDER` or `OPENAI_EMBEDDING_DIMENSIONS` breaks every write and every search on the column
- **String searches embed with the defaults too**: "When you pass a string to `similar_to` or `cosine_distance`, Laravel generates and caches the query embedding for you", with no `.dimensions(..)`. Embed the query yourself with the same size and pass the `Embedding` ("You may also pass an `Embedding`, `EmbeddingResponse`, `db::Vector`, or `&[f32]`")
- **Say which side is which**: "call `for_document` on the article and `for_query` on the search term. Models like Gemini and Amazon Nova use this hint to distinguish indexed content from search queries"
- **A new model means new vectors**: vectors from two models are not comparable even at the same size, so a model change needs every row re-embedded (in a queued job with `chunk_by_id`) before searches use the new model. The cache key includes "the provider, model, dimensions, purpose, provider options, and input content", so cached vectors from the old model are not reused
- **Converting for a model field**: in 0.7.0 `create!` and `update!` need a `Vector`, so write `Vector::from(response.embedding)`. The docs' examples that pass the `Embedding` itself (`create!` in "Generating embeddings", `update!` in "Batching and streaming") do not compile, and `create!(Photo { .. embedding: response.embedding })` in "Multimodal embeddings" has the same mistake
- **Tested on laravel-rust 0.7.0** (PostgreSQL 18, pgvector 1.0.0, faked embeddings): with `AI_EMBEDDINGS_PROVIDER=openai` and `OPENAI_EMBEDDING_DIMENSIONS=768` against a `vector(1536)` column, the Incorrect write failed with `expected 1536 dimensions, not 768` and the Incorrect string search with `different vector dimensions 1536 and 768`; the Correct functions stored and found the document, and the fake recorded 1536-dimension requests with the document and query purposes

## Incorrect

```rust
use laravel::ai;
use laravel::db::Vector;
use laravel::model::update;

use crate::models::{Document, User};

pub async fn index_document(document: &mut Document) -> laravel::Result<()> {
    // ❌ The provider's default size, which may not be the column's
    let response = ai::embed(document.content.as_str()).await?;

    update!(document { embedding: Vector::from(response.embedding) }).await?;

    Ok(())
}

pub async fn search(user: &User, question: &str) -> laravel::Result<Vec<String>> {
    // ❌ The query is embedded with the defaults as well
    Document::query()
        .filter(Document::user_id.eq(user.id))
        .similar_to(Document::embedding, question, 0.5)
        .limit(5)
        .pluck(Document::title)
        .await
}
```

## Correct

```rust
use laravel::ai;
use laravel::db::Vector;
use laravel::model::update;

use crate::models::{Document, User};

/// The size in the migration: `table.vector("embedding", 1536)`.
pub const EMBEDDING_DIMENSIONS: u32 = 1536;

pub async fn index_document(document: &mut Document) -> laravel::Result<()> {
    // ✅ Always the column's size, marked as indexed content
    let response = ai::embed(document.content.as_str())
        .dimensions(EMBEDDING_DIMENSIONS)
        .for_document()
        .await?;

    update!(document { embedding: Vector::from(response.embedding) }).await?;

    Ok(())
}

pub async fn search(user: &User, question: &str) -> laravel::Result<Vec<String>> {
    // ✅ The query vector has the same size, marked as a search query
    let query = ai::embed(question)
        .dimensions(EMBEDDING_DIMENSIONS)
        .for_query()
        .await?;

    Document::query()
        .filter(Document::user_id.eq(user.id))
        .similar_to(Document::embedding, query, 0.5)
        .limit(5)
        .pluck(Document::title)
        .await
}
```

Turn on embedding caching (`AI_EMBEDDINGS_CACHE=true`, or `.cache()` per call) so repeated queries and unchanged paragraphs are not billed again.

## Why

- **The vector size is decided in one place**, next to the migration
- **Indexing and searching agree**: same size, same model, and the right hint on each side

Reference: `<docs>/ai.md` (Generating embeddings, Document and query hints, Querying embeddings, Caching embeddings) · `<docs>/schema.md` (Vector columns) · Internal: `rag-scope-search-to-user`

---

## Check Why the Run Stopped Before Using Its Output

**Impact: HIGH (Prevents saving a schema placeholder or an empty answer as if the model had produced it)**

## Why It Matters

- **`.await?` succeeds even when the model did not answer**: a run that pauses for approval or stops at its step limit returns `Ok`. "`response.stopped_by` tells you why the loop ended (for example, `StoppedBy::Model`, `StoppedBy::MaxSteps`, or `StoppedBy::Approval`)"
- **A paused structured run returns a placeholder**: in 0.7.0, when a structured-output agent pauses for approval (or is stopped by middleware) before writing its answer, `output` is an example value built from the schema: `"example"` for strings, `false` for booleans, the first enum variant (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1254-1265`, `schema.rs:286`)
- **A plain-text run that hits `max_steps` returns the last step's text**, which is empty when that step was a tool call
- **Only `StoppedBy::Model` is a finished answer**; for `Approval`, tell the user the action is waiting (store the run with `.for_user(..)` so it can resume), and treat `MaxSteps` or `StopCondition` as "no answer"
- **Tested on laravel-rust 0.7.0**: with a scripted call to an approval-gated tool, the Incorrect function stored a triage row with summary `example` and `urgent` false; the Correct one stored nothing and returned `StoppedBy::Approval`. A plain-text agent with `max_steps = 4` given five scripted tool calls returned `Ok` with `StoppedBy::MaxSteps` and an empty `output`

## Incorrect

```rust
use laravel::ai::{self, Agent, Schema, Tools};
use laravel::model::create;
use serde::{Deserialize, Serialize};

use crate::models::{TicketTriage, User};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct Triage {
    pub urgent: bool,
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
}

pub struct TriageAgent {
    pub user_id: u64,
}

/// Page the on-call engineer about an outage.
#[ai::tool(approve)]
async fn page_on_call(agent: &TriageAgent, summary: String) -> laravel::Result<String> {
    tracing::warn!(user_id = agent.user_id, %summary, "paging on-call");

    Ok("Paged.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for TriageAgent {
    type Output = Triage;

    fn instructions(&self) -> String {
        "Triage the customer's support ticket.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![page_on_call]
    }
}

pub async fn triage(user: &User, ticket: &str) -> laravel::Result<()> {
    let triage = TriageAgent { user_id: user.id }.prompt(ticket).await?.output;

    // ❌ If the run paused for approval, this is a placeholder: urgent false, summary "example"
    create!(TicketTriage { user_id: user.id, urgent: triage.urgent, summary: triage.summary }).await?;

    Ok(())
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Schema, StoppedBy, Tools};
use laravel::model::create;
use serde::{Deserialize, Serialize};

use crate::models::{TicketTriage, User};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct Triage {
    pub urgent: bool,
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
}

pub struct TriageAgent {
    pub user_id: u64,
}

/// Page the on-call engineer about an outage.
#[ai::tool(approve)]
async fn page_on_call(agent: &TriageAgent, summary: String) -> laravel::Result<String> {
    tracing::warn!(user_id = agent.user_id, %summary, "paging on-call");

    Ok("Paged.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for TriageAgent {
    type Output = Triage;

    fn instructions(&self) -> String {
        "Triage the customer's support ticket.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![page_on_call]
    }
}

pub async fn triage(user: &User, ticket: &str) -> laravel::Result<StoppedBy> {
    // ✅ Stored with the user so a paused run can resume after approval
    let response = TriageAgent { user_id: user.id }.for_user(user).prompt(ticket).await?;

    // ✅ Only a run the model finished has a real answer
    if response.stopped_by == StoppedBy::Model {
        let triage = response.output;

        create!(TicketTriage { user_id: user.id, urgent: triage.urgent, summary: triage.summary }).await?;
    }

    Ok(response.stopped_by)
}
```

A handler that returns `ai::Response<T>` directly already gets this right for approvals ("a response paused for tool approval returns `202 Accepted` JSON containing `pending_approvals`"), but not for `MaxSteps`.

## Why

- **No made-up rows**: placeholders and empty answers never reach the database
- **The caller can say what happened**: waiting for approval, or out of steps

Reference: `<docs>/ai.md` (Token usage and steps, Returning responses from handlers, Preparing steps and stop conditions) · Internal: `tools-approve-side-effects`, `output-validate-and-handle-invalid`, `cost-bound-steps-and-history`

---

## Bound Structured Output in the Schema, and Handle InvalidOutput

**Impact: HIGH (Prevents out-of-range scores and oversized text from being stored, and a model's bad reply from becoming a 500)**

## Why It Matters

- **Types are only the baseline**: "non-optional fields are marked `required` (while `Option<T>` fields are optional), numbers and booleans must match their types, and enums are restricted to their declared variants." A `u8` confidence accepts 250, and a `String` accepts any length
- **Add the bounds you rely on**: "Supported constraints are `min` (or `min_value`), `max` (or `max_value`), `min_length`, `max_length`, `min_items`, `max_items`, and `pattern`". An `Option<T>` field may be missing even when the instructions ask for it; handle `None`
- **One retry, then an error**: "If the model returns malformed JSON or violates a `#[validate(..)]` constraint, Laravel automatically appends the validation error and retries once when step budget remains. If the retry also fails, the call returns an `ai::InvalidOutput` error." Unhandled, that error becomes a `500`; decide what the feature does instead (skip, mark for review, retry later)
- **Model output is a suggestion, not a permission**: never let a field such as `approved` or `is_admin` decide what the user may do; check that in code, as for any input
- **Tested on laravel-rust 0.7.0**: a scripted reply with `confidence` 250 came back from the Incorrect agent as 250. With the Correct schema, the same reply was retried once; a valid second reply was returned, and a second invalid reply produced `InvalidOutput`, which the Correct function turned into `None` (unhandled, its status was `500`)

## Incorrect

```rust
use laravel::ai::{self, Schema};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketSummary {
    // ❌ Any length, and any value from 0 to 255
    pub summary: String,
    pub confidence: u8,
}

pub async fn summarize(ticket: &str) -> laravel::Result<TicketSummary> {
    // ❌ An InvalidOutput error after the retry becomes a 500 for the caller
    let response = ai::agent("Summarize the support ticket and rate your confidence from 0 to 100.")
        .output::<TicketSummary>()
        .prompt(ticket)
        .await?;

    Ok(response.output)
}
```

## Correct

```rust
use laravel::ai::{self, InvalidOutput, Schema};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketSummary {
    // ✅ The bounds the rest of the code relies on; a reply outside them is retried once
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
    #[validate(min = 0, max = 100)]
    pub confidence: u8,
}

pub async fn summarize(ticket: &str) -> laravel::Result<Option<TicketSummary>> {
    let result = ai::agent("Summarize the support ticket and rate your confidence from 0 to 100.")
        .output::<TicketSummary>()
        .prompt(ticket)
        .await;

    match result {
        Ok(response) => Ok(Some(response.output)),
        // ✅ The model failed twice: the ticket goes to a person instead of failing the request
        Err(error) if error.downcast_ref::<InvalidOutput>().is_some() => {
            tracing::warn!(%error, "ticket summary failed validation");

            Ok(None)
        }
        Err(error) => Err(error),
    }
}
```

## Why

- **Stored values stay in range**: the schema the model sees and the check on its reply are the same constraints
- **A bad reply is an expected outcome**, handled like any other

Reference: `<docs>/ai.md` (Structured output, Validating model output) · Internal: `output-check-paused-and-stopped`

---

## Bound Steps, Tokens and History on Agents with Tools

**Impact: HIGH (Prevents long tool loops from resending ever-growing context and running up provider bills)**

## Why It Matters

- **Every step resends the conversation so far**: instructions, the prompt, and every earlier tool call and result. "Long tool-calling loops can accumulate bulky tool outputs and reasoning blocks that inflate input token costs or crowd the model's context window"
- **The default step limit grows with the tools**: without `max_steps`, 0.7.0 allows 5 steps for an agent with up to three tools and one and a half steps per tool (rounded down) for more, at most 25, plus one when `repair_unknown_tools` is on (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1327-1334`). A large explicit `max_steps` with nothing else is a large bill when the model loops
- **Cap tokens as well as steps**: a step limit alone does not bound cost, because later steps are the expensive ones; add `Stop::on_token_budget` and prune old tool payloads (the Correct example)
- **Stored conversations load 100 messages by default**: "When resuming a conversation, Laravel loads the most recent 100 messages by default", tool results included. Lower `max_conversation_messages` for chats with large tool results
- **A stopped run is not an answer**: check `response.stopped_by` (see `output-check-paused-and-stopped`)
- **Tested on laravel-rust 0.7.0**: with each scripted step reporting 30,000 tokens, the Incorrect agent ran all six scripted steps; the Correct agent stopped after the second step with `StoppedBy::StopCondition`. An agent with one tool and no `max_steps` stopped after five steps with `StoppedBy::MaxSteps`.

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct ResearchAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(agent: &ResearchAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<Value> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

// ❌ Up to 50 steps, each resending every earlier tool result, with no token limit
#[ai::agent(max_steps = 50)]
impl Agent for ResearchAgent {
    fn instructions(&self) -> String {
        "Investigate the customer's order history and summarize it.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Keep, PendingStep, Prune, Stop, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct ResearchAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(agent: &ResearchAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<Value> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 8)]
impl Agent for ResearchAgent {
    fn instructions(&self) -> String {
        "Investigate the customer's order history and summarize it.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }

    // ✅ Old tool results are trimmed from what is sent once the history grows
    async fn prepare_step(&self, step: PendingStep) -> laravel::Result<PendingStep> {
        if step.messages().len() > 20 {
            let pruned = ai::prune_messages(step.messages(), &Prune::default().tool_calls(Keep::LastMessages(4)));

            return Ok(step.replace_history(pruned));
        }

        Ok(step)
    }

    // ✅ The run ends at a token budget as well as a step count
    fn stop_when(&self) -> Vec<Stop> {
        vec![Stop::after_steps(8), Stop::on_token_budget(40_000)]
    }
}
```

## Why

- **Cost has a ceiling per run**: steps and tokens are both bounded
- **Context stays small**: the model sees recent tool results, and the provider is not sent the whole history every step

Reference: `<docs>/ai.md` (Preparing steps and stop conditions, Pruning messages, Limiting loaded messages, Token usage and steps) · Internal: `output-check-paused-and-stopped`

---

## Pass User API Keys per Run, Never Through Queue Payloads or Logs

**Impact: HIGH (Prevents customers' provider keys from sitting in plain text in the jobs table, Redis or logs)**

## Why It Matters

- **Runtime providers are the safe path**: "you may pass a built-in provider configuration directly to `provider` on any prompt or agent", and "Laravel constructs these providers for that single run and never caches them in the application registry, so one tenant's credentials cannot leak to another request." Do not register a user's key with `ai.add_provider` or write it into config or environment variables
- **A job's fields are its payload**: "Because queued jobs are serialized until a worker executes them, a job should carry plain data". A key on the job struct is stored in plain text in the jobs table (or Redis, or SQS) until a worker runs it, and a job that fails for good keeps its payload in `failed_jobs`. Pass the user's ID and load the key in `handle`
- **Store the key encrypted**: an `Encrypted<String>` column "derefs to `String` (and `&str`)", must be `#[serde(skip)]`, and "redacts its `Debug` output as `Encrypted([redacted])`", so it stays out of responses and `{:?}` logs
- **Fail over by tier, not by model ID**: "Instead of hard-coding a model ID on an agent that runs across failover providers, pass a model tier such as `Model::Cheapest`, `Model::Balanced`, or `Model::Smartest`"; chain `.fallback(..)` after a runtime provider
- **Tested on laravel-rust 0.7.0**: dispatching the Incorrect job on the database queue stored the key in `jobs.payload`; the Correct job's payload held only the IDs, the `openai_key` column held ciphertext, and when the job ran, the request to OpenAI carried the user's key in its `Authorization` header

## Incorrect

```rust
use laravel::ai;
use laravel::config::ai::OpenAi;
use laravel::model::update;
use laravel::queue::{Queueable, job};

use crate::models::Document;

#[derive(Queueable)]
pub struct SummarizeDocument {
    pub document_id: u64,
    // ❌ Stored in plain text in the queue until a worker runs the job
    pub api_key: String,
}

#[job]
impl SummarizeDocument {
    async fn handle(self) -> laravel::Result<()> {
        let mut document = Document::find_or_fail(self.document_id).await?;

        let response = ai::prompt(format!("Summarize this document:\n\n{}", document.content))
            .provider(OpenAi::with_api_key(&self.api_key))
            .await?;

        update!(document { summary: Some(response.output) }).await?;

        Ok(())
    }
}
```

## Correct

```rust
use laravel::ai::{self, Model};
use laravel::config::ai::OpenAi;
use laravel::model::update;
use laravel::queue::{Queueable, job};

use crate::models::{Document, User};

// ✅ Only IDs in the payload
#[derive(Queueable)]
pub struct SummarizeDocument {
    pub user_id: u64,
    pub document_id: u64,
}

#[job]
impl SummarizeDocument {
    async fn handle(self) -> laravel::Result<()> {
        let user = User::find_or_fail(self.user_id).await?;

        // The user removed their key since the job was queued: nothing to do
        let Some(api_key) = &user.openai_key else {
            return Ok(());
        };

        let mut document = Document::query()
            .filter(Document::id.eq(self.document_id) & Document::user_id.eq(user.id))
            .first_or_fail()
            .await?;

        // ✅ The key is read from an encrypted column when the job runs, for this run only
        let response = ai::prompt(format!("Summarize this document:\n\n{}", document.content))
            .provider(OpenAi::with_api_key(api_key.as_str()))
            .model(Model::Cheapest)
            .await?;

        update!(document { summary: Some(response.output) }).await?;

        Ok(())
    }
}
```

The `User` model declares the key as `#[serde(skip)] pub openai_key: Option<Encrypted<String>>` on a `text` column.

## Why

- **The key exists in plain text only in memory, for one run**
- **Queues, logs and failed jobs hold IDs, not secrets**

Reference: `<docs>/ai.md` (Runtime providers and user keys, Providers and failover) · `<docs>/encryption.md` (Encrypting model columns) · `<docs>/queues.md` (Creating jobs) · Internal: `media-attachments-from-trusted-sources`

---

## Do Not Rely on on_finish for Work That Must Happen After a Stream

**Impact: HIGH (Prevents losing the usage and history of every finished step when the browser disconnects mid-stream)**

## Why It Matters

- **A disconnect cancels the run**: "When a browser disconnects mid-stream, Laravel drops the stream receiver and cancels the upstream provider request immediately so you stop paying for unused tokens." The stream's `on_finish` callback does not run when the client disconnects and drops the stream early (source: `laravel-rust-ai-0.7.0/src/ai/stream.rs:228-232`); `on_abort` runs instead, with no response
- **So `on_finish` is the wrong place for records you need**: usage counted for billing, the assistant's reply saved to your own table. A user who closes the tab before the end gets an answer you never stored, and tokens you never counted
- **Stored conversations save as they go**: "Laravel saves each message as soon as its step finishes rather than waiting until the entire turn completes", and each assistant message row has a `usage` column with its token counts. Stream with `.for_user(&user)` and read history and usage from those tables
- **Broadcast only on private channels**: `.broadcast(..)` publishes every event, prompt output included, to the channel you give it; use `Channel::private(..)` with a channel authorization callback that checks the user (as the docs' `Channel::private("reports.42")?`), never a public channel
- **Tested on laravel-rust 0.7.0**: reading the Incorrect handler's SSE response to the end ran `on_finish` and wrote the usage row; with a stream whose run was still inside a tool call, dropping the response after the first frame skipped `on_finish` and ran `on_abort`. The Correct stream, read to the end, stored the prompt and the assistant reply, the reply with its `usage`, and a `conversation_id` stored by another agent, or owned by another user, got `404`. Agent struct names must be unique for that check: two `BillingAgent` structs in different modules had the same `name()`

## Incorrect

```rust
use laravel::ai::{Agent, Stream};
use laravel::model::create;
use laravel::prelude::*;

use crate::ai::agents::SupportAgent;
use crate::models::{AiUsage, User};

#[laravel::input]
#[validate(authenticated)]
pub struct ChatMessage {
    #[validate(required, max_length(2000))]
    pub message: String,
}

pub async fn chat(Authenticated(user): Authenticated<User>, Valid(input): Valid<ChatMessage>) -> Stream<String> {
    let user_id = user.id;

    SupportAgent { user_id }
        .prompt(input.message)
        .stream()
        // ❌ Skipped when the browser disconnects before the end
        .on_finish(move |response| async move {
            create!(AiUsage { user_id, tokens: response.usage.total_tokens() as i64 }).await?;

            Ok(())
        })
}
```

## Correct

```rust
use laravel::ai::{Agent, Participant, Stream};
use laravel::db;
use laravel::prelude::*;

use crate::ai::agents::SupportAgent;
use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct ChatMessage {
    #[validate(required, max_length(2000))]
    pub message: String,
    pub conversation_id: Option<String>,
}

pub async fn chat(
    Authenticated(user): Authenticated<User>,
    Valid(input): Valid<ChatMessage>,
) -> laravel::Result<Stream<String>> {
    let agent = SupportAgent { user_id: user.id };

    // Only the user's own conversation, stored by this agent (see conv-approvals-by-authorized-reviewer)
    if let Some(id) = &input.conversation_id {
        let (participant_type, participant_id) = (&user).participant_identity();

        let owned = db::table("agent_conversations")
            .filter(
                db::col("id").eq(id)
                    & db::col("participant_type").eq(participant_type)
                    & db::col("participant_id").eq(participant_id),
            )
            .exists()
            .await?;

        let other_agent = db::table("agent_conversation_messages")
            .filter(db::col("conversation_id").eq(id) & db::col("agent").ne(agent.name()))
            .exists()
            .await?;

        if !owned || other_agent {
            laravel::abort!(404);
        }
    }

    // ✅ Each finished step is saved with its usage, even if the browser leaves early
    Ok(agent.for_user(&user).conversation(input.conversation_id).prompt(input.message).stream())
}
```

To list a user's chats and their usage, query the conversation tables with the owner check from `conv-resume-through-owner`.

## Why

- **Every finished step is recorded**: per step, not at the end of a stream that may not end. The step running at the disconnect is cancelled and never stored
- **The history survives a closed tab**: the user's prompt and every finished step are already stored

Reference: `<docs>/ai.md` (HTTP streams, Consuming streams in Rust, Broadcasting streams, Storing conversations, Database tables) · `<docs>/broadcasting.md` (Authorizing subscriptions) · Internal: `conv-resume-through-owner`

---

## Never Build Attachment Paths or URLs from Request Input

**Impact: HIGH (Prevents the app from reading its own .env or any server file and sending it to the AI provider)**

## Why It Matters

- **`from_path` reads the server's disk**: it attaches "a local path relative to your application's base path", and the file is read "when the prompt runs". In 0.7.0 the path is joined to the base path with no check, so `../` climbs out and an absolute path replaces it (source: `laravel-rust-ai-0.7.0/src/ai/message.rs:452-460`). A user-supplied path sends `.env`, keys or any readable file to the provider, and the model can quote it back
- **Attach the upload itself**: "To attach an uploaded file from a multipart form submission, pass `&input.receipt` directly to `.attach(...)`", and validate it first (`image`, `mimes(..)`, `max_kilobytes(..)`). For stored files, take the path from a record the user owns, never from the request
- **URLs are fetched by the provider, not by Laravel**: `Attachment::from_url` sends the URL to the provider, which downloads it (source: `providers/openai.rs:1033`, `providers/gemini.rs:760-764`); Laravel Cloud refuses remote URLs (source: `providers/laravel_cloud.rs:283-290`; for embeddings the docs say "pass attachments from bytes, a local path, or a storage disk rather than a remote URL"). A user-supplied URL is still content you did not check
- **Only images go by URL on OpenAI-compatible providers**: since 0.7.0, "A file that isn't an image can't be attached by URL, so `Attachment::from_url` now returns an error for one. Attach the file's contents instead." The run fails before any request (source: `laravel-rust-ai-0.7.0/src/ai/providers/openai_compatible.rs:873-879`)
- **A stored conversation reads the file again on later turns**: since 0.7.0, "Laravel stores a reference to each file and reads it again on later turns, so keep the files for as long as the conversation may continue." The path is read as it is then, so a file written over at that path is what the next turn sends. Store each file under a new name, and delete the file when the user deletes it: "If a file has been deleted, Laravel tells the model that the attachment is no longer available and continues the conversation."
- **Messages from the client count too**: an attachment inside a deserialized `Message` can be a `path` or `storage` source, which the SDK reads the same way (see `conv-approvals-by-authorized-reviewer`). Never build `Message` values from request input
- **Generated media on the `public` disk is public**: `.store(..)` writes to the default disk; chain `.disk("public")` only for files anyone with the URL may see
- **Tested on laravel-rust 0.7.0**: with a gateway key configured and the HTTP client faked, posting `{"path": ".env"}` to the Incorrect handler sent a request to the provider whose body held the lab's `.env` file, base64-encoded; the Correct handler rejected the same request with `422`, and a PDF upload reached the faked agent as one attachment. On an OpenAI-compatible provider, `from_url` with a PDF failed with `only images can be attached by URL` and sent nothing, while a PNG URL was sent. In a stored conversation the message row held the path, not the bytes; after the file was written over, the next turn sent the new contents, and after it was deleted, the next turn told the model the attachment `is no longer available`

## Incorrect

```rust
use laravel::ai::{self, Attachment};
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct SummarizeFile {
    #[validate(required)]
    pub path: String,
}

pub async fn summarize(Authenticated(_user): Authenticated<User>, Valid(input): Valid<SummarizeFile>) -> laravel::Result<String> {
    // ❌ ".env" or "/etc/passwd": the server reads the file and sends it to the provider
    let response = ai::prompt("Summarize this file.")
        .attach(Attachment::from_path(&input.path))
        .await?;

    Ok(response.output)
}
```

## Correct

```rust
use laravel::ai;
use laravel::http::UploadedFile;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct SummarizeFile {
    // ✅ The user's own file, checked by its contents
    #[validate(required, mimes("pdf"), max_kilobytes(10240))]
    pub file: UploadedFile,
}

pub async fn summarize(Authenticated(_user): Authenticated<User>, Valid(input): Valid<SummarizeFile>) -> laravel::Result<String> {
    let response = ai::prompt("Summarize this file.").attach(&input.file).await?;

    Ok(response.output)
}
```

## Why

- **Only the bytes the user sent leave the server**
- **The file is checked before it costs anything**: type and size are validated before the provider call

Reference: `<docs>/ai.md` (Attachments, Storing conversations, Multimodal embeddings, Generating and editing images, Storing images) · `<docs>/upgrade.md` (v0.7.0) · `<docs>/validation.md` (Files) · Internal: `cost-user-api-keys`

---

## Prevent Stray Prompts, or the Fake Makes Up Replies

**Impact: HIGH (Prevents tests that pass on an invented `Fake response.` or schema example instead of a scripted reply)**

## Why It Matters

- **An unscripted prompt still gets an answer**: without `.prevent_stray_prompts()`, a prompt with no queued reply is answered with the text `Fake response.`, or for a structured agent with an example built from its schema (`"example"` for strings, `false` for booleans) (source: `laravel-rust-ai-0.7.0/src/ai/fake.rs:246-252`). A second turn, a second agent or a sub-agent you forgot to script passes the test with that invented reply
- **`prevent_stray_prompts()` turns it into a failure**: "Calling `.prevent_stray_prompts()` fails any prompt that does not have a scripted reply". Queue one reply (or script) per prompt the code makes, and assert how many there were
- **The other fakes behave the same way**: the embeddings and classification fakes return deterministic or neutral values for unqueued calls ("Without scripted replies, the fake returns neutral defaults matching each question's type"), and their `.prevent_stray_embeddings()` / `.prevent_stray_classifications()` fail any call without a queued `.reply(..)`. A `.reply_with(..)` callback stays queued and answers every later call (source: `classification_fake.rs:258-262`, `embedding_fake.rs:87-91`), so it never runs out
- **Tested on laravel-rust 0.7.0**: the Incorrect test passed, its second turn answered with `Fake response.`; the Correct test passed with the scripted second reply, and with only one reply queued its second turn failed with an error. An unscripted prompt to a structured agent returned the summary `example`, and `prevent_stray_embeddings()` with no queued reply failed an `ai::embed` call

## Incorrect

```rust
use app::ai::agents::SupportAgent;
use app::models::User;
use laravel::ai::Agent;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_answers_a_follow_up(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ❌ One reply for two prompts, and nothing fails the unscripted one
    let _fake = SupportAgent::fake().reply("Your order is on its way.");

    let first = SupportAgent { user_id: user.id }.for_user(&user).prompt("Where is my order?").await?;
    let conversation = first.conversation_id.expect("stored");

    let second = SupportAgent { user_id: user.id }
        .for_user(&user)
        .resume(&conversation)
        .prompt("When will it arrive?")
        .await?;

    // Passes on the fake's made-up "Fake response."
    assert!(!second.output.is_empty());

    Ok(())
}
```

## Correct

```rust
use app::ai::agents::SupportAgent;
use app::models::User;
use laravel::ai::Agent;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_answers_a_follow_up(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ✅ A reply per prompt, and any other prompt fails the test
    let fake = SupportAgent::fake()
        .reply("Your order is on its way.")
        .reply("It arrives tomorrow.")
        .prevent_stray_prompts();

    let first = SupportAgent { user_id: user.id }.for_user(&user).prompt("Where is my order?").await?;
    let conversation = first.conversation_id.expect("stored");

    let second = SupportAgent { user_id: user.id }
        .for_user(&user)
        .resume(&conversation)
        .prompt("When will it arrive?")
        .await?;

    assert_eq!(second.output, "It arrives tomorrow.");
    fake.assert_prompted_times(2);

    Ok(())
}
```

## Why

- **A missing script is a failing test**, not a test that checks an invented answer
- **Assertions compare against what you scripted**, so a change in how many prompts the code makes shows up

Reference: `<docs>/ai.md` (Testing agents, Testing embeddings, Testing classification) · Internal: `test-script-tool-calls`

---

## Script Tool Calls So Your Real Tools Run in Tests

**Impact: HIGH (Prevents tests that pass while the tool's authorization is broken)**

## Why It Matters

- **`.reply(..)` skips the tools**: it answers the prompt in one step, so no tool runs. A test that only checks the reply text passes whatever the tools do
- **`.script([..])` runs them**: "`Reply::call(tool_name, arguments)` makes the fake request a single tool call on that step, causing Laravel to run your actual tool function with those JSON arguments." Script the call an attacker would cause (another user's ID, an amount over the limit) and assert what the tool did: `fake.assert_tool_called(..)`, the failed tool result in `response.messages`, the rows in the database, `is_awaiting_approval()` for gated tools
- **Tools can also be tested alone**: "Because `#[ai::tool]` leaves your original `async fn` intact, you can also call `lookup_order(42).await` directly in a unit test without involving a model"
- **Tested on laravel-rust 0.7.0**: a `.reply(..)` test like the Incorrect one passed against both the scoped and the unscoped `lookup_order` agent from `tools-scope-records-to-user`, with no tool called; the Correct test passed against the scoped agent and failed against the unscoped one

## Incorrect

```rust
use app::ai::agents::SupportAgent;
use app::models::User;
use laravel::ai::Agent;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_reports_order_status(_app: Application) -> laravel::Result<()> {
    let me = User::factory().create().await?;

    // ❌ One step, no tool call: lookup_order never runs, so its user scope is never tested
    let fake = SupportAgent::fake().reply("Order #7 was delivered.").prevent_stray_prompts();

    let response = SupportAgent { user_id: me.id }.prompt("Where is order 7?").await?;

    assert_eq!(response.output, "Order #7 was delivered.");
    fake.assert_prompted_times(1);

    Ok(())
}
```

## Correct

```rust
use app::ai::agents::SupportAgent;
use app::models::{Order, User};
use laravel::ai::{Agent, Reply};
use laravel::model::create;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_cannot_read_another_users_order(_app: Application) -> laravel::Result<()> {
    let me = User::factory().create().await?;
    let other = User::factory().create().await?;
    let theirs = create!(Order { user_id: other.id, status: "shipped", total_cents: 1_000 }).await?;

    // ✅ The fake asks for the call a prompt injection would cause; the real tool runs
    let fake = SupportAgent::fake()
        .script([
            Reply::call("lookup_order", json!({ "order_id": theirs.id })),
            Reply::text("I can't find that order."),
        ])
        .prevent_stray_prompts();

    let response = SupportAgent { user_id: me.id }.prompt(format!("Where is order {}?", theirs.id)).await?;

    fake.assert_tool_called("lookup_order");

    let results: Vec<_> = response.messages.iter().flat_map(|m| m.tool_results_iter()).collect();
    assert_eq!(results.len(), 1);
    assert!(results[0].failed);

    Ok(())
}
```

## Why

- **The test exercises the code that protects users**: the tool, its scope and its error
- **Attacks become regression tests**: the scripted call is the prompt injection you are defending against

Reference: `<docs>/ai.md` (Scripting multi-step tool runs, Defining tools) · Internal: `tools-scope-records-to-user`, `test-prevent-made-up-replies`

---

## Use an Explicit Threshold Before Acting on a Classification

**Impact: MEDIUM (Prevents a 51% spam guess from deleting a real customer's comment)**

## Why It Matters

- **The bare boolean is a coin-flip cut-off**: the prelude's `.decide(...)` "returns a plain `bool` (using a `0.5` threshold by default)", and `is_true()` is true at a probability of 0.5 or more (source: `laravel-rust-ai-0.7.0/src/ai/classification.rs:581-595`). Classification models "return calibrated probabilities directly": use them
- **Pick the threshold by the cost of being wrong**: `is_true_above(threshold)`, or `.threshold(...)` on the prelude call. Hold or flag for a person in the uncertain band instead of taking an action you cannot undo
- **Ask related questions in one call**: "When you want to evaluate several criteria against the same input in one request, chain `.boolean`, `.choice`, and `.score` questions"
- **Tested on laravel-rust 0.7.0**: with the classification fake replying 0.55, the Incorrect handler deleted the comment; the Correct handler kept it and did not hold it, and at 0.95 it held it for review

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Comment;

pub async fn moderate(comment: Comment) -> laravel::Result<()> {
    // ❌ true at 0.5: half-sure is enough to delete
    if comment.body.decide("Is this comment spam?").await? {
        comment.delete().await?;
    }

    Ok(())
}
```

## Correct

```rust
use laravel::ai;
use laravel::model::update;

use crate::models::Comment;

pub async fn moderate(mut comment: Comment) -> laravel::Result<()> {
    let spam = ai::classify(&comment.body).decide("Is this comment spam?").await?;

    // ✅ Only a confident answer acts, and the action can be undone by a moderator
    if spam.is_true_above(0.9) {
        update!(comment { held: true }).await?;
    }

    Ok(())
}
```

## Why

- **Mistakes are rare and reversible**: an uncertain answer changes nothing, and a confident one holds the comment instead of deleting it
- **The threshold is visible in code review**, instead of hidden in a default

Reference: `<docs>/ai.md` (Yes / no decisions, Asking multiple questions, Testing classification) · Internal: `test-prevent-made-up-replies`
