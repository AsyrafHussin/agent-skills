# Laravel MCP

Comprehensive guide for building MCP (Model Context Protocol) servers with Laravel. 9 rules across 5 categories.

**Version:** 1.2.0 (December 2026)

**Targets:** `laravel/mcp` ^1.0, tested on 1.4 (1.4.0), MCP protocol revision `2026-07-28`

## Overview

This skill provides guidance for:
- Creating and registering MCP servers (web and local)
- Building tools with input/output schemas and responses
- Searchable tool catalogs and progress notifications
- Defining prompts with arguments and validation
- Exposing resources and resource templates
- Serving Agent Skills from directories or the database
- Protecting servers with OAuth 2.1, Sanctum, or custom auth
- Testing with MCP Inspector and unit tests

## Categories

### 1. Servers (Critical)
Create and register MCP servers for web (HTTP) and local (Artisan CLI) transports.

### 2. Tools (High)
Build tools with JSON schemas, validation, dependency injection, annotations, client capability checks, multiple response types including embedded resources, searchable catalogs, and progress notifications.

### 3. Prompts, Resources & Skills (Medium)
Define reusable prompt templates, expose data resources, and serve Agent Skills to AI clients.

### 4. Authentication (High)
Protect MCP servers with OAuth 2.1 (Passport), Sanctum tokens, or custom middleware.

### 5. Testing (High)
Test servers with MCP Inspector and write unit tests with assertions, including structured content and progress.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `server-create-register` | Servers | CRITICAL |
| `tool-create` | Tools | HIGH |
| `tool-responses` | Tools | HIGH |
| `tool-catalog-progress` | Tools | MEDIUM |
| `prompt-create` | Prompts, Resources & Skills | MEDIUM |
| `resource-create` | Prompts, Resources & Skills | MEDIUM |
| `skill-serve` | Prompts, Resources & Skills | MEDIUM |
| `auth-protect` | Authentication | HIGH |
| `test-unit` | Testing | HIGH |
