---
title: Vector / Semantic Search
impact: MEDIUM
impactDescription: AI-powered similarity search with pgvector or MariaDB 11.7+
tags: eloquent, database, vector, embeddings, search, ai, pgvector, mariadb
---

## Vector / Semantic Search

**Impact: MEDIUM (AI-powered similarity search with pgvector or MariaDB 11.7+)**

Laravel 13 has vector columns, vector indexes, the `AsVector` cast and similarity query methods for **PostgreSQL with the `pgvector` extension** and **MariaDB 11.7 or later**. Use these to build semantic search, recommendation engines, and RAG (retrieval-augmented generation) features.

History, so you know what an older codebase can use: the `vector()` column type has existed since Laravel 11.25 (PostgreSQL); the Laravel 13 docs cover the query clauses, `AsVector` and vector indexes; MariaDB vector indexes arrived in 13.13 and MariaDB distance queries in 13.27.

## Bad Example

```php
// Manual similarity calculation — slow, no index, error-prone
class DocumentController extends Controller
{
    public function search(Request $request)
    {
        $queryEmbedding = $this->generateEmbedding($request->input('query'));

        // Fetching ALL documents and computing similarity in PHP
        $documents = Document::all();

        $results = $documents->map(function ($doc) use ($queryEmbedding) {
            $similarity = $this->cosineSimilarity(
                json_decode($doc->embedding),
                $queryEmbedding
            );
            $doc->similarity = $similarity;
            return $doc;
        })->sortByDesc('similarity')->take(10);

        return $results;
    }

    private function cosineSimilarity(array $a, array $b): float
    {
        // Manual cosine similarity — reinventing the wheel
        $dot = array_sum(array_map(fn ($x, $y) => $x * $y, $a, $b));
        $magA = sqrt(array_sum(array_map(fn ($x) => $x ** 2, $a)));
        $magB = sqrt(array_sum(array_map(fn ($x) => $x ** 2, $b)));
        return $dot / ($magA * $magB);
    }
}
```

## Good Example

```php
// Migration — vector column (PostgreSQL + pgvector, or MariaDB 11.7+)
use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::ensureVectorExtensionExists();   // PostgreSQL only: loads pgvector

        Schema::create('documents', function (Blueprint $table) {
            $table->id();
            $table->string('title');
            $table->text('content');
            $table->vector('embedding', dimensions: 1536)->index();   // vector index (cosine distance)
            $table->timestamps();
        });
    }
};
```

```php
// Model — AsVector casts the vector column to and from an array of floats
namespace App\Models;

use Illuminate\Database\Eloquent\Casts\AsVector;
use Illuminate\Database\Eloquent\Model;

class Document extends Model
{
    protected $fillable = ['title', 'content', 'embedding'];

    protected function casts(): array
    {
        return [
            'embedding' => AsVector::class,
        ];
    }
}
```

```php
// Query — use whereVectorSimilarTo for similarity search
use App\Models\Document;

// Pass a string — Laravel generates the embedding with the Laravel AI SDK
$documents = Document::query()
    ->whereVectorSimilarTo('embedding', 'refund policy for late deliveries')
    ->limit(10)
    ->get();

// Pass a pre-computed embedding array
$documents = Document::query()
    ->whereVectorSimilarTo('embedding', $queryEmbedding, minSimilarity: 0.4)
    ->limit(10)
    ->get();
```

```php
// Advanced — select distance, filter, and order independently
$documents = Document::query()
    ->select('*')
    ->selectVectorDistance('embedding', $queryEmbedding, as: 'distance')
    ->whereVectorDistanceLessThan('embedding', $queryEmbedding, maxDistance: 0.3)
    ->orderByVectorDistance('embedding', $queryEmbedding)
    ->limit(10)
    ->get();
```

```php
// Generate embeddings with Laravel AI SDK (Laravel 13+)
use Illuminate\Support\Str;

$embeddings = Str::of('Orders ship within two business days.')->toEmbeddings();

// Store document with embedding
Document::create([
    'title' => 'Shipping Policy',
    'content' => $content,
    'embedding' => Str::of($content)->toEmbeddings(),
]);
```

## Why

- **Database-level search**: the database computes similarity — orders of magnitude faster than PHP
- **Indexed**: a vector index (`->index()` on the column, or `vectorIndex()`) keeps similarity search fast on large tables
- **Native integration**: `whereVectorSimilarTo` works with Eloquent builder — chain with scopes, pagination, etc.
- **Auto-embedding**: Pass a string and Laravel generates embeddings automatically via AI SDK
- **Supported databases**: PostgreSQL with the `pgvector` extension, or MariaDB 11.7+ — not MySQL or SQLite
- **Typed attribute**: `AsVector` returns an array of floats and accepts an array or a collection when setting

Reference: [Laravel 13 — Queries: Vector Similarity Clauses](https://laravel.com/docs/13.x/queries#vector-similarity-clauses) · [Laravel 13 — Migrations: vector()](https://laravel.com/docs/13.x/migrations#column-method-vector) · [Laravel 13 — Eloquent: Vector Casting](https://laravel.com/docs/13.x/eloquent-mutators#vector-casting)
