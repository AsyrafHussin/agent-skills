---
title: Port Eloquent Models to Plain Structs, Casts to Field Types
impact: CRITICAL
impactDescription: Avoids JSON that silently loses $appends fields, writes to columns that do not exist, and rows from the PHP app that fail to load
tags: laravel-go, laravel-php, porting, models, casts, serialization, dates
---

## Port Eloquent Models to Plain Structs, Casts to Field Types

**Impact: CRITICAL (Avoids JSON that silently loses $appends fields, writes to columns that do not exist, and rows from the PHP app that fail to load)**

## In Laravel PHP

```php
class Post extends Model
{
    protected $hidden = ['internal_note'];

    protected $appends = ['excerpt'];

    protected function casts(): array
    {
        return [
            'published' => 'boolean',
            'published_at' => 'datetime',
            'meta' => 'array',
        ];
    }

    protected function excerpt(): Attribute
    {
        return Attribute::get(fn () => Str::limit($this->title, 10));
    }
}

class SocialAccount extends Model
{
    // column github_id
}

Route::get('/posts/{post}', fn (Post $post) => $post); // JSON with "excerpt"

$post->published_at->format('Y-m-d');
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class Post extends Model` | a plain struct in `models/` with an `ID` field and one field per column; embed `model.Model` to track which relationships were loaded (`data-relationships`) |
| `class User extends Authenticatable implements MustVerifyEmail` | `models.User` with value-receiver methods: `AuthIdentifier`, `AuthPassword`, `AuthRememberToken` (`auth.Authenticatable`), and `HasVerifiedEmail`, `EmailForVerification` (`auth.MustVerifyEmail`) |
| `$table = 'members'` | `func (Person) TableName() string` |
| attribute `github_id` | field `GitHubID` maps to `git_hub_id`; tag `db:"github_id"` |
| `$primaryKey = 'post_id'` | the key is always the field named `ID`; map it to the column with `db:"post_id"` |
| `$keyType`, `$incrementing`, `HasUuids`, `HasUlids` | the `ID` field's type: `int64`, `uuid.UUID`, or `string` tagged `db:",uuid"` / `db:",ulid"` |
| `$timestamps` | declare `CreatedAt` and `UpdatedAt`, or leave them out |
| `'boolean'`, `'integer'`, `'float'`, `'decimal:2'` | `bool`, `int64`, `float64`, `numeric.Decimal` |
| `'datetime'`, `'date'` | `time.Time`, `date.Date` |
| `'array'`, `'json'`, a custom cast class | `db.JSON[T]`, or a type with `driver.Valuer` and `sql.Scanner` |
| `'encrypted'` | `crypt.Encrypted[T]` |
| a nullable column | a pointer field such as `*string` or `*time.Time` |
| `$hidden` | `json:"-"` |
| `$appends`, accessors, `$visible`, API resources | a response struct returned with `web.JSON` |
| mutators (`Attribute::set`) | a `Creating` or `Updating` hook (`data-observers-to-hooks`) |
| `->format('Y-m-d')` | `.Format(time.DateOnly)`; Go layouts are written as the date `2006-01-02` |

