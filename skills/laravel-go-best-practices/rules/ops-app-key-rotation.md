---
title: Rotate APP_KEY with APP_PREVIOUS_KEYS, Never by Replacing It
impact: MEDIUM
impactDescription: Prevents logging every user out, breaking sent links, and leaving encrypted columns unreadable when the key changes
tags: laravel-go, encryption, app-key, key-rotation, sessions, signed-urls
---

## Rotate APP_KEY with APP_PREVIOUS_KEYS, Never by Replacing It

**Impact: MEDIUM (Prevents logging every user out, breaking sent links, and leaving encrypted columns unreadable when the key changes)**

## Why It Matters

- **Everything encrypted depends on the key**: "If you change your application's key, every encrypted cookie becomes unreadable, including the session cookie, so all your users are logged out. Anything else you encrypted with the old key can't be decrypted either". That includes `crypt.Encrypted` columns, and signed URLs and password reset links already sent
- **Keep the old key as a previous key**: "list your old keys in `APP_PREVIOUS_KEYS` ... Laravel always encrypts with the current key. To decrypt, it tries the current key first, then each previous key, so your users stay logged in, and the signed URLs and password reset links you've already sent keep working"
- **Columns stay on the old key until rewritten**: "The values in your database stay encrypted with the old key until something writes them again, so keep the old key in `APP_PREVIOUS_KEYS` until you've moved those rows to the new key"
- **The cipher is not rotatable this way**: "Changing the cipher later makes everything you've encrypted unreadable", even with previous keys
- **Tested on go.laravel.com v0.5.0**: a value encrypted with key A failed to decrypt with only key B ("the MAC is invalid") and decrypted with key B and `APP_PREVIOUS_KEYS` set to A

## Incorrect

```shell
# ❌ The old key is gone: every session, sent link and encrypted column stops working
laravel key:generate --force
```

## Correct

```shell
# ✅ 1. Copy the current APP_KEY into APP_PREVIOUS_KEYS, then generate the new key
#       (key:generate writes .env; where APP_KEY comes from the server's environment or a
#       secret store, set both values there and restart every process)
#       APP_PREVIOUS_KEYS=base64:<the old key>
laravel key:generate --force
# ✅ 2. Re-encrypt the encrypted columns; remove the old key once no row needs it, the links
#       signed with it have expired, and no queued email encrypted with it is still waiting
#       (one that no longer decrypts fails for good). Links from urls.SignedRoute never expire:
#       keep the old key as long as those links must work, or accept that they stop; prefer
#       urls.TemporarySignedRoute for links you email from now on
```

## Why

- **Users stay logged in and links keep working** through the rotation
- **A leaked key is different**: "Anyone who has it can read your encrypted values, forge your cookies, and create signed URLs that your application trusts", and a key in `APP_PREVIOUS_KEYS` is still trusted. Replace it without listing it as a previous key (users are logged out and sent links stop working), and give the old key only to a one-off re-encryption run of the encrypted columns

Reference: `<docs>/encryption.md` (Configuration, Rotating your encryption key, Re-encrypting columns with a new key)
