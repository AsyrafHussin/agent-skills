# Testing Best Practices v2.1.0

Unit testing, integration testing, and TDD principles for reliable, maintainable test suites.

Targets Vitest 5.1 (Node 22.12+ or 24), MSW 3, React Testing Library 16 and user-event 14, with Jest equivalents. Updated November 2026.

## Overview

- Test structure (AAA pattern, descriptive names, one assertion per test)
- Test isolation (independent, deterministic, no shared state, fake timers)
- Assertions (specific matchers, meaningful messages, custom matchers, Testing Library queries)
- Test data (factories, builders, faker, fixtures)
- Mocking (boundaries only, verify interactions, MSW)
- Coverage (meaningful coverage, edge cases, unhappy paths)
- Performance (fast unit tests, parallel execution, test organization)
- 36 rules across 7 categories

## Categories

### 1. Test Structure (Critical)
AAA pattern, descriptive names, one assertion, describe/it, BDD, setup/teardown.

### 2. Test Isolation (Critical)
Independent tests, no shared state, deterministic, cleanup, fake timers, test doubles.

### 3. Assertions (High)
Specific assertions, meaningful messages, expected-first, custom matchers, user-facing queries.

### 4. Test Data (High)
Factories, builders, faker, minimal data, realistic edge cases, fixtures.

### 5. Mocking (Medium)
Mock at boundaries, verify interactions, don't over-mock, realistic mocks.

### 6. Coverage (Medium)
Meaningful coverage, edge cases, error scenarios, 80% baseline not 100%.

### 7. Performance (Low)
Fast unit tests, parallel execution, organized test tiers.

## Usage

```
Write tests for this service class
Review my test code for best practices
Set up testing strategy for this project
```

## References

- [Vitest Documentation](https://vitest.dev)
- [Jest Documentation](https://jestjs.io)
- [Testing Library](https://testing-library.com)
- [MSW (Mock Service Worker)](https://mswjs.io)
- [Vitest 5 Migration Guide](https://vitest.dev/guide/migration)
- [MSW 2.x to 3.x Migration](https://mswjs.io/docs/migrations/2.x-to-3.x)
