---
title: Give Factories the Owner the Test Acts As
impact: HIGH
impactDescription: Prevents owner tests that pass only while the policy check is missing, and fail once it is added
tags: laravel-go, testing, factories, for, policies, ownership
---

## Give Factories the Owner the Test Acts As

**Impact: HIGH (Prevents owner tests that pass only while the policy check is missing, and fail once it is added)**

## Why It Matters

- **A factory makes its own parent**: "Ending the factory with `For(User)` gives each post a user of its own". "Before the factory inserts each post, it creates a user with the `User` factory". So `client.Create(factories.Post)` belongs to a stranger, not to the user the test acts as
- **The owner test then tests the wrong thing**: a test that the owner can delete their post passes only while the policy is missing (anyone can delete); once the check is added, the test fails with `403` and looks like an app bug
- **Pass the owner**: "Whenever a caller supplies a user itself, through a later `For` ... Laravel skips the `User` factory completely". Add a stranger and check both
- **Name the relationship when a model has two to the same parent**: "If a post belongs to a user as both an author and an editor, choose the relationship by name, as in `factories.Post.For(user, "author")`"
- **Tested on go.laravel.com v0.5.0**: `client.Create(factories.Post)` created a second user and gave the post that user's ID; with no policy check, the Incorrect test passed; with the check, the same test failed with "want status 204 No Content"; the Correct test failed against the missing check with "want status 403 Forbidden"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ The post belongs to a user the factory made, so this passes only without a policy
func TestOwnersCanDeleteTheirPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	post := client.Create(factories.Post)

	client.ActingAs(&user).Post(fmt.Sprintf("/posts/%d/destroy", post.ID), nil).AssertNoContent()
	client.AssertModelMissing(&post)
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ The post belongs to the owner; a stranger is refused, the owner is not
func TestOnlyTheOwnerCanDeleteAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	stranger := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))
	target := fmt.Sprintf("/posts/%d/destroy", post.ID)

	client.ActingAs(&stranger).Post(target, nil).AssertForbidden()
	client.AssertModelExists(&post)

	client.ActingAs(&owner).Post(target, nil).AssertNoContent()
	client.AssertModelMissing(&post)
}
```

## Why

- **The test's data says who owns what**, so the policy is what the test checks

Reference: `<docs>/factories.md` (Parents in a factory, Creating models with factories, Belongs to) · Internal: `http-authorization-matrix`
