---
title: Script Every Fake's Answers and Fail on Calls You Did Not Script
impact: HIGH
impactDescription: Prevents AI tests that pass because the fake said yes to everything
tags: laravel-go, ai, testing, aitest, fakes
---

## Script Every Fake's Answers and Fail on Calls You Did Not Script

**Impact: HIGH (Prevents AI tests that pass because the fake said yes to everything)**

## Why It Matters

- **Unscripted fakes answer anyway**: an agent fake with nothing queued replies `Fake response.` (`aitest/aitest.go`); the classification fake answers every yes/no question with probability 0.9 and every choice with the first option (`aitest/fakes.go`, `defaultClassificationAnswers`). The docs call these "neutral defaults", but 0.9 is a confident yes
- **So a test can pass whatever the code sends**: a spam check that reads the wrong field still rejects spam in the test
- **Prevent stray calls**: "call `fake.PreventStrayPrompts()` so unexpected model requests fail loudly"; the other fakes have `.PreventStray()`. Then answer with `Respond` or `RespondFunc` based on the input, and assert on what was sent (`AssertClassified`, `AssertPrompted`)
- **Keep the fake you installed**: each `aitest` constructor returns the fake to script and assert on; a second install of the same kind fails the test (`internal/fake`, `Install`)
- **Tested on go.laravel.com v0.5.0** (`run_all.sh`, `LAB_BROKEN=classify-name`): with a handler that classified the author's name instead of the comment, the Incorrect test still passed and the Correct test failed; both passed against the working handler. `TestFakesAnswerWhenNothingIsScripted` checked the `Fake response.` and 0.9 defaults

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/aitest"

	"app/database/factories"
	"app/tests"
)

// ❌ Nothing is scripted: the fake answers "yes, 0.9" to every yes/no question,
// so this passes whatever text the handler classifies
func TestSpamCommentIsRejected(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	aitest.FakeClassification(client)

	client.ActingAs(&user).
		PostJSON("/comments", map[string]any{"body": "Free crypto giveaway, click now!"}).
		AssertCreated().
		AssertJSONPath("status", "rejected")
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/aitest"

	"app/database/factories"
	"app/tests"
)

// ✅ The answer depends on what was asked, any other call fails the test,
// and the test checks which text was classified
func TestSpamCommentIsRejected(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	fake := aitest.FakeClassification(client).
		RespondFunc(func(req aitest.RecordedClassification) (any, error) {
			if req.Contains("Free crypto") {
				return 0.97, nil
			}
			return 0.02, nil
		}).
		PreventStray()

	client.ActingAs(&user).
		PostJSON("/comments", map[string]any{"body": "Free crypto giveaway, click now!"}).
		AssertCreated().
		AssertJSONPath("status", "rejected")

	fake.AssertClassifiedTimes(1)
	fake.AssertClassified(func(req aitest.RecordedClassification) bool {
		return req.Contains("Free crypto") && req.HasQuestion("decision")
	})
}
```

The handler under test is the Correct handler from `media-classify-with-thresholds`, at `POST /comments` behind `auth.Authenticate`. Single-question calls use the key `"decision"` for `Decide`.

## Why

- **A scripted answer tied to the input proves the input**: the fake says spam only for the spam text
- **Stray calls are bugs**: an extra model or classification call costs money in production; in tests it should fail

Reference: `<docs>/ai.md` (Testing agents, Testing classification) · Internal: `test-script-tool-calls`, `media-classify-with-thresholds`
