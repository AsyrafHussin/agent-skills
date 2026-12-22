---
title: Human Tool Approval
impact: HIGH
impactDescription: Pause the agent before a sensitive tool runs and resume only on a human decision
tags: tool, approval, approvable, decisions, human-in-the-loop, conversation, authorization
---

## Human Tool Approval

**Impact: HIGH (Pause the agent before a sensitive tool runs and resume only on a human decision)**

Tools that refund money, delete records, or send messages should not run on the model's word alone. Implement `Approvable` and use `InteractsWithApprovals`: the agent pauses before the call, returns its pending approvals, and resumes when you prompt the same conversation with a `Decisions` instance. The paused turn's history must be available on resume, so use a `Conversational` agent (such as `RemembersConversations`) or pass the history with `withMessages()`; otherwise an `ApprovalNotResumableException` is thrown.

## Bad Example

```php
// Irreversible tool runs as soon as the model calls it
class RefundOrder implements Tool
{
    public function handle(Request $request): Stringable|string
    {
        $order = $this->user->orders()->findOrFail($request['order_id']);

        // Approval is a second check, not the authorization: the policy still runs here
        Gate::forUser($this->user)->authorize('refund', $order);

        $order->refund(); // No human in the loop

        return 'Refunded.';
    }
}

// Resuming from a client-supplied conversation ID with no ownership check:
// paused turns are matched by conversation and tool call IDs, not by who paused them
$response = (new SupportAgent)
    ->continue($request->input('conversation_id'), as: $request->user())
    ->prompt(Decisions::from($request->input('decisions')));
```

## Good Example

```php
namespace App\Ai\Tools;

use App\Models\User;
use Illuminate\Contracts\JsonSchema\JsonSchema;
use Illuminate\Support\Facades\Gate;
use Laravel\Ai\Approvals\Approval;
use Laravel\Ai\Concerns\InteractsWithApprovals;
use Laravel\Ai\Contracts\Approvable;
use Laravel\Ai\Contracts\Tool;
use Laravel\Ai\Tools\Request;
use Stringable;

class RefundOrder implements Approvable, Tool
{
    use InteractsWithApprovals;

    // The model chooses the order ID: only ever look it up among the user's own orders
    public function __construct(private User $user) {}

    public function description(): Stringable|string
    {
        return 'Refund an order in full.';
    }

    public function handle(Request $request): Stringable|string
    {
        $order = $this->user->orders()->findOrFail($request['order_id']);

        // Approval is a second check, not the authorization: the policy still runs here
        Gate::forUser($this->user)->authorize('refund', $order);

        $order->refund();

        return "Refunded order [{$request['order_id']}].";
    }

    public function schema(JsonSchema $schema): array
    {
        return [
            'order_id' => $schema->integer()->required(),
        ];
    }

    // Optional: decide per call; approvable tools require approval by default
    protected function needsApproval(Request $request): Approval|bool
    {
        return $this->user->orders()->findOrFail($request['order_id'])->total < 1000
            ? false
            : Approval::required('Refunds of 1,000 or more need a supervisor.');
    }
}
```

```php
// Override per agent (the agent holds the signed-in user, e.g. a constructor User $user)
public function tools(): iterable
{
    return [
        (new SendTicketReply)->withoutApproval(),
        (new RefundOrder($this->user))->requireApproval('Refund review required.'),
    ];
}
```

```php
// First turn: the run pauses and returns the pending calls
$response = (new SupportAgent)
    ->forUser($user)
    ->prompt('Refund order 1234, the parcel never arrived.');

if ($response->hasPendingApprovals()) {
    foreach ($response->pendingApprovals as $approval) {
        // $approval->id, $approval->tool, $approval->arguments, $approval->reason
    }
}
```

```php
// Resume: check ownership, then send one decision per pending tool call ID
use Laravel\Ai\Approvals\Decision;
use Laravel\Ai\Approvals\Decisions;
use Laravel\Ai\Contracts\ConversationStore;

abort_unless(app(ConversationStore::class)->conversationBelongsTo(
    $conversationId, $user->getMorphClass(), $user->getKey()
), 403);

$response = (new SupportAgent)
    ->continue($conversationId, as: $user)
    ->prompt(
        Decisions::from([
            'call_abc' => Decision::approve(),
        ])->rejectRemaining('Not approved by the supervisor.'),
    );
```

```php
// After a page reload, list the pending calls without resuming the run (same ownership check first)
abort_unless(app(ConversationStore::class)->conversationBelongsTo(
    $conversationId, $user->getMorphClass(), $user->getKey()
), 403);

foreach (app(ConversationStore::class)->pendingApprovalsFor($conversationId) as $approval) {
    // $approval->id, $approval->tool, $approval->arguments, $approval->reason
}
```

## Why

- **Human in the loop**: The tool does not run until a person approves it; `Decision::edit([...])` can also change its arguments first
- **Authorize the resume**: Paused turns are matched by conversation and pending tool call IDs, not by participant, so verify `conversationBelongsTo()` (or a policy on the `Conversation` model) before continuing an ID from the request (the included database store implements it; a custom store needs the `VerifiesConversationOwnership` contract)
- **Every call needs a decision**: Unknown, missing, or already-resolved tool call IDs throw `ApprovalMismatchException`; use `approveRemaining()` / `rejectRemaining()` for the rest
- **Reject with or without a result**: `Decision::reject('reason')` returns the reason to the model so it can keep answering; a rejection without a result stops the run
- **Do not resubmit**: An approved tool's result is stored before the model continues; if generation then fails, continue with a normal text prompt instead of sending the same decisions again
- **Top-level agent only**: An approvable tool inside a sub-agent pauses only the sub-agent; the parent gets an empty tool result and carries on (see `tool-sub-agents`)
- **Works everywhere**: `prompt`, `stream`, `queue`, and the broadcast methods all support approval (`tool_approval_request` stream event, `ToolApprovalRequested` event for queued runs)

Reference: [Laravel AI SDK — Human Tool Approval](https://laravel.com/docs/13.x/ai-sdk#human-tool-approval)
