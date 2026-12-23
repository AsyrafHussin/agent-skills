---
title: Return Only the Fields the Model Needs from a Tool
impact: HIGH
impactDescription: Prevents internal notes, other columns and IDs from reaching the provider and the user through the model
tags: laravel-rust, rust, ai, tools, data-exposure, similarity-search
---

## Return Only the Fields the Model Needs from a Tool

**Impact: HIGH (Prevents internal notes, other columns and IDs from reaching the provider and the user through the model)**

## Why It Matters

- **Whatever a tool returns goes to the provider, and the model may repeat it**: Laravel "runs the function, feeds the tool's output back to the model". A model returned whole is serialized with every field that `Serialize` includes, such as internal notes, flags and foreign keys. The model can quote any of it to the user, and a prompt can ask it to
- **The similarity search tool strips only the vector**: `tools::similarity_search` "returns matching records to the agent with the vector column stripped", so every other column goes to the model. "If you'd like to choose which fields the agent receives, pass a closure to `tools::similarity_search_using`"
- **Instructions are not a secret store either**: the model can repeat its instructions when asked. Keep API keys, other users' data and anything the user may not see out of `instructions()` and out of tool results
- **Same rule as for the browser**: send a response struct or `json!` with chosen fields, as `http-responses-send-only-needed` in `laravel-rust-best-practices` does for props
- **Tested on laravel-rust 0.5.0**: the Incorrect order tool and the plain `similarity_search` tool both returned the `internal_note` / `internal_notes` text and the `user_id` to the model; the Correct tools returned only the chosen fields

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
