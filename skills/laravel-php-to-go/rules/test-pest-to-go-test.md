---
title: Port Pest Tests to go test, and Keep the Client ActingAs Returns
impact: HIGH
impactDescription: Prevents ported tests that send every request as a guest and pass whatever the page shows a logged-in user
tags: laravel-go, laravel-php, porting, testing, pest, phpunit, laraveltest, actingas, fakes
---

## Port Pest Tests to go test, and Keep the Client ActingAs Returns

**Impact: HIGH (Prevents ported tests that send every request as a guest and pass whatever the page shows a logged-in user)**

## In Laravel PHP

```php
uses(RefreshDatabase::class);

test('the account page hides other users', function () {
    $user = User::factory()->create();
    $other = User::factory()->create();

    $this->actingAs($user);

    $this->get('/account')
        ->assertOk()
        ->assertSee($user->email)
        ->assertDontSee($other->email);
});
```

## What Changes

| Pest / PHPUnit | Go (`laraveltest`) |
|---|---|
| `uses(RefreshDatabase::class)` | `laraveltest.RefreshDatabase`, already in the app's `tests.New` |
| `test('...', fn)`, `it('...')` | `func TestX(t *testing.T)` in `tests/feature/*_test.go`, package `feature_test` |
| `$this->get('/')->assertOk()` | `client.Get("/").AssertOK()` |
| `$this->get(route('posts.show', $post))` | `client.GetRoute("posts.show", &post)` |
| `assertSeeText`, `assertDontSeeText`, `assertSeeTextInOrder` | `AssertSeeText`, `AssertDontSeeText`, `AssertSeeTextInOrder` |
| `$this->actingAs($user)` | `client.ActingAs(&user)`, which returns a new client |
| `User::factory()->create()` | `client.Create(factories.User)` |
| `assertDatabaseHas('posts', [...])` | `client.AssertDatabaseHas("posts", db.Values{...})` |
| `Post::find($id)`, `$post->refresh()` in a test | `client.Find[models.Post](id)`, `client.Refresh(&post)` |
| `Queue::fake()`, `Mail::fake()`, `Event::fake()`, `Http::fake()`, `Notification::fake()` | `queuetest.New(client)`, `mailtest.New(client)`, `eventtest.New(client)`, `httpclienttest.New(client)`, `notificationtest.New(client)` |
| `Storage::fake('public')` | `tests.New(t, laraveltest.FakeDisk("public"))` |
| `$this->travel(3)->days()` | `client.Travel(72 * time.Hour)` |
| `$this->artisan('x')->assertSuccessful()` | `client.Command("x").AssertSuccessful()` |
| `config([...])` in a test, `phpunit.xml` env | `tests.New(t, laraveltest.Env(map[string]string{...}))`; `tests/tests.go` and `.env.testing` for every test |
| `$this->instance(Foo::class, $mock)` | set a field on `services.From(client.Context())` |
| `php artisan test --parallel` | `t.Parallel()`; `go test ./...` runs packages at once |
| Mockery | none; a fake type behind an interface field, or an `httptest.Server` |

- **`ActingAs` returns a copy**: "To send a request as a user, create one with a factory and pass it to `ActingAs`, which returns a client whose requests are that user's" Pest's `$this->actingAs($user);` changes the test case for the rest of the test; `client.ActingAs(&user)` on a line of its own changes nothing, and `go vet` does not flag the unused result. Keep the returned client (`member := client.ActingAs(&user)`) and send every request through it
- **A guest request passes checks for absence**: `AssertDontSee` and other checks that something is missing are where the dropped `ActingAs` hides, because a guest's login redirect or `401` shows nothing either. Assert something only the user can see (`AssertOK().AssertSee(user.Email)`) in the same chain
- **Assertions don't stop the test**: "When an assertion fails, it reports the failure on the test, with what it expected and the response it got, and the test carries on." Return or call `t.FailNow()` yourself when later lines depend on an earlier result
- **Each `tests.New` is a new app**: "Each call to `tests.New` builds a new application that has its own services, clock, sessions, and configuration, so one test can't change what another sees"
- **One fake of each kind**: "An application holds one fake of each kind, so a second call to the same package's `New` for one client fails the test. Keep the fake that the first call returned"
- **Port the test before the feature** (`port-plan`): a ported Pest test that passes against the Go app is the check that the feature is done
- **Tested on go.laravel.com v0.5.0**: both test files below run in the lab under `go test ./...`. On `/account` behind `auth.Authenticate`, the Incorrect test passed, and a lab test sending the same statement form asserted that its request got `401` (the lab app has no `login` route, so guests get `401` instead of a redirect). The same statement form against a route that listed every user's email passed `AssertDontSee(other.Email)` with status `401`, while the kept client got `200` and saw the other user's email, so the Correct form catches that leak. The Correct test passed, which asserts `200`, the user's own email and not the other user's. `client.GetRoute` with a post visited its named route, `AssertSeeText("Fish & chips")` matched a body holding `Fish &amp; chips`, and `client.Refresh` read a vote that a request had added to a post loaded with `client.Find`. The fakes, factory and time rows rest on the docs; no lab test ran them for this rule

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

func TestAccountPageHidesOtherUsers(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	other := client.Create(factories.User)

	// ❌ $this->actingAs($user); ported as a statement: ActingAs returns a new client and
	// leaves client a guest, so this passes whatever /account shows a logged-in user
	client.ActingAs(&user)
	client.Get("/account").AssertDontSee(other.Email)
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

func TestAccountPageHidesOtherUsers(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	other := client.Create(factories.User)

	// ✅ Keep the client ActingAs returns, and send the requests through it
	member := client.ActingAs(&user)
	member.Get("/account").AssertOK().AssertSee(user.Email).AssertDontSee(other.Email)
}
```

`/account` is a route in `routes/web.go` behind `auth.Authenticate` that shows the logged-in user's name and email. Every client made from `client` shares its cookies; for a second visitor, use `client.NewBrowser()`.

Reference: `<docs>/testing.md` (Writing tests, Configuring your tests, Named routes, Acting as a user, Content assertions, Testing the database, Fakes, Replacing dependencies, Time travel) · `<docs>/authentication.md` (Protecting routes, Redirecting guests) · `<docs>/factories.md` · Internal: `port-plan`, `app-config-env-services`, `app-console-logging-time`, `auth-login-and-guards`
