---
title: Searchable Tool Catalogs and Progress Notifications
impact: MEDIUM
impactDescription: Keep large servers small in the client's context and report progress the standard way
tags: tool, catalog, tool-search, progress, streaming, notifications
---

## Searchable Tool Catalogs and Progress Notifications

**Impact: MEDIUM (Keep large servers small in the client's context and report progress the standard way)**

A server that advertises dozens of tools fills the AI client's context with schemas it rarely needs. Put the less common tools in a searchable catalog with `ToolSearch`: the client sees only `search_tools` and `execute_tools` for them. For long-running tools, yield `Response::progress()` so clients receive standard `notifications/progress` messages instead of a custom notification method they do not understand.

## Bad Example

```php
// Every tool advertised up front — each schema costs client context on every request
class SupportServer extends Server
{
    protected array $tools = [
        LookupOrderTool::class,
        CreateTicketTool::class,
        RefundHistoryTool::class,
        ShippingCarriersTool::class,
        InvoicePdfTool::class,
        // ...30 more rarely used tools
    ];
}

// Custom notification method for progress — generic MCP clients ignore it
public function handle(Request $request): Generator
{
    foreach ($request->array('invoices') as $index => $invoice) {
        yield Response::notification('invoices/progress', ['done' => $index + 1]);
        $this->export($invoice);
    }

    yield Response::text('Export finished.');
}
```

## Good Example

```php
namespace App\Mcp\Servers;

use App\Mcp\Tools\CreateTicketTool;
use App\Mcp\Tools\ExportInvoicesTool;
use App\Mcp\Tools\InvoicePdfTool;
use App\Mcp\Tools\LookupOrderTool;
use App\Mcp\Tools\RefundHistoryTool;
use App\Mcp\Tools\ShippingCarriersTool;
use Laravel\Mcp\Server;
use Laravel\Mcp\Server\Tools\ToolSearch;

class SupportServer extends Server
{
    protected array $tools = [
        // Advertised directly: the tools most conversations need
        LookupOrderTool::class,
        CreateTicketTool::class,
        ExportInvoicesTool::class,   // a tool must be registered for tests and clients to call it

        // Found through search_tools and run through execute_tools
        ToolSearch::class => [
            RefundHistoryTool::class,
            ShippingCarriersTool::class,
            InvoicePdfTool::class,
        ],
    ];
}
```

```php
// config/mcp.php — limits for one execute_tools call (defaults shown)
'tool_search' => [
    'max_tool_calls' => 10,
    'max_output_bytes' => 65_536,
],
```

```php
// Standard progress notifications from a streaming tool
namespace App\Mcp\Tools;

use Generator;
use Laravel\Mcp\Request;
use Laravel\Mcp\Response;
use Laravel\Mcp\Server\Tool;

class ExportInvoicesTool extends Tool
{
    public function handle(Request $request): Generator
    {
        $invoices = $request->array('invoices');

        foreach ($invoices as $index => $invoice) {
            yield Response::progress(
                $index + 1,
                total: count($invoices),
                message: "Exporting invoice {$invoice}...",
            );

            $this->export($invoice);
        }

        yield Response::text('Export finished.');
    }

    protected function export(string $invoice): void
    {
        // ...
    }
}
```

```php
// Test the emitted progress
$response = SupportServer::tool(ExportInvoicesTool::class, ['invoices' => ['INV-1', 'INV-2']]);

$response
    ->assertOk()
    ->assertSentProgress(1, total: 2, message: 'Exporting invoice INV-1...')
    ->assertSentProgress(2, total: 2);
```

## Why

- **Smaller context**: Catalog tools are not listed up front; the client searches them by name, description, and input schema only when needed
- **Same rules**: Conditional registration (`shouldRegister()`) still applies when catalog tools are searched or executed
- **Bounded execution**: `mcp.tool_search.max_tool_calls` and `max_output_bytes` cap what one `execute_tools` call can run and return
- **Standard progress**: `Response::progress()` emits `notifications/progress` with the request's `_meta.progressToken` attached; if the client sent no token, the notifications are omitted, so never rely on them for results
- **Web streaming**: On `Mcp::web` servers a generator opens an SSE stream and sends each yielded message as an event

Reference: [Laravel MCP — Searchable Tool Catalogs](https://laravel.com/docs/13.x/mcp#searchable-tool-catalogs) · [Streaming Responses](https://laravel.com/docs/13.x/mcp#streaming-responses)
