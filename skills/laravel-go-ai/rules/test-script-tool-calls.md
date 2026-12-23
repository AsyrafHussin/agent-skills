---
title: Script Tool Calls So the Real Tools Run, and Assert What They Returned
impact: HIGH
impactDescription: Prevents agent tests that never run a tool, so a broken permission check ships
tags: laravel-go, ai, testing, aitest, tools
---

## Script Tool Calls So the Real Tools Run, and Assert What They Returned

**Impact: HIGH (Prevents agent tests that never run a tool, so a broken permission check ships)**

## Why It Matters

- **A scripted text answer skips the tools**: the model "answers" at once, so no tool runs and nothing about them is tested
- **Scripted calls run your code**: "Queue tool-call steps with `aitest.Call(toolName, args)` followed by the model's final answer. Your real Go tool handlers execute during the test, including database queries and approval checks"
- **Script the attack**: a call with another user's ID is the case that matters; then assert what the tool sent back. Each `aitest.RecordedRequest` holds the messages of one model step, so the step after the call carries the tool's result
- **`AssertPromptedCount` counts steps**: "a run that calls a tool once and then answers counts as 2"
- **Tested on go.laravel.com v0.5.0** (`run_all.sh`, `LAB_BROKEN=unscoped-lookup`): with a `lookup_order` tool that dropped its user filter, the Incorrect test still passed and the Correct test failed; both passed against the working tool

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/aitest"

	"app/database/factories"
	"app/tests"
)

// ❌ The scripted model answers at once, so lookup_order never runs and its
// user check is never tested
func TestSupportAnswersAboutOrders(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	fake := aitest.New(client).PreventStrayPrompts()
	fake.Respond(aitest.Text("Your order has shipped."))

	client.ActingAs(&user).
		PostJSON("/support/ask", map[string]any{"question": "Where is order 1?"}).
		AssertOK().
		AssertJSONPath("answer", "Your order has shipped.")

	fake.AssertPromptedText("Where is order 1?")
}
```

## Correct

```go
package feature_test

import (
	"encoding/json"
	"strings"
	"testing"

	"go.laravel.com/aitest"
	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// sentToModel reports whether text appears in the messages of a recorded step.
func sentToModel(req aitest.RecordedRequest, text string) bool {
	raw, err := json.Marshal(req.Request.Messages)
	return err == nil && strings.Contains(string(raw), text)
}

// ✅ The script makes the model ask for another customer's order, so the real tool
// runs, and the test checks what the tool sent back to the model
func TestSupportCannotReadOtherCustomersOrders(t *testing.T) {
	client := tests.New(t)
	alice := client.Create(factories.User)
	bob := client.Create(factories.User)
	bobs := models.Order{UserID: bob.ID, Status: "paid", TotalCents: 98765}
	if err := model.Create(client.Context(), &bobs); err != nil {
		t.Fatal(err)
	}
	fake := aitest.New(client).PreventStrayPrompts()
	fake.Respond(
		aitest.Call("lookup_order", map[string]any{"order_id": bobs.ID}),
		aitest.Text("I could not find that order."),
	)

	client.ActingAs(&alice).
		PostJSON("/support/ask", map[string]any{"question": "Where is my order?"}).
		AssertOK()

	fake.AssertToolCalled("lookup_order")
	fake.AssertPrompted(func(req aitest.RecordedRequest) bool {
		return sentToModel(req, "order not found")
	})
	fake.AssertNotPrompted(func(req aitest.RecordedRequest) bool {
		return sentToModel(req, "98765")
	})
}
```

The handler under test is the Correct `Ask` from `tools-scope-ids-to-the-user`, at `POST /support/ask` behind `auth.Authenticate`.

## Why

- **The test fails when the check is removed**: that is the point of a test for a check
- **The same pattern tests approvals**: script a call to a `NeedsApproval` tool and assert the run paused (`res.AwaitingApproval()`) before anything was written

Reference: `<docs>/ai.md` (Testing agents, Scripting multi-step tool runs) · Internal: `tools-scope-ids-to-the-user`, `test-prevent-stray-calls`
