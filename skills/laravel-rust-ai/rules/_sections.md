# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Tools (tools)

**Impact:** CRITICAL
**Description:** Scoping every record a tool loads to the current user, approvals for tools that change things, returning only the fields the model needs, what 4xx and 5xx tool errors show the model, and sequential tools for check-then-write.

## 2. Conversations and Approvals (conv)

**Impact:** CRITICAL
**Description:** Loading stored conversations only through their owner, and resuming approvals from stored state with decisions from someone allowed to decide.

## 3. Retrieval (rag)

**Impact:** CRITICAL
**Description:** Filtering similarity searches to the user before ranking, embedding dimensions pinned to the column, document and query hints, and re-embedding after a model change.

## 4. Output (output)

**Impact:** HIGH
**Description:** Checking why a run stopped before using its output, schema bounds on structured output, and handling InvalidOutput.

## 5. Cost and Keys (cost)

**Impact:** HIGH
**Description:** Step, token and history limits on agents with tools, pruning stored conversations, and per-run user API keys kept out of queue payloads and logs.

## 6. Streaming (stream)

**Impact:** HIGH
**Description:** Work that must survive a disconnect, stored conversations for streamed chats, and private channels for broadcast streams.

## 7. Media (media)

**Impact:** HIGH
**Description:** Attachments from uploads and owned records instead of request paths or URLs, private storage and queued generation for media.

## 8. Testing (test)

**Impact:** HIGH
**Description:** Preventing stray prompts so fakes do not make up replies, and scripting tool calls so the real tools run.

## 9. Classification (classify)

**Impact:** MEDIUM
**Description:** Explicit thresholds before acting on a classification.
