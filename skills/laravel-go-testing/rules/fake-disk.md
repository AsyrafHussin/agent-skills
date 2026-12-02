---
title: Fake Every Disk a Test Writes To
impact: HIGH
impactDescription: Prevents tests that write into the app's real storage and pass on files an earlier run left behind
tags: laravel-go, testing, storage, fakedisk, filesystem
---

## Fake Every Disk a Test Writes To

**Impact: HIGH (Prevents tests that write into the app's real storage and pass on files an earlier run left behind)**

## Why It Matters

- **Without a fake, tests use the real disk**: `client.Disk("public")` is the app's own `storage/app/public` unless the disk is faked. A test writes there, nothing cleans it up, and git ignores it
- **Leftover files make later runs pass**: once a passing run has written `avatars/ada.txt`, `AssertExists` keeps passing after the handler stops writing the file
- **The fake is empty and private to the test**: "Pass `laraveltest.FakeDisk` the disks to fake when you build a test's client, and Laravel replaces each one, including `s3`, with an isolated, empty temporary directory for the duration of the test". "Each test's fake is a directory of its own, so tests that run at the same time never share files"
- **Check the contents**, not only that a file exists
- **Tested on go.laravel.com v0.1.0**: on a clean checkout the Incorrect test failed against a handler that writes nothing; after one passing run against the working handler it passed against the broken one, because the file was still in `storage/app/public`; the Correct test failed against the broken handler every time

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/tests"
)

// ❌ Writes to the real public disk, and passes on a file an earlier run left there
func TestUploadingAnAvatar(t *testing.T) {
	client := tests.New(t)

	client.PostJSON("/api/avatars?name=ada", nil).AssertCreated()

	client.Disk("public").AssertExists("avatars/ada.txt")
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/laraveltest"

	"app/tests"
)

// ✅ A fresh, empty disk for this test; the contents are checked
func TestUploadingAnAvatar(t *testing.T) {
	client := tests.New(t, laraveltest.FakeDisk("public"))

	client.PostJSON("/api/avatars?name=ada", nil).AssertCreated()

	client.Disk("public").AssertContents("avatars/ada.txt", "avatar of ada")
}
```

## Why

- **Every run starts from nothing**, so a pass means this run wrote the file
- **Fake the default disk with `laraveltest.FakeDisk()`** when the code writes through `storage.Put`

Reference: `<docs>/filesystem.md` (Testing) · `<docs>/testing.md` (Configuring your tests)
