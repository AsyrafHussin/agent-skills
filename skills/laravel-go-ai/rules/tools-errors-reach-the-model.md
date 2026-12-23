---
title: A Tool's Error Text Goes to the Model, So Return a Short Safe Message
impact: HIGH
impactDescription: Prevents internal hosts, accounts and error bodies from reaching the provider, the model's answer and the conversation tables
tags: laravel-go, ai, tools, errors, logging
---

## A Tool's Error Text Goes to the Model, So Return a Short Safe Message

**Impact: HIGH (Prevents internal hosts, accounts and error bodies from reaching the provider, the model's answer and the conversation tables)**

## Why It Matters

- **The error text is stored and shown**: it goes to the model, which may quote it to the user; a stored conversation keeps it in `tool_results`; and `res.Response()` sends tool results to the browser (`output-response-sends-tool-results`)
- **Errors become tool results**: "If a tool handler returns an error or panics, Laravel catches it, dispatches `ai.ToolFailed`, and returns an error `ai.ToolResult` to the model so the model can recover or explain the failure instead of crashing the request." The result is `{"error": err.Error()}` (`ai/loop.go`, `executeLocalTools`), so the whole text is sent
- **A panic is caught the same way**: its message (`tool "name" panicked: ...`) also goes to the model
- **Log the details, return a sentence**: write the cause with `slog.ErrorContext(ctx, ...)`, which keeps the request's context, and return an error the model can repeat
- **Tested on go.laravel.com v0.5.0** (`TestToolsErrorsReachTheModel`): the billing service (faked with `httpclienttest`) answered `500` with a database login error; with the Incorrect tool that text (`billing_admin at 10.0.3.7`) was in the next request to the model; with the Correct tool only "the billing service is not answering; try again later" was

## Incorrect

```go
package invoices

import (
	"context"
	"errors"
	"fmt"

	"go.laravel.com/ai"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"

	"app/models"
)

type InvoiceInput struct {
	OrderID int64 `json:"order_id" ai:"min=1"`
}

// ❌ The returned error's text is sent to the model, word for word
var InvoiceStatus = ai.Function("invoice_status", "Check the invoice for one of the customer's orders.",
	func(ctx context.Context, in InvoiceInput) (string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return "", errors.New("sign in required")
		}
		order, err := model.Query[models.Order]().
			WhereEq("id", in.OrderID).
			WhereEq("user_id", user.ID).
			First(ctx)
		if err != nil {
			return "", errors.New("order not found")
		}
		res, err := httpclient.Get(ctx, fmt.Sprintf("https://billing.internal.test/invoices/%d", order.ID))
		if err != nil {
			return "", err
		}
		if res.Failed() {
			return "", fmt.Errorf("billing service returned %d: %s", res.Status, res.Text())
		}

		return res.Text(), nil
	},
)

var Billing = ai.Agent("invoices").
	Instructions("Answer questions about the customer's invoices.").
	Tools(InvoiceStatus)
```

## Correct

```go
package invoices

import (
	"context"
	"errors"
	"fmt"
	"log/slog"

	"go.laravel.com/ai"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"

	"app/models"
)

type InvoiceInput struct {
	OrderID int64 `json:"order_id" ai:"min=1"`
}

var errBillingDown = errors.New("the billing service is not answering; try again later")

// ✅ The details go to the log; the model gets a short message it can repeat to the user
var InvoiceStatus = ai.Function("invoice_status", "Check the invoice for one of the customer's orders.",
	func(ctx context.Context, in InvoiceInput) (string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return "", errors.New("sign in required")
		}
		order, err := model.Query[models.Order]().
			WhereEq("id", in.OrderID).
			WhereEq("user_id", user.ID).
			First(ctx)
		if err != nil {
			return "", errors.New("order not found")
		}
		res, err := httpclient.Get(ctx, fmt.Sprintf("https://billing.internal.test/invoices/%d", order.ID))
		if err != nil {
			slog.ErrorContext(ctx, "invoice lookup failed", "order_id", order.ID, "error", err)
			return "", errBillingDown
		}
		if res.Failed() {
			slog.ErrorContext(ctx, "invoice lookup failed", "order_id", order.ID, "status", res.Status)
			return "", errBillingDown
		}

		return res.Text(), nil
	},
)

var Billing = ai.Agent("invoices").
	Instructions("Answer questions about the customer's invoices.").
	Tools(InvoiceStatus)
```

## Why

- **The model still recovers**: a short error lets it tell the user to try later, which is all the long one was for
- **The log keeps the details** for you, where users and the provider cannot see them; the `ai.ToolFailed` event only sees the short error the tool returned

Reference: `<docs>/ai.md` (Concurrency and errors, Events and tracing) · Internal: `output-response-sends-tool-results`, `tools-untrusted-content-cannot-act`
