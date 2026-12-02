---
title: Use Exhaustive JSON Assertions for Fields That Must Not Leak
impact: HIGH
impactDescription: Prevents JSON tests that pass while the response sends a password hash or another private field
tags: laravel-go, testing, json, assertjson, assertjsonmatches, data-exposure
---

## Use Exhaustive JSON Assertions for Fields That Must Not Leak

**Impact: HIGH (Prevents JSON tests that pass while the response sends a password hash or another private field)**

## Why It Matters

- **Most JSON assertions ignore extra keys**: "`AssertJSON` checks that the body contains a value ... Laravel ignores the keys of an object that you don't mention". `AssertJSONFragment`, and `AssertJSONMatches` ending in `Etc()`, accept extra keys too
- **`AssertJSONMissing` checks a fragment, not a key**: it "checks that it appears nowhere", where "it" is the object you pass, key and value together. `AssertJSONMissing(map[string]any{"password": "password"})` passes while the bcrypt hash is in the body, because the hash is not the string `"password"`
- **The exhaustive tools**: "To check that a path has no value, use `AssertJSONMissingPath`". "`AssertJSONMatches` ... fails if any key in the body is left unchecked, unless you allow the rest with `Etc`". "To match the whole body, with no other keys or items, use `AssertExactJSON`"
- **Tested on go.laravel.com v0.1.0**: with the user endpoint also sending `password` (the hash), the Incorrect test passed; the Correct test failed with "has keys that no assertion checks: [\"password\"]"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/tests"
)

// ❌ Every one of these passes while the response also sends the password hash
func TestTheUserEndpointHidesThePassword(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.GetJSON(fmt.Sprintf("/api/users/%d", user.ID)).AssertOK().
		AssertJSON(map[string]any{"id": user.ID, "name": user.Name}).
		AssertJSONMissing(map[string]any{"password": "password"}).
		AssertJSONMatches(func(j *webtest.JSON) { j.Equals("id", user.ID).Equals("name", user.Name).Etc() })
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/tests"
)

// ✅ Every key is named, so any extra field fails the test
func TestTheUserEndpointSendsOnlyPublicFields(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.GetJSON(fmt.Sprintf("/api/users/%d", user.ID)).AssertOK().
		AssertJSONMissingPath("password").
		AssertJSONMatches(func(j *webtest.JSON) { j.Equals("id", user.ID).Equals("name", user.Name) })
}
```

## Why

- **A new field fails the test until someone decides it may be public**
- **Use `Etc` only where extra fields are harmless**, and never in a test about what must not be sent

Reference: `<docs>/testing.md` (Testing JSON APIs, Fluent JSON assertions) · Internal: `http-inertia-scope`
