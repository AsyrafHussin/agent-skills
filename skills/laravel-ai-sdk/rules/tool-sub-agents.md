---
title: Sub-Agents as Tools
impact: HIGH
impactDescription: Delegate to specialist agents without losing approvals, history, or usage
tags: tool, sub-agent, agent, delegation, can-act-as-tool, approval, streaming, usage
---

## Sub-Agents as Tools

**Impact: HIGH (Delegate to specialist agents without losing approvals, history, or usage)**

An agent returned from another agent's `tools()` becomes a tool: the parent passes it a `task` string and gets the sub-agent's final text back as the tool result. Use this when a general agent needs a specialist with its own instructions, tools, model, or provider. A sub-agent never sees the parent's conversation. Tools that need human approval do not work inside a sub-agent: the sub-agent pauses, but the parent gets an empty tool result and keeps going.

## Bad Example

```php
// The approvable refund tool sits inside the sub-agent
class CustomerSupportAgent implements Agent, Conversational, HasTools
{
    use Promptable, RemembersConversations;

    public function __construct(private User $user) {}

    public function instructions(): string
    {
        return 'You help customers. Delegate refunds to the RefundsAgent.';
    }

    public function tools(): iterable
    {
        return [
            (new RefundsAgent($this->user))->forUser($this->user), // RefundsAgent::tools() returns new RefundOrder($this->user)
        ];
    }
}

$response = (new CustomerSupportAgent($user))->forUser($user)->prompt('Refund order 1234.');

// RefundsAgent paused for approval, but CustomerSupportAgent received '' as the tool result,
// so the parent continues and can tell the customer the refund is done
$response->hasPendingApprovals(); // false: the application never hears about the pending approval
```

## Good Example

```php
// A specialist sub-agent with a tool-facing name and description
namespace App\Ai\Agents;

use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Contracts\CanActAsTool;
use Laravel\Ai\Promptable;

class RefundsAgent implements Agent, CanActAsTool
{
    use Promptable;

    // Without CanActAsTool the tool name is the class basename and the description is generic
    public function name(): string
    {
        return 'refunds_specialist';
    }

    public function description(): string
    {
        return 'Decide whether an order can be refunded and explain the next step. Pass the order number and the question.';
    }

    public function instructions(): string
    {
        return 'You apply the refund policy: orders can be refunded within 30 days of delivery.';
    }
}
```

```php
// The parent returns the sub-agent from tools(); approvable tools stay on the parent
namespace App\Ai\Agents;

use App\Ai\Tools\RefundOrder;
use App\Models\User;
use Laravel\Ai\Attributes\MaxSteps;
use Laravel\Ai\Concerns\RemembersConversations;
use Laravel\Ai\Contracts\Agent;
use Laravel\Ai\Contracts\Conversational;
use Laravel\Ai\Contracts\HasTools;
use Laravel\Ai\Promptable;

#[MaxSteps(5)]
class CustomerSupportAgent implements Agent, Conversational, HasTools
{
    use Promptable, RemembersConversations;

    public function __construct(private User $user) {}

    public function instructions(): string
    {
        return 'You help customers with orders and billing. Ask the refunds specialist whether an order can be refunded, then refund it with the RefundOrder tool.';
    }

    public function tools(): iterable
    {
        return [
            new RefundsAgent,              // advice only, no approvable tools inside
            new RefundOrder($this->user),  // Approvable: the parent pauses and returns pendingApprovals
        ];
    }
}
```

```php
// Streaming: sub-agents stream too (unless they return structured output) and emit
// preliminary ToolResult events with their text so far; skip them when you only want final results
use Laravel\Ai\Streaming\Events\ToolResult;

foreach ((new CustomerSupportAgent($user))->forUser($user)->stream('Can I get a refund on order 1234?') as $event) {
    if ($event instanceof ToolResult && $event->preliminary) {
        continue;
    }

    // ...
}
```

```php
// Usage: the parent response counts only the parent's own tokens.
// Sub-agent runs dispatch their own events. Match on parentToolInvocationId: the conversation
// title agent of a RemembersConversations parent also carries parentInvocationId, but no tool ID
use Illuminate\Support\Facades\Event;
use Laravel\Ai\Events\AgentPrompted;

Event::listen(function (AgentPrompted $event) {
    if ($event->prompt->parentToolInvocationId !== null) {
        // $event->response->usage belongs to a sub-agent run; $event->prompt->parentInvocationId is the parent's run
    }
});
// Streamed runs dispatch AgentStreamed instead, with the same prompt and response properties
```

```php
// Testing: fake the parent's tool call and the sub-agent's answer
use App\Ai\Agents\CustomerSupportAgent;
use App\Ai\Agents\RefundsAgent;
use App\Models\User;
use Laravel\Ai\Responses\Data\ToolCall;

test('support delegates refund questions', function () {
    $user = User::factory()->create();

    CustomerSupportAgent::fake([
        new ToolCall('call_1', 'refunds_specialist', ['task' => 'Is order 1234 refundable?']),
        'Yes, it can be refunded.',
    ]);
    RefundsAgent::fake(['Order 1234 is within 30 days: refundable.']);

    $response = (new CustomerSupportAgent($user))->forUser($user)->prompt('Can I get a refund on 1234?');

    expect($response->toolResults->first()->result)->toBe('Order 1234 is within 30 days: refundable.');
    RefundsAgent::assertPrompted('Is order 1234 refundable?');
});
```

## Why

- **No approvals inside**: A sub-agent's approvable tool pauses only the sub-agent; the parent gets an empty result, continues, and `hasPendingApprovals()` stays `false`. Register approvable tools on the top-level agent
- **Isolated context**: The sub-agent receives only the `task` the parent writes, never the parent's history, so the description must ask for everything it needs (order number, question)
- **Fresh conversation per call (1.7)**: Since `laravel/ai` 1.7.0 each delegation clones the sub-agent, so a sub-agent with `RemembersConversations` starts a new conversation every time instead of appending to the previous delegation's
- **Clear tool identity**: `CanActAsTool::name()` / `description()` tell the parent model when to delegate; the default is the class basename and a generic description
- **Usage is separate**: The parent response's `text`, `usage`, `reasoning`, and `citations` exclude the sub-agent; read the sub-agent's usage from `AgentPrompted` / `AgentStreamed` events whose `prompt->parentToolInvocationId` is set (their `prompt->parentInvocationId` is the parent's `invocationId`). Checking `parentInvocationId` alone also counts the conversation title call of a `RemembersConversations` parent
- **Failures are tool results**: A sub-agent that throws is reported back to the parent as a failed tool result, like any other tool

Reference: [Laravel AI SDK — Sub-Agents](https://laravel.com/docs/13.x/ai-sdk#sub-agents) · [Events](https://laravel.com/docs/13.x/ai-sdk#events)
