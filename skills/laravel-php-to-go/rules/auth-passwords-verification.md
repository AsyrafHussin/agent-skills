---
title: Change Passwords With auth.UpdatePassword, and Check Which Hashes Carry Over
impact: HIGH
impactDescription: Stops a password change that logs the user out of the device they are using, Argon2 users locked out after the switch, and reset or verification flows that never start
tags: laravel-go, laravel-php, porting, passwords, hashing, password-reset, email-verification
---

## Change Passwords With auth.UpdatePassword, and Check Which Hashes Carry Over

**Impact: HIGH (Stops a password change that logs the user out of the device they are using, Argon2 users locked out after the switch, and reset or verification flows that never start)**

## In Laravel PHP

```php
// Breeze's PasswordController
public function update(Request $request): RedirectResponse
{
    $validated = $request->validateWithBag('updatePassword', [
        'current_password' => ['required', 'current_password'],
        'password' => ['required', Password::defaults(), 'confirmed'],
    ]);

    $request->user()->update(['password' => Hash::make($validated['password'])]);

    return back();
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Hash::make`, `Hash::check`, `Hash::needsRehash` | `hash.Make(ctx, password)`, `hash.Check(password, hashed)`, `hash.NeedsRehash(ctx, hashed)` |
| `BCRYPT_ROUNDS` | `BCRYPT_ROUNDS` |
| `Password::defaults(fn () => Password::min(8)->mixedCase())` in a service provider | `Password: rule.Password.Min(8).MixedCase()` on `laravel.Options` |
| `Password::defaults()`, `confirmed` on a field | `rule.Password, hash.Password, rule.Confirmed` |
| `->letters()`, `->mixedCase()`, `->numbers()`, `->symbols()`, `->max()` | `Letters()`, `MixedCase()`, `Numbers()`, `Symbols()`, `Max(n)` |
| `->uncompromised()` | no equivalent: the port loses the check unless you write a rule of your own |
| `current_password` rule | `auth.CurrentPassword` (not throttled, as in Breeze's password form) |
| `$user->update(['password' => Hash::make(...)])` | `auth.UpdatePassword(r, form.Password)` |
| `Auth::logoutOtherDevices($password)` | `auth.LogoutOtherDevices(r, password)`, which checks the password and keeps the current session signed in |
| The `password.confirm` middleware | `auth.RequirePassword{}` (`auth-two-factor-and-confirmation`) |
| `Password::sendResetLink(...)` | `auth.SendResetLink[models.User](r, email)`; `models.User` needs a `MailAddress` method |
| `Password::reset(...)` | `auth.ResetPassword[models.User](r, email, token, password)`; a user provider written from scratch needs `FindByEmail` |
| The `password.reset` route with `{token}` | the same name and parameter |
| `User implements MustVerifyEmail` | `HasVerifiedEmail` and `EmailForVerification` methods on `models.User` (`auth.MustVerifyEmail`) |
| The `Registered` event sending the first link | call `auth.SendVerificationLink(r, &user)` after sign-up and return its error; `models.User` needs a `MailAddress` method |
| `PasswordReset`, `Verified` events | `auth.PasswordReset[models.User]`, `auth.EmailVerified[models.User]`, listened for in `listeners.All` |
| `verification.notice`, `verification.verify` | the same names; the verify handler calls `auth.VerifyEmail[models.User](r)` |
| `throttle:6,1` on the verify and resend routes | `middleware.ThrottlePerMinute(6).WithBucket("verification-verify")`, and a separate `WithBucket("verification-resend")` |
| `verified` middleware | `auth.RequireVerifiedEmail{}` after `auth.Authenticate{}` |
| `$user->hasVerifiedEmail()` | `user.HasVerifiedEmail()` |

- **Bcrypt hashes keep working, Argon2 hashes do not**: the `hash` package comment says `Make` produces `$2y$` bcrypt hashes and `Check` verifies `$2y$`, `$2a$` and `$2b$` hashes, which is what Laravel PHP stores with its default `bcrypt` driver. `auth.Attempt` rehashes a bcrypt password on login when its cost differs from `BCRYPT_ROUNDS`. If the PHP app used the `argon` or `argon2id` driver, `Check` returns false for those hashes, so those users cannot log in until they reset their password; check `config/hashing.php` and the stored prefixes before the switch
- **Port the password policy, not the number 8**: `rule.Password` is `Password::defaults()`: it requires 8 characters unless `laravel.Options.Password` sets the app's own rules. Copy what the PHP app passed to `Password::defaults(...)` there. `rule.Password` has no `Uncompromised` method, so if the PHP policy called `->uncompromised()`, the port stops rejecting leaked passwords unless you add your own rule for it
- **`LogoutOtherDevices` does not count wrong passwords**: like `auth.CurrentPassword` and `auth.ConfirmPassword`, it checks the password without the login limit, so put `middleware.ThrottlePerMinute` on its route. Like a password change, it leaves personal access tokens working
- **A password change logs out other devices**: changing a password logs the user out of every other session and remember-me cookie, including one an attacker is using, and this happens whenever the stored hash changes, even from a command. Writing the hash with `model.Update` logs out the current device too, because only `auth.UpdatePassword` gives the current session the new fingerprint
- **`hash.Password` is not `rule.Max(72)`**: bcrypt reads 72 bytes, and `hash.Password` counts bytes where `rule.Max` counts characters
- **Reset tokens live in the cache**: "Laravel keeps reset tokens in your default cache store." The Go side does not read the PHP `password_reset_tokens` table, so expect reset links the PHP app sent before the switch to stop working (inferred from where the tokens are kept, not tested). When no user has the email, `SendResetLink` sends nothing and returns `nil`
- **Verification goes through methods**: to port verification, implement `auth.MustVerifyEmail` (`HasVerifiedEmail` and `EmailForVerification`) on `models.User`, on top of `auth.Authenticatable`. The starter's `models.User` does not have these methods. `auth.VerifyEmail` accepts only a type with both, so without them the build fails. "`auth.RequireVerifiedEmail` is the exception: it checks for `auth.MustVerifyEmail` when a logged-in user reaches it, and panics if the type lacks it."
- **Links need `MailAddress`**: verification emails go "to the address that your `User` model's `MailAddress` method returns", and reset emails need the same method. The starter's `models.User` lacks it: without `func (u User) MailAddress() mail.Address`, calls to `auth.SendVerificationLink` and `auth.SendResetLink` do not compile. Both queue the email, so a queue worker sends it
- **No `Registered` listener sends the first verification link**: `auth.Registered[models.User]` exists, but "Your registration handler dispatches this event after creating an account", and nothing in the framework listens for it. Call `auth.SendVerificationLink` in the sign-up handler
- **Docs only, not tested**: the reset, verification-link and event mappings above come from the docs; the lab did not send a reset link or verify an email
- **Tested on go.laravel.com v0.7.0**: a user whose row held a `$2y$10$` hash made by PHP's `password_hash` logged in through `auth.Attempt`, and the stored hash became `$2y$04$` (the test's `BCRYPT_ROUNDS=4`). A user whose row held an `$argon2id$` hash of the same password, made by PHP's `password_hash`, got `422` with "These credentials do not match our records." on `email` and stayed a guest. After a password change from one of two logged-in browsers, the Incorrect handler left both with `401` on their next request; with the Correct handler the change answered `204`, the changing browser stayed logged in, and the other got `401`. With the two methods added to `models.User`, a JSON request from an unverified user to a route behind `auth.RequireVerifiedEmail{}` answered `403`, and from a verified user `204`. A user type without the two methods failed `go vet` at an `auth.VerifyEmail` call with `User does not satisfy auth.MustVerifyEmail`; one with them but no `MailAddress` failed at `auth.SendVerificationLink` and at `auth.SendResetLink` with `missing method MailAddress`, and compiled once `MailAddress` was added. From one of two logged-in browsers, 20 wrong passwords to `auth.LogoutOtherDevices` each got `422` and the other browser stayed logged in; the right password answered `204`, the first browser stayed logged in and the other got `401`

