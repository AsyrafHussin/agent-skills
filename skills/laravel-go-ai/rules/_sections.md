# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Tools (tools)

**Impact:** CRITICAL
**Description:** IDs from the model scoped to the signed-in user, approval for tools that change things, no acting tools on agents that read untrusted text, safe error messages, and parallel tool calls only for reads.

## 2. Conversations and Approvals (conv)

**Impact:** CRITICAL
**Description:** The owner on every conversation call, decisions built on the server, the right approver, approved calls that run once, and the history window and pruning.

## 3. Retrieval and Attachments (rag)

**Impact:** CRITICAL
**Description:** Similarity search limited to the user's rows before ranking, attachments found through the user's records, and embedding dimensions that match the vector column.

## 4. Output and Responses (output)

**Impact:** HIGH
**Description:** Limits in the structured output schema with the invalid output error handled, and responses that send only the answer.

## 5. Cost and Providers (cost)

**Impact:** HIGH
**Description:** Step limits, token budgets and pruned messages, and users' own keys as runtime providers without a fallback to the app's key.

## 6. Testing (test)

**Impact:** HIGH
**Description:** Scripted answers and stray-call failures for every fake, and scripted tool calls that run the real tools.

## 7. Classification and Media (media)

**Impact:** MEDIUM
**Description:** Classification thresholds with a review band, and media generated in queued jobs and stored on a private disk.