- **A method is never serialized**: `json.Marshal` reads fields, not methods, so a ported accessor vanishes from the JSON with no error. "When an endpoint needs a different JSON shape than your model, define a dedicated response struct and return it with `web.JSON`". Embedding the model keeps every field
- **The excerpt matches `Str::limit` for most titles**: both trim the characters in PHP `rtrim`'s default set (space, tab, newline, carriage return, NUL, vertical tab) at the cut before adding `...`. `Str::limit` measures display width, where this method counts characters, so titles with wide characters (such as CJK) still give a different excerpt
- **Column names come from field names in snake case**: the docs' own example is that "`GitHubToken` is `git_hub_token`". Go initialisms (`ID`, `URL`, `GitHub`) often differ from the PHP column. Tag the field with the column the PHP app created
- **NULL needs a pointer**: `table.Timestamps()` in both frameworks makes nullable columns, and PHP rows written with `DB::table()->insert()` or `$timestamps = false` may hold NULL. A `time.Time` field cannot read them; use `*time.Time` for any column that is NULL in the existing data
- **The user type implements interfaces, not field names**: "Authentication no longer reads your user type's `ID`, `Password`, `RememberToken`, `Email`, and `EmailVerifiedAt` fields by name." A new app's `models.User` already has the three `auth.Authenticatable` methods; a user type written during the port needs them too. "Keep the value receivers. A pointer receiver doesn't satisfy the interface." The methods do not rename columns: the built-in user provider, `auth.ModelUsers`, still finds a login by `email` (its `Username` field names another column) and writes the `password`, `remember_token` and `email_verified_at` columns, per its source comments
- **Dates are `time.Time`**: "A layout is the date January 2, 2006 at 3:04:05 PM, written the way you'd like your date to look". A Carbon format string is not an error in Go: it is printed as literal text. "Laravel has no application-wide timezone setting": store UTC and convert with `In`. For `now()` and the test clock, see `app-console-logging-time`
- **Default table names follow English plurals, as in PHP**: since v0.6.0, "Laravel has new rules for forming English plurals and singulars", so `Feedback` reads `feedback` and `Medium` reads `media`, where v0.5 read `feedbacks` and `mediums`. Check each model's table against the PHP database anyway, and add `TableName` where it differs
- **Decimals are compared with methods**: "`numeric.Decimal` no longer supports `==`", so `order.Total == refund.Total`, or `==` on a struct with a `Decimal` field, does not compile; PHP's `bccomp` or `==` on two `decimal:2` strings becomes `order.Total.Equal(refund.Total)` or `Cmp`
- **No equivalent**: accessors, mutators, `$appends`, `$visible`, `makeHidden()`, `$with`, `$touches`, `$connection` on the model, `$perPage`, and dirty tracking (`isDirty`, `getOriginal`)
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): the Incorrect handler's JSON had no `excerpt` path; the Correct one had `excerpt` = `"A long pos..."` and still had `title`, `Excerpt()` of `"Ten chars here"` was `"Ten chars..."`, and a no-break space at the cut was kept. `model.Create` with an untagged `GitHubID` failed with `column "git_hub_id" of relation "social_accounts" does not exist`; with `db:"github_id"` the row was stored. A row inserted without timestamps failed `model.Find` into `CreatedAt time.Time` with `unsupported Scan, storing driver.Value type <nil> into type *time.Time`, and loaded with `*time.Time` as `nil`. `Format("Y-m-d")` returned `"Y-m-d"`; `Format(time.DateOnly)` returned `"2029-06-01"`. A user type whose `Auth*` methods have pointer receivers, passed to `auth.Session`, stopped the build with `User does not satisfy auth.Authenticatable (method AuthIdentifier has pointer receiver)`. `str.Plural` gave `feedback`, `media`, `travel` and `people` for `feedback`, `medium`, `travel` and `person`. `==` on two structs with a `numeric.Decimal` field failed `go vet` with `invalid operation` and `cannot be compared`, and `Equal` compiled

## Incorrect

```go
package incorrect

import (
	"strings"
	"time"

	"go.laravel.com/model"
	"go.laravel.com/web"
)

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`
}

// ❌ The getExcerptAttribute accessor ported as a method: json.Marshal never calls it
func (p Post) Excerpt() string {
	runes := []rune(p.Title)
	if len(runes) <= 10 {
		return p.Title
	}

	return strings.TrimRight(string(runes[:10]), " \t\n\r\x00\x0B") + "..." // PHP rtrim's default set
}

func Show(r *web.Request) *web.Response {
	post, err := model.Query[Post]().WhereEq("published", true).FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(post) // ❌ no "excerpt" key, so the page that read it shows nothing
}

type SocialAccount struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id"`
	GitHubID  int64     `json:"github_id"` // ❌ the column name is git_hub_id, not github_id
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
```

## Correct

```go
package correct

import (
	"strings"
	"time"

	"go.laravel.com/model"
	"go.laravel.com/web"
)

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`
}

func (p Post) Excerpt() string {
	runes := []rune(p.Title)
	if len(runes) <= 10 {
		return p.Title
	}

	return strings.TrimRight(string(runes[:10]), " \t\n\r\x00\x0B") + "..." // PHP rtrim's default set
}

// ✅ The response struct carries what $appends added; the embedded Post keeps every field
type PostResponse struct {
	Post
	Excerpt string `json:"excerpt"`
}

func Show(r *web.Request) *web.Response {
	post, err := model.Query[Post]().WhereEq("published", true).FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostResponse{Post: post, Excerpt: post.Excerpt()})
}

type SocialAccount struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id"`
	GitHubID  int64     `json:"github_id" db:"github_id"` // ✅ the column the PHP app created
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
```

Reference: `<docs>/models.md` (Table and column names, Defining fields, Timestamps, Serializing models) · `<docs>/time.md` (Formatting dates, Timezones, Storing dates) · `<docs>/authentication.md` (Your user type) · `<docs>/upgrade.md` (Some table names and route parameters have changed, Decimals can't be compared with `==`) · Internal: `data-fillable-and-defaults`, `data-observers-to-hooks`, `app-console-logging-time`