## Incorrect

```go
package password

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/hash"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UpdatePassword struct {
	CurrentPassword string `json:"current_password"`
	Password        string `json:"password"`
}

func (f *UpdatePassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.CurrentPassword, rule.Required, auth.CurrentPassword),
		rule.Field(&f.Password, rule.Required, rule.Password, hash.Password, rule.Confirmed),
	)
}

// Update answers PUT /password.
// PHP (Breeze): $request->user()->update(['password' => Hash::make($validated['password'])]);
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePassword]()
	if err != nil {
		return web.Fail(err)
	}

	hashed, err := hash.Make(r, form.Password)
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, models.CurrentUser(r), db.Values{"password": hashed}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package password

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type UpdatePassword struct {
	CurrentPassword string `json:"current_password"`
	Password        string `json:"password"`
}

func (f *UpdatePassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.CurrentPassword, rule.Required, auth.CurrentPassword),
		rule.Field(&f.Password, rule.Required, rule.Password, hash.Password, rule.Confirmed),
	)
}

// Update answers PUT /password.
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePassword]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.UpdatePassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

Reference: `<docs>/validation.md` (Passwords, Current password) · `<docs>/hashing.md` (Hashing passwords, Password length, Verifying that a password matches a hash, Determining if a password needs to be rehashed) · `<docs>/authentication.md` (Finding users yourself, Logging out other devices, Changing a password, Events) · `<docs>/passwords.md` (Preparing your application, Routing, Sending reset links, Resetting the password) · `<docs>/verification.md` (Setting up verification, Sending verification links, Verifying the email, Requiring a verified email) · Internal: `auth-login-and-guards`, `app-cache-storage-http`
