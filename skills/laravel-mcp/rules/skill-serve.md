---
title: Serve Agent Skills from an MCP Server
impact: MEDIUM
impactDescription: An invalid skill is left out of the list and only reported to the log
tags: skill, skills, skill-make, make-mcp-skill, extension, resources
---

## Serve Agent Skills from an MCP Server

**Impact: MEDIUM (An invalid skill is left out of the list and only reported to the log)**

Since laravel/mcp 1.3, a server can serve [Agent Skills](https://agentskills.io/specification) through the MCP Skills extension (`io.modelcontextprotocol/skills`). Clients find them with `skills/list` and `skills/get`, and read their files with `resources/read`. A skill comes from a directory holding a `SKILL.md`, or since 1.4 from `Skill::make()` with its contents.

Laravel MCP checks every skill when it builds the list. A skill that fails the check is passed to `report()` (by default, the log) and not served: `skills/list` and `resources/list` leave it out, and `skills/get` and `resources/read` do not return it. Common causes:

- the `name` is not lowercase letters or digits in hyphen-separated groups, or is longer than 64 characters
- the `name` does not match the directory name
- the directory or its `SKILL.md` does not exist
- `SKILL.md` does not start with a YAML frontmatter block, or the YAML does not parse
- the `description` is missing, not a string, or longer than 1024 characters (`compatibility` and `metadata` are checked too)
- a custom `#[Uri]` does not end in `/{name}/SKILL.md`
- the skill has more than 512 files or more than 16 MiB
- another skill already uses the same URI (the later one is dropped)

## Bad Example

```php
use App\Models\SkillRecord;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Skill;

class ProjectServer extends Server
{
    protected array $skills = [
        // resources/skills/returns/SKILL.md says `name: handle-returns`.
        // The name does not match the directory, so this skill is left out.
        'skills/returns',
    ];

    protected function boot(): void
    {
        // A title such as "Handle Returns" is not a valid skill name,
        // so each of these skills is left out too.
        foreach (SkillRecord::all() as $record) {
            $this->skills[] = Skill::make(
                name: $record->title,
                description: $record->description,
                instructions: $record->instructions,
            );
        }
    }
}
```

## Good Example

`resources/skills/handle-returns/SKILL.md`, with the policy in `resources/skills/handle-returns/references/policy.md`:

```markdown
---
name: handle-returns
description: Decide whether an order can be returned. Use when a customer asks to return an item.
---

# Handle Returns

Read [the policy](references/policy.md) before you answer.
```

```php
use App\Mcp\Skills\ReleaseChecklist;
use App\Models\SkillRecord;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Skill;

class ProjectServer extends Server
{
    protected array $skills = [
        'skills/handle-returns',      // relative paths resolve from resource_path()
        ReleaseChecklist::class,      // php artisan make:mcp-skill ReleaseChecklist
    ];

    protected function boot(): void
    {
        // $skills is read after boot() runs. Add to the list rather than assigning
        // a new array, which would drop the skills declared above.
        $this->skills = [
            ...$this->skills,
            ...SkillRecord::query()
                ->where('published', true)
                ->get()
                ->map(fn (SkillRecord $record) => Skill::make(
                    name: $record->slug,
                    description: $record->description,
                    instructions: $record->instructions,
                    files: [
                        'references/policy.md' => $record->policy,
                    ],
                ))
                ->all(),
        ];
    }
}
```

```php
// Validate the slug when the record is saved, so every stored skill has a valid name
$request->validate([
    'slug' => ['required', 'string', 'max:64', 'regex:/\A[a-z0-9]+(?:-[a-z0-9]+)*\z/', 'unique:skill_records'],
    'description' => ['required', 'string', 'max:1024'],
]);
```

```php
// A skill class can hide itself. shouldRegister() is resolved through the container,
// and a hidden skill is left out of skills/list, skills/get, resources/list and resources/read.
namespace App\Mcp\Skills;

use Laravel\Mcp\Request;
use Laravel\Mcp\Server\Attributes\Uri;
use Laravel\Mcp\Server\Skill;

#[Uri('skill://engineering/release-checklist/SKILL.md')] // default: skill://{name}/SKILL.md
class ReleaseChecklist extends Skill
{
    public function path(): string
    {
        return 'skills/release-checklist';
    }

    public function shouldRegister(Request $request): bool
    {
        return $request->user()?->can('prepare-releases') ?? false;
    }
}
```

```php
// Pest: the server only reports an invalid skill, so check each skill in a test.
// files() and uri() throw InvalidArgumentException when this skill is invalid on its own.
// A duplicate URI is only found when the server builds the whole list.
use App\Mcp\Skills\ReleaseChecklist;

test('release checklist skill is valid', function () {
    $skill = new ReleaseChecklist;

    expect($skill->files())->toContain('SKILL.md'); // a symlinked SKILL.md is not in files()
    expect($skill->uri())->toBe('skill://engineering/release-checklist/SKILL.md');
});
```

## Why

- **Left out, not an error**: An invalid skill only reaches `report()`, so the client sees fewer skills. Validate stored names when they are saved, and test skill classes with `files()` and `uri()`.
- **Name and directory**: The `name` in `SKILL.md` must equal the directory name. `Skill::make()` writes the frontmatter from `name` and `description`, and its generated `SKILL.md` replaces a `SKILL.md` key in `files`.
- **Discovery**: Only `SKILL.md` is listed in `resources/list`. The other files are read through `resources/read`. Dotfiles and symbolic links in a skill directory are not served, so keep `SKILL.md` a regular file.
- **Capability**: A non-empty `$skills` makes the server advertise the skills extension and the `resources` capability.
- **Hiding**: A skill class hides itself with `shouldRegister()`. A `Skill::make()` skill has no such method, so leave it out of the list in `boot()`.

Reference: [Laravel MCP — Skills](https://laravel.com/docs/13.x/mcp#skills)
