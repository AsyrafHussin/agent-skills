---
title: Classification and Decisions
impact: MEDIUM
impactDescription: Typed, probability-backed answers for routing, moderation, and scoring instead of parsing text
tags: classification, decide, boolean, choice, score, routing, moderation, threshold, testing
---

## Classification and Decisions

**Impact: MEDIUM (Typed, probability-backed answers for routing, moderation, and scoring instead of parsing text)**

When the answer is yes/no, one of a fixed set, or a level on a scale, use `Laravel\Ai\Classification` instead of an agent. Each question returns a typed answer with probabilities: a threshold decides, not a word the model happened to write. `Str::of()->decide()` and `Collection::decide()` cover the single-question cases. Classification is marked experimental in the docs, so its API may change in a minor release.

## Bad Example

```php
// Asking an agent for a label and parsing its text
$label = (string) agent(instructions: 'Reply with billing, technical, or sales only.')
    ->prompt($ticket->body);

$team = trim(strtolower($label)); // "Technical." or "This is a billing issue" breaks routing

// Treating a classification answer as a boolean: the answer is an object, so this is always true
$result = Classification::of($ticket->body)
    ->question('urgent', new Boolean('Does this request need an immediate response?'))
    ->classify();

if ($result['urgent']) {
    $ticket->escalate(); // Escalates every ticket, even at probability 0.01
}
```

## Good Example

```php
use Laravel\Ai\Classification;
use Laravel\Ai\Classification\Boolean;
use Laravel\Ai\Classification\Choice;
use Laravel\Ai\Classification\Score;

$result = Classification::of($ticket->body)
    ->questions([
        'urgent' => new Boolean('Does this request need an immediate response?', [
            'true' => 'Explicitly time-sensitive',
            'false' => 'No urgency expressed',
        ]),
        'department' => new Choice('Which team should handle this request?', [
            'billing' => 'Payments, invoices, and refunds',
            'technical' => 'Bugs, outages, and integrations',
            'sales' => 'Pricing, plans, and upgrades',
        ]),
        'frustration' => new Score('How frustrated is the customer?', [
            'Calm',
            'Frustrated',
            'Very angry',
        ]),
    ])
    ->classify();

if ($result['urgent']->isTrue(threshold: 0.8)) {   // probability >= 0.8 (default threshold 0.5)
    $ticket->escalate();
}

$team = $result['department']->choice;               // 'technical'
$result['department']->probabilityOf('technical');   // 0.87
$result['department']->confidence;                   // null when the provider cannot measure it

$result['frustration']->label();                     // 'Frustrated' (most probable level)
$result['frustration']->normalized();                // 0.0 - 1.0, probability-weighted
```

```php
// One yes/no question: decide() returns a bool
use Illuminate\Support\Str;

if (Str::of($message)->decide('Is this spam?', criteria: [
    'true' => 'Unsolicited bulk mail.',
    'false' => 'A genuine message from a customer.',
], threshold: 0.9)) {
    // ...
}

// Pick one item from a collection; below the threshold you get null, so give a fallback
$team = collect([
    'billing' => 'Payments, invoices, and refunds',
    'technical' => 'Bugs, outages, and integrations',
])->decide('Which team should handle this request?', $ticket->body, threshold: 0.6) ?? 'triage';

// Enums work directly
$priority = collect(Priority::cases())->decide('How urgent is this request?', $ticket->body);
```

```php
// Testing: questions you leave out still get a generated answer
use Laravel\Ai\Classification;
use Laravel\Ai\Classification\Boolean;
use Laravel\Ai\Classification\Choice;
use Laravel\Ai\Prompts\ClassificationPrompt;
use Laravel\Ai\Responses\Data\BooleanAnswer;
use Laravel\Ai\Responses\Data\ChoiceAnswer;

test('urgent technical tickets are escalated', function () {
    Classification::fake([[
        'urgent' => new BooleanAnswer(0.94),
        'department' => new ChoiceAnswer('technical', ['billing' => 0.08, 'technical' => 0.87, 'sales' => 0.05]),
    ]]);

    $result = Classification::of('The API is down, fix ASAP')
        ->question('urgent', new Boolean('Does this request need an immediate response?'))
        ->question('department', new Choice('Which team should handle this request?', [
            'billing' => 'Payments, invoices, and refunds',
            'technical' => 'Bugs, outages, and integrations',
            'sales' => 'Pricing, plans, and upgrades',
        ]))
        ->classify();

    expect($result['urgent']->isTrue(threshold: 0.8))->toBeTrue()
        ->and($result['department']->choice)->toBe('technical');

    Classification::assertClassified(fn (ClassificationPrompt $prompt) => $prompt->asks('department'));
});
```

## Why

- **Thresholds, not wording**: Every answer carries probabilities, so you choose how sure the app must be before it acts (escalate at 0.8, auto-reply at 0.95)
- **Answers are objects**: `$result['urgent']` is a `BooleanAnswer`, which is always truthy; call `isTrue()` (or read `probability`)
- **Null means unsure**: `Collection::decide()` returns `null` when the chosen option is below the `threshold`; handle it with a fallback such as `?? 'triage'`
- **Describe the options**: Criteria and option descriptions are what the model matches against; `Choice` and `Score` need at least two options or levels, otherwise an `InvalidArgumentException` is thrown
- **Providers**: OpenAI, OpenAI Compatible (an endpoint with a `/decisions` route), Gemini, TypeSafe, OpenRouter; Laravel Cloud also implements classification as of 1.7.0. Images can be classified alongside the text on all of the documented providers
- **Testable**: `Classification::fake()` generates answers that match each question, and `assertClassified()` / `assertNotClassified()` / `assertNothingClassified()` check what was asked

Reference: [Laravel AI SDK — Classification](https://laravel.com/docs/13.x/ai-sdk#classification) · [Yes or No Decisions](https://laravel.com/docs/13.x/ai-sdk#yes-or-no-decisions) · [Choosing From Collections](https://laravel.com/docs/13.x/ai-sdk#choosing-from-collections) · [Testing Classification](https://laravel.com/docs/13.x/ai-sdk#testing-classification)
