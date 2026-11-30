---
title: End-of-Life Runtime Versions
impact: CRITICAL
impactDescription: "EOL runtimes stop receiving security patches"
tags: runtime, eol, security
---

## End-of-Life Runtime Versions

**Impact: CRITICAL (EOL runtimes stop receiving security patches)**

Once a language runtime hits EOL, no more CVE fixes ship — the next disclosed vulnerability is unpatched and forever yours. EOL deadlines are public, hard, and immovable; treating them as "we'll deal with it later" is treating a deadline as optional.

## How to Detect

```bash
# Check installed versions
node --version
php --version

# Check declared versions
cat .nvmrc .node-version 2>/dev/null
grep -E '"engines"|"node":' package.json
grep -E '"php"' composer.json

# Server-side check (Forge / Vapor / shared hosting)
ssh user@server 'php -v && node -v'

# Check against EOL dates
# - https://endoflife.date/nodejs
# - https://endoflife.date/php
# - https://www.php.net/supported-versions.php
```

| Runtime | EOL Pattern |
|---|---|
| Node.js | Up to Node 26: a new major every 6 months, even majors become LTS. From Node 27: one major a year, every major becomes LTS. LTS lasts 30 months |
| PHP | 2 years active + 2 years security (since 2024). PHP has no LTS releases |

Threshold: **flag any version < 6 months from EOL** as P1, **EOL today** as P0.

## Incorrect

```json
// ❌ package.json declares EOL Node
{
  "engines": { "node": "14.x" }
}
```

```json
// ❌ composer.json requires EOL PHP
{
  "require": { "php": "^7.4" }     // PHP 7.4 EOL: 2022-11-28
}
```

```
// ❌ .nvmrc still pins to Node 14
14.21.3
```

**Problems:**
- Any disclosed CVE in Node 14 / PHP 7.4 stays exploitable indefinitely
- Modern dependencies start dropping support — package upgrades become impossible
- Forge / Vapor / shared-hosting providers eventually remove EOL versions entirely → forced emergency migration

## Correct

```json
// ✅ package.json — Node 24 (Maintenance LTS) or 26 (Active LTS)
{
  "engines": { "node": "^24 || ^26" }
}
```

```json
// ✅ composer.json — PHP 8.3 (security fixes until 2027-12-31; PHP has no LTS, and 8.2 ends 2026-12-31)
{
  "require": { "php": "^8.3" }
}
```

```
// ✅ .nvmrc
26
```

Automate the watch:

```yaml
# CI step
- name: Check runtime EOL
  run: |
    NODE_MAJOR=$(node --version | sed 's/v\([0-9]*\).*/\1/')
    LAST_EOL_NODE=20    # newest major past EOL (Node 20 ended 2026-04-30); raise it when the next one ends
    test "$NODE_MAJOR" -gt "$LAST_EOL_NODE" || { echo "Node $NODE_MAJOR is EOL"; exit 1; }
    # Odd majors up to 25 were never LTS and are EOL; from Node 27 every major becomes LTS
    # Node 22 still passes, but its EOL is 2027-04-30: under 6 months away, so log it as P1
    if [ "$NODE_MAJOR" -lt 27 ] && [ $((NODE_MAJOR % 2)) -eq 1 ]; then echo "Node $NODE_MAJOR is not an LTS line"; exit 1; fi
```

**Benefits:**
- Security patches keep arriving for free
- Modern dep ecosystem stays compatible
- No emergency "runtime EOL was last week" migration

## Remediation Strategy

- **Effort:**
  - **S** — minor runtime bump within supported major
  - **M** — major bump (Node 22 → 24, PHP 8.3 → 8.4)
  - **L** — multiple majors at once (Node 18 → 24) — break into steps
- **When to pay down:**
  - **6 months before EOL:** start the upgrade
  - **3 months before EOL:** be done
  - Schedule a calendar reminder when you upgrade — the next deadline is already on the clock

Reference: [endoflife.date](https://endoflife.date/) · [Node Release Schedule](https://nodejs.org/en/about/previous-releases) · [PHP Supported Versions](https://www.php.net/supported-versions.php)
