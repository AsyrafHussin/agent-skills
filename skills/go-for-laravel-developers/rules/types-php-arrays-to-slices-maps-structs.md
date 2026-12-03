---
title: Split PHP Arrays into Slices, Maps and Structs
impact: CRITICAL
impactDescription: Avoids map[string]any records, type assertion panics and JSON numbers read as the wrong type
tags: go, php, laravel, arrays, slices, maps, structs, json
---

## Split PHP Arrays into Slices, Maps and Structs

**Impact: CRITICAL (Avoids map[string]any records, type assertion panics and JSON numbers read as the wrong type)**

## In PHP

```php
<?php
$roles = ['admin', 'editor'];                 // a list
$prices = ['apple' => 120, 'pear' => 90];     // a lookup table
$user = json_decode('{"name":"Ana","age":30}', true); // a record

assert(array_is_list($roles) && !array_is_list($prices));
assert($user['age'] === 30);                  // JSON 30 decodes as an int
assert(json_encode(['roles' => []]) === '{"roles":[]}');
```

One PHP array type serves as a list, a lookup table and a record, and `json_decode(..., true)` keeps integers as `int`.

## What Changes

| PHP array used as | Go type |
|---|---|
| A list: `['admin', 'editor']` | A slice: `[]string{"admin", "editor"}` |
| A lookup table: `['apple' => 120]` | A map: `map[string]int{"apple": 120}` |
| A record: `['name' => 'Ana', 'age' => 30]` | A struct: `User{Name: "Ana", Age: 30}` |
| A list of records | A slice of structs: `[]User` |

- **Records are structs**: fields are checked by the compiler, typos do not compile, and `encoding/json` fills them by the `json:"..."` tags
- **`map[string]any` gives up the type checks**: each read needs a type assertion, and a wrong one panics. To decode into an interface value, `encoding/json` stores "float64, for JSON numbers", so `user["age"].(int)` panics with `interface conversion: interface {} is float64, not int`
- **A struct reports wrong input as an error**: `{"age":"30"}` into `Age int` returns `json: cannot unmarshal string into Go struct field User.age of type int`
- **A nil slice encodes as `null`**: `Roles []string` left nil gives `"roles":null`, where PHP gives `[]`. Set `Roles: []string{}` when the client expects an array
- **Maps are unordered and lists are slices**: do not use a map with keys `0, 1, 2` as a list (`types-maps-are-unordered`)
- **Tested with Go 1.27**: decoding `{"age":30}` into `map[string]any` stores a `float64`; the Incorrect `Age` panics with the message above; the Correct `Age` returns `30`, and the string error above for `"30"`; `User{Name: "Ana", Age: 30, Roles: []string{"admin"}}` encodes as `{"name":"Ana","age":30,"roles":["admin"]}`; a nil `Roles` encodes as `null` and an empty one as `[]`

## Incorrect

```go
package incorrect

import "encoding/json"

// ❌ PHP habit: json_decode($body, true) and read keys from the array
func Age(body []byte) (int, error) {
	var user map[string]any
	if err := json.Unmarshal(body, &user); err != nil {
		return 0, err
	}
	return user["age"].(int), nil
}
```

## Correct

```go
package correct

import "encoding/json"

// ✅ A record is a struct; a list is a slice; only a lookup table is a map
type User struct {
	Name  string   `json:"name"`
	Age   int      `json:"age"`
	Roles []string `json:"roles"`
}

func Age(body []byte) (int, error) {
	var user User
	if err := json.Unmarshal(body, &user); err != nil {
		return 0, err
	}
	return user.Age, nil
}
```

Reference: The Go Specification (Slice types, Map types) · package `encoding/json` · Internal: `types-maps-are-unordered`, `types-nil-and-zero-values`, `coll-collection-to-loops-and-slices`
