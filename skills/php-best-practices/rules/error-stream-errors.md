---
title: Stream Errors as Exceptions
impact: HIGH
impactDescription: Replaces @-suppressed file and network calls with catchable, typed errors
tags: error-handling, streams, exceptions, files, php86
phpVersion: "8.6+"
---

# Stream Errors as Exceptions

Ask a stream for exceptions with the `error_mode` context option (PHP 8.6+) instead of silencing `fopen()`, `file_get_contents()` and friends with `@` and checking for `false`.

## Bad Example

```php
<?php

declare(strict_types=1);

// @ hides the reason; false says only that something failed
$json = @file_get_contents($url);
if ($json === false) {
    throw new RuntimeException('Could not load the feed'); // why? no idea
}

// error_get_last() is global state and easy to read at the wrong time
$handle = @fopen($path, 'r');
if ($handle === false) {
    $error = error_get_last();
    throw new RuntimeException($error['message'] ?? 'Unknown error');
}
```

## Good Example

```php
<?php

declare(strict_types=1);

$context = stream_context_create([
    'stream' => ['error_mode' => StreamErrorMode::Exception],
]);

try {
    $handle = fopen($path, 'r', false, $context);
} catch (StreamException $e) {
    foreach ($e->getErrors() as $error) {
        // StreamError: code (StreamErrorCode enum), message, wrapperName, severity
        $logger->warning($error->message, ['code' => $error->code->name, 'wrapper' => $error->wrapperName]);
    }

    throw new FeedUnavailable($path, previous: $e);
}
```

## Important

- Modes are `StreamErrorMode::Error` (the old warnings), `Exception` and `Silent`. `Silent` is the `@` of this API: use it only where failure is expected and handled, and read `stream_last_errors()`.
- `StreamErrorCode` is an enum (for example `OpenFailed`), so code can branch on the kind of failure instead of parsing the message.
- One operation can report several errors; `getErrors()` returns all of them as `StreamError` objects.
- The options (`error_mode`, `error_store`, `error_handler`) go on a context you pass to the call. They cannot be set on the default context: `stream_context_set_default()` throws `ValueError`.
- Before 8.6, keep the `false` check but convert warnings into exceptions with a scoped `set_error_handler()` rather than `@`.

## Why

- **No suppression**: The reason for the failure is kept (see `error-never-suppress`)
- **Typed**: Catch `StreamException`, branch on `StreamErrorCode`
- **Local**: Set per context, so one call can throw without changing global error handling

Reference: [PHP 8.6 release](https://www.php.net/releases/8.6/en.php) | [RFC: Stream errors](https://wiki.php.net/rfc/stream_errors) | [Stream error handling (manual)](https://www.php.net/manual/en/stream.errors.handling.php)
