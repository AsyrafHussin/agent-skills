---
section: navigation
priority: high
description: Use replace option to prevent cluttered browser history
keywords: [replace, history, browser, navigation, filters, tabs]
---

# Navigation Replace History

Use the replace option to modify the current history entry instead of adding a new one, preventing cluttered browser history.

## Bad Example

```tsx
// Anti-pattern: Every filter change adds to history
import { router } from '@inertiajs/react';
import { useState } from 'react';

export default function ProductSearch({ products, filters }) {
  const handleFilterChange = (key: string, value: string) => {
    // Each change pushes to history - back button becomes unusable
    router.get(route('products.index'), {
      ...filters,
      [key]: value,
    });
  };

  const handleSearchInput = (search: string) => {
    // Every keystroke adds history entry!
    router.get(route('products.index'), { search });
  };

  return (
    <div>
      <input
        type="search"
        onChange={(e) => handleSearchInput(e.target.value)}
      />
      <select onChange={(e) => handleFilterChange('category', e.target.value)}>
        {/* options */}
      </select>
    </div>
  );
}
```

## Good Example

```tsx
// resources/js/Pages/Products/Index.tsx
import { router, Link } from '@inertiajs/react';
import { useEffect, useMemo, useRef, useState } from 'react';
// Inertia v3 does not ship lodash: install it yourself (npm install lodash-es)
import { debounce } from 'lodash-es';

interface ProductsIndexProps {
  products: PaginatedData<Product>;
  filters: {
    search: string;
    category: string;
    sort: string;
    min_price: string;
    max_price: string;
  };
  categories: Category[];
}

// Paginator labels come from the framework ("&laquo; Previous", "2", "..."). Decode
// the two entities and render text instead of HTML, so a label is never parsed as markup
const labelText = (label: string) => label.replace('&laquo;', '«').replace('&raquo;', '»');

export default function Index({ products, filters, categories }: ProductsIndexProps) {
  const [localSearch, setLocalSearch] = useState(filters.search);
  // Read the current filters when the debounce fires, not the ones from when it was made
  const filtersRef = useRef(filters);
  filtersRef.current = filters;

  // One debounced search for the page's lifetime; it replaces history
  const debouncedSearch = useMemo(
    () =>
      debounce((search: string) => {
        router.get(
          route('products.index'),
          { ...filtersRef.current, search },
          {
            replace: true,      // Don't add history entry for each keystroke
            preserveState: true,
            preserveScroll: true,
          }
        );
      }, 300),
    []
  );

  // Drop a pending search when the page unmounts
  useEffect(() => () => debouncedSearch.cancel(), [debouncedSearch]);

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setLocalSearch(value);
    debouncedSearch(value);
  };

  // Filter changes should replace history
  const updateFilter = (key: string, value: string) => {
    debouncedSearch.cancel(); // a pending search must not re-apply older filters later
    router.get(
      route('products.index'),
      { ...filters, search: localSearch, [key]: value },
      {
        replace: true,        // Replace instead of push
        preserveState: true,
        preserveScroll: true,
      }
    );
  };

  // Clear all filters - this SHOULD add history (intentional action)
  const clearFilters = () => {
    debouncedSearch.cancel();
    setLocalSearch('');
    router.get(
      route('products.index'),
      {},
      {
        // Push, so Back returns to the last filtered view (the filter visits above
        // replaced one entry). A visit to the URL you are already on always replaces
        replace: false,
      }
    );
  };

  return (
    <div>
      {/* Search input - replaces history */}
      <input
        type="search"
        value={localSearch}
        onChange={handleSearchChange}
        placeholder="Search products..."
        className="rounded-md border-gray-300"
      />

      {/* Category filter - replaces history */}
      <select
        value={filters.category}
        onChange={(e) => updateFilter('category', e.target.value)}
        className="rounded-md border-gray-300"
      >
        <option value="">All Categories</option>
        {categories.map((category) => (
          <option key={category.id} value={category.slug}>
            {category.name}
          </option>
        ))}
      </select>

      {/* Sort - replaces history */}
      <select
        value={filters.sort}
        onChange={(e) => updateFilter('sort', e.target.value)}
        className="rounded-md border-gray-300"
      >
        <option value="newest">Newest</option>
        <option value="price_asc">Price: Low to High</option>
        <option value="price_desc">Price: High to Low</option>
        <option value="popular">Most Popular</option>
      </select>

      {/* Price range - replaces history */}
      <div className="flex gap-2">
        <input
          type="number"
          placeholder="Min"
          value={filters.min_price}
          onChange={(e) => updateFilter('min_price', e.target.value)}
        />
        <input
          type="number"
          placeholder="Max"
          value={filters.max_price}
          onChange={(e) => updateFilter('max_price', e.target.value)}
        />
      </div>

      {/* Clear filters - adds to history */}
      <button onClick={clearFilters} className="text-blue-600 hover:underline">
        Clear All Filters
      </button>

      {/* Product grid */}
      <div className="grid grid-cols-3 gap-4">
        {products.data.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>

      {/* Pagination - adds to history (intentional navigation). The page links must
          carry the filters: ->withQueryString() in Laravel PHP, .with_query_string()
          or .appends(&filters) in Laravel for Rust, .WithQueryString() or .Appends(...)
          in Laravel for Go */}
      <div className="flex gap-2">
        {products.links.map((link, index) =>
          // url is null for a disabled Previous/Next and for "..." gaps: not clickable
          link.url ? (
            <Link
              key={index}
              href={link.url}
              replace={false} // Pagination SHOULD add history
              className={link.active ? 'font-bold' : ''}
            >
              {labelText(link.label)}
            </Link>
          ) : (
            <span key={index}>{labelText(link.label)}</span>
          )
        )}
      </div>
    </div>
  );
}

// Tab navigation - replace history for tab switches
function TabbedContent({ activeTab }: { activeTab: string }) {
  const switchTab = (tab: string) => {
    router.get(
      route('content.show'),
      { tab },
      {
        replace: true,        // Tab switches replace history
        preserveState: true,
      }
    );
  };

  return (
    <div>
      <div className="flex border-b">
        {['overview', 'details', 'reviews'].map((tab) => (
          <button
            key={tab}
            onClick={() => switchTab(tab)}
            className={activeTab === tab ? 'border-b-2 border-blue-500' : ''}
          >
            {tab}
          </button>
        ))}
      </div>
    </div>
  );
}
```

## Why

Using replace for history management provides:

1. **Clean History**: Back button takes users to logical previous pages
2. **Filter UX**: Multiple filter changes don't pollute browser history
3. **Search Experience**: Typing in search doesn't create dozens of history entries
4. **Intentional Actions**: Use push (default) for deliberate navigation actions
5. **Tab Navigation**: Switching tabs shouldn't add to history stack
6. **Performance**: Fewer history entries means less memory usage
7. **User Expectations**: History behaves like traditional websites
