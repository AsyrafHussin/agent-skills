---
title: Declare Small Interfaces Where They Are Used
impact: HIGH
impactDescription: Avoids Laravel-style contracts that force every fake to implement methods the code never calls
tags: go, php, laravel, interfaces, contracts, implements, testing
---

## Declare Small Interfaces Where They Are Used

**Impact: HIGH (Avoids Laravel-style contracts that force every fake to implement methods the code never calls)**

## In PHP

```php
<?php

interface Notifier
{
    public function send(string $to, string $message): bool;
}

class MailGateway implements Notifier
{
    public function send(string $to, string $message): bool
    {
        return true;
    }
}

class SmsGateway // the same method, but no "implements Notifier"
{
    public function send(string $to, string $message): bool
    {
        return true;
    }
}

function notify(Notifier $notifier): bool
{
    return $notifier->send('aisyah@example.com', 'Welcome');
}

assert(notify(new MailGateway()) === true);
assert(!(new SmsGateway() instanceof Notifier));

try {
    notify(new SmsGateway());
} catch (TypeError $e) {
    $caught = $e;
}
assert($caught instanceof TypeError);
```

A PHP class satisfies an interface only if it says `implements`. That is why Laravel declares contracts up front, next to the implementation, and binds them in the container.

## What Changes

- **There is no `implements`**: a type satisfies an interface by having its methods. "A variable of interface type can store a value of any type that is in the type set of the interface. Such a type is said to implement the interface." `SmsGateway` above would satisfy a Go `Notifier` as it is
- **So the consumer declares the interface**: the function that needs one method declares a one-method interface next to itself (`userFinder` below). The concrete type does not need to know about it, and a test fake needs only that method
- **Keep interfaces small**: `io.Reader`, `io.Writer`, `fmt.Stringer` and `error` each have one method. "Reader is the interface that wraps the basic Read method." A small interface is easy to satisfy, to fake and to combine
- **Accept interfaces, return concrete types**: a constructor returns `*UserStore`, not an interface, so callers can use every method and declare their own small interface when they need one
- **Check satisfaction at compile time when it matters**: `var _ userFinder = (*UserStore)(nil)` fails to build if a method is renamed
- **Pointer receivers count**: "The method set of a pointer to a defined type T (where T is neither a pointer nor an interface) is the set of all methods declared with receiver *T or T." A method declared on `*UserStore` is not in the method set of `UserStore`, so `var _ userFinder = UserStore{}` fails with `UserStore does not implement userFinder (method Find has pointer receiver)`
- **No container binding is needed**: pass the concrete value to the constructor or function that needs it (`laravel-go-best-practices`)

| PHP | Go |
|---|---|
| `class Mailer implements Notifier` | Nothing: `Mailer` has the method |
| A contract in `app/Contracts`, many methods | A one- or two-method interface in the package that uses it |
| `$this->app->bind(Contract::class, Impl::class)` | Pass the value: `NewService(store)` |
| `instanceof Notifier` | `n, ok := v.(Notifier)` |

- **Tested with Go 1.27**: a fake with only `Find` did not implement the incorrect four-method `UserRepository` (`reflect` `Implements` was false); the same fake worked with the correct `WelcomeLine`, giving `Welcome, fake@example.com`; `*UserStore` gave `Welcome, aisyah@example.com`, and `user not found` for a missing id; `go build` on a file with `var _ userFinder = UserStore{}` failed with `cannot use UserStore{} (value of struct type UserStore) as userFinder value in variable declaration: UserStore does not implement userFinder (method Find has pointer receiver)`

## Incorrect

```go
package incorrect

import "errors"

type User struct {
	ID    int
	Email string
}

// ❌ A Laravel-style contract: one big interface next to the implementation
type UserRepository interface {
	Find(id int) (User, error)
	Create(u User) int
	Delete(id int)
	All() []User
}

type memoryUsers struct {
	users map[int]User
}

// ❌ The constructor returns the interface, hiding the concrete type
func NewUserRepository() UserRepository {
	return &memoryUsers{users: map[int]User{}}
}

func (m *memoryUsers) Find(id int) (User, error) {
	u, ok := m.users[id]
	if !ok {
		return User{}, errors.New("user not found")
	}
	return u, nil
}

func (m *memoryUsers) Create(u User) int {
	u.ID = len(m.users) + 1
	m.users[u.ID] = u
	return u.ID
}

func (m *memoryUsers) Delete(id int) { delete(m.users, id) }

func (m *memoryUsers) All() []User {
	var all []User
	for _, u := range m.users {
		all = append(all, u)
	}
	return all
}

// ❌ Needs only Find, but every fake passed in must implement all four methods
func WelcomeLine(users UserRepository, id int) (string, error) {
	u, err := users.Find(id)
	if err != nil {
		return "", err
	}
	return "Welcome, " + u.Email, nil
}
```

## Correct

```go
package correct

import "errors"

type User struct {
	ID    int
	Email string
}

// ✅ The concrete type is exported, and the constructor returns it
type UserStore struct {
	users map[int]User
}

func NewUserStore() *UserStore {
	return &UserStore{users: map[int]User{}}
}

func (s *UserStore) Find(id int) (User, error) {
	u, ok := s.users[id]
	if !ok {
		return User{}, errors.New("user not found")
	}
	return u, nil
}

func (s *UserStore) Create(u User) int {
	u.ID = len(s.users) + 1
	s.users[u.ID] = u
	return u.ID
}

// ✅ The consumer declares the one method it needs; *UserStore satisfies it without saying so
type userFinder interface {
	Find(id int) (User, error)
}

// ✅ Optional compile-time check that *UserStore still satisfies userFinder
var _ userFinder = (*UserStore)(nil)

func WelcomeLine(users userFinder, id int) (string, error) {
	u, err := users.Find(id)
	if err != nil {
		return "", err
	}
	return "Welcome, " + u.Email, nil
}
```

Reference: The Go Specification (Interface types, Method sets, Implementing an interface) · package `io` · package `fmt` · Internal: `iface-embedding-not-inheritance`, `iface-magic-methods-to-interfaces`, `laravel-go-best-practices`
