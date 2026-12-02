# Laravel OWASP Security

OWASP Top 10 security audit and secure coding guidelines for Laravel 13 + React/Inertia.js applications.

## Overview

This skill provides:
- Full OWASP Top 10:2025 security audit checklist mapped to Laravel 13 patterns
- 12 rule files with incorrect vs. correct examples, including 4 on the audit method
- 6 React/Inertia.js-specific security checks (R1–R6)
- Auto-detection of React + Inertia.js stack
- Two modes: guidance (default) and audit (on request)
- Audit findings that pass a gate (actor, input, control, boundary, result), proved with a Pest test, reported as Confirmed (with severity), Needs validation (no severity) or Hardening; checklist gaps are leads, not findings
- Audit mode was piloted blind on a Laravel 13 + Inertia 3 test app with known flaws: it found all three planted vulnerabilities and classified the four decoys (hardening, needs validation, safe route) correctly
- Secure coding reference with incorrect vs. correct PHP/TSX examples

## Categories

### OWASP Top 10:2025 Checklist (A01–A10)
1. Broken Access Control — incl. CSRF, SSRF, open redirect (A01:2025) — CRITICAL
2. Security Misconfiguration — incl. cookie flags (A02:2025) — HIGH
3. Software Supply Chain Failures (A03:2025) — MEDIUM
4. Cryptographic Failures (A04:2025) — CRITICAL
5. Injection — SQL, command, XSS (A05:2025) — CRITICAL
6. Insecure Design (A06:2025) — HIGH
7. Authentication Failures + Session (A07:2025) — HIGH
8. Software or Data Integrity Failures — Mass Assignment, Deserialization, SRI (A08:2025) — HIGH
9. Security Logging and Alerting Failures (A09:2025) — MEDIUM
10. Mishandling of Exceptional Conditions (A10:2025) — HIGH

### Additional Checks
- File Uploads
- Security Headers

### Audit Method
- Candidate gate: report boundary failures, not checklist gaps
- Verdicts and calibrated severity
- Controls outside the repository (production `.env`, proxy, CDN) are not guessed
- Prove with a Pest test, disprove first, fix at the decision point

### React + Inertia.js Checks (R1–R6)
- R1. XSS in React Components
- R2. Inertia.js Data Exposure (Critical)
- R3. CSRF in Inertia.js
- R4. Authentication State in React
- R5. Sensitive Data in Browser
- R6. Dependency Security

## Usage

**Run a security audit:**
- "Run OWASP audit on my Laravel app"
- "Security review of app/Http/Controllers"
- "Check my codebase for OWASP vulnerabilities"

**Use as a secure coding reference:**
- "How do I safely handle file uploads in Laravel?"
- "How do I prevent XSS in React with Inertia?"
- "What is the correct way to pass data from Laravel to Inertia?"

## References

- [OWASP Top 10:2025](https://top10.owasp.org/2025/)
- [OWASP Laravel Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Laravel_Cheat_Sheet.html)
- [Laravel 13 Security Documentation](https://laravel.com/docs/13.x/authentication)
- [Inertia.js Documentation](https://inertiajs.com)
- [DOMPurify](https://github.com/cure53/DOMPurify)

---

**Version**: 1.2.2 | **Last Updated**: December 2026
