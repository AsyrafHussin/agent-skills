---
title: Branch Naming Convention
category: branch
priority: high
tags: [branching, naming, conventions, automation]
related: [branch-feature-workflow, commit-conventional-format]
---

# Branch Naming Convention

Use consistent, descriptive branch names that indicate the type and purpose of the work.

## Bad Example

```bash
# Vague or meaningless names
git switch -c fix
git switch -c update
git switch -c johns-branch
git switch -c test123

# Inconsistent formats
git switch -c Feature_Login
git switch -c fix-auth
git switch -c ISSUE-456
git switch -c add_new_stuff

# Too long or including unnecessary info
git switch -c feature/add-the-new-user-authentication-system-with-oauth-and-jwt-support-for-the-mobile-app

# Spaces or special characters
git switch -c "my feature"
git switch -c feature@login
```

## Good Example

```bash
# Type prefix with descriptive slug
git switch -c feature/user-authentication
git switch -c fix/login-timeout
git switch -c hotfix/security-patch
git switch -c refactor/database-layer

# Include ticket/issue number
git switch -c feature/AUTH-123-oauth-integration
git switch -c fix/BUG-456-null-pointer
git switch -c feature/GH-789-dark-mode

# Short but descriptive
git switch -c docs/api-reference
git switch -c test/payment-integration
git switch -c chore/upgrade-dependencies

# Release and environment branches
git switch -c release/v2.1.0
git switch -c hotfix/v2.0.1
```

## Why

Consistent branch naming provides many benefits:

1. **Quick Identification**: Instantly understand the purpose of any branch
2. **Automation Ready**: CI/CD can trigger different workflows based on branch prefixes
3. **Filtering**: Easily list branches by type (`git branch --list 'feature/*'`)
4. **Issue Tracking**: Link branches to tickets for traceability
5. **Clean History**: Merge commits reference meaningful branch names

Recommended prefixes:
- `feature/` - New features or enhancements
- `fix/` - Bug fixes
- `hotfix/` - Urgent production fixes
- `refactor/` - Code restructuring
- `docs/` - Documentation updates
- `test/` - Test additions or fixes
- `chore/` - Maintenance tasks
- `release/` - Release preparation

Naming guidelines:
- Use lowercase letters
- Separate words with hyphens (kebab-case)
- Keep names concise but meaningful
- Include issue/ticket numbers when applicable
- Avoid personal identifiers (use ticket IDs instead)
