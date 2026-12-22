---
title: Validate Lengths and Allowed Values to Match the Column
impact: MEDIUM
impactDescription: Prevents 500s for input that is simply too long or not an allowed value
tags: laravel-go, postgresql, column-types, varchar, enum, validation
---

## Validate Lengths and Allowed Values to Match the Column

**Impact: MEDIUM (Prevents 500s for input that is simply too long or not an allowed value)**

## Why It Matters

- **`String` has a length limit**: `Char` and `String` hold "Text of up to 255 characters. Set another length with `.Length(n)`". On PostgreSQL `String` is `varchar(255)` (and `Char` is `character(255)`), and a longer value is refused
- **The database error is a `500`**: "A query that fails returns a `*db.QueryError`, so passing it to `web.Fail` from a handler produces a `500` response". `db.FailureOf` has no kind for a value that is too long, so it reports `db.OtherFailure`
- **`Enum` is a check constraint on PostgreSQL**: "Text that must be one of the listed values"; a value outside the list fails with a check violation, also a `500` through `web.Fail`
- **Validate both in the form**: `rule.Max(255)` for a `String` column (or the `.Length(n)` you set), and the same list for an `Enum` column. Use `Text` for text with no natural limit, such as a post body
- **Tested on go.laravel.com v0.5.0 on PostgreSQL 18**: posting a 256-character title to the Incorrect handler answered `500` (`value too long for type character varying(255)`, SQLSTATE 22001, `db.FailureOf` `db.OtherFailure`), and the status `pending` answered `500` with a check violation (`db.CheckViolation`). The Correct handler answered `422` with errors for `title` and `status`, and stored a title of 255 `é` characters (510 bytes) with `204`. `table.Enum("status", "draft", "published").Default("draft").Change()` made the column a `varchar` with a `CHECK` constraint. `table.Char("code")` created a `character` column, and a title containing a NUL character passed the Correct rules and answered `500` (`invalid byte sequence for encoding "UTF8": 0x00`)

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type StorePost struct {
	Title  string `json:"title"`
	Body   string `json:"body"`
	Status string `json:"status"`
}

// ❌ Nothing limits the title to the column's 255 characters or the status to the
// enum's values, so the database refuses them and the handler answers 500
func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required),
		rule.Field(&f.Body, rule.Required),
		rule.Field(&f.Status, rule.Required),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate

	post := models.Post{UserID: user.ID, Title: form.Title, Body: form.Body, Status: form.Status}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type StorePost struct {
	Title  string `json:"title"`
	Body   string `json:"body"`
	Status string `json:"status"`
}

// ✅ The rules match the columns: String("title") is 255 characters, and
// Enum("status", "draft", "published") allows two values
func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
		rule.Field(&f.Body, rule.Required),
		rule.Field(&f.Status, rule.Required, rule.In("draft", "published")),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate

	post := models.Post{UserID: user.ID, Title: form.Title, Body: form.Body, Status: form.Status}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **Users get a field error they can fix**, not a `500`, for text that is too long or a value outside the list (a NUL character still needs a rule of its own, see below). Since v0.5.0, `model.Create` outside a transaction runs again when the connection drops after the insert ran, which can store the post twice. Where that matters, give the row a unique reference with a unique index, written so a repeat is a no-op (`InsertOrIgnore` returns 0; or, outside a transaction, treat `db.IsUniqueViolation` as already stored), see `index-unique-under-concurrency`
- **`rule.Max` counts what `varchar` counts**: "Lengths count characters, not bytes, and limits are inclusive", so text in any language fits the length. PostgreSQL text cannot hold a NUL character at all: such input still fails as a `500` after validation, so refuse it in the form if clients may send it
- **Keep the column and the rule in step, in the right order for a rolling deploy**: to allow more (a longer `.Length(n)`, a new `Enum` value), migrate the column first and deploy the wider rule after it; to allow less, deploy the narrower rule first, clean up existing rows, then migrate the column. Otherwise one build's input meets the other build's column

Reference: `<docs>/schema.md` (Column types, Changing columns, Check constraints) · `<docs>/database.md` (Handling errors) · `<docs>/validation.md` (Text and choices) · lab tests `TestTypesStringLengthMatchesValidation` · Internal: `index-unique-under-concurrency`
