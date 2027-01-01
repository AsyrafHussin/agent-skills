---
title: Build Assets Before the Binary, and Never Ship public/hot
impact: MEDIUM
impactDescription: Prevents production pages that load scripts from a Vite dev server or an empty CDN, unstyled pages, and stale assets after a rebuild
tags: laravel-go, vite, assets, deployment, inertia, ssr
---

## Build Assets Before the Binary, and Never Ship public/hot

**Impact: MEDIUM (Prevents production pages that load scripts from a Vite dev server or an empty CDN, unstyled pages, and stale assets after a rebuild)**

## Why It Matters

- **A leftover `public/hot` switches every page to the dev server**: the `vite` package's own description says "While the development server runs, it writes its URL to public/hot, and [Vite.Tags] loads entry points directly from that server". Nothing checks the environment: a `hot` file copied to a server (by `rsync`, or a `COPY public/` in a container build) makes production pages load scripts from `http://localhost:5173`, which fails for every visitor. New apps list `/public/hot` in `.gitignore`, which protects git deploys only
- **Build in order**: "Build your frontend assets first, then the binary". "Until you run `npm run build` or start the development server, `vite` writes an HTML comment in place of the tags and logs a warning", so a forgotten build is an unstyled site, not an error
- **Restart after rebuilding**: "Outside debug mode, Laravel reads the manifest only once, so restart your application after you rebuild"
- **`ASSET_URL` moves every script to the CDN**: "If your environment sets `ASSET_URL`, your pages now load their built Vite assets from that URL" (since 0.7.0; earlier versions ignored it at runtime). "To serve your Vite build from a CDN, set `ASSET_URL` both where you run `npm run build` and where your application runs", then "upload `public/build` to the CDN as `/build`, and keep the manifest on your server too". A server that inherited `ASSET_URL` from an old `.env`, with nothing uploaded, serves pages whose scripts all fail to load
- **Server-side rendering has its own build**: "If you use Inertia's server-side rendering, build with `npm run build:ssr` instead, and set `INERTIA_SSR=true` in your production environment"
- **Tested on go.laravel.com v0.7.0**: with a `public/hot` file containing `http://localhost:5173`, an Inertia page loaded `http://localhost:5173/@vite/client`; without it, the page did not reference the dev server; with `ASSET_URL=https://cdn.example.com`, the page loaded its entry script from `https://cdn.example.com/build/assets/`

## Incorrect

```shell
# ❌ Copies public/ as it is on the build machine, hot file included; assets never built
go build -o app .
rsync -a public/ server:/srv/app/public/
```

## Correct

```shell
# ✅ Assets first, then the binary; never ship public/hot; restart so the new manifest is read
npm ci
npm run build                     # npm run build:ssr with INERTIA_SSR=true for SSR
go build -o app .
rsync -a --delete --delete-excluded --exclude hot public/ server:/srv/app/public/   # removes a hot file already there
# with SSR (built with npm run build:ssr), also ship the server bundle:
# rsync -a --delete bootstrap/ssr/ server:/srv/app/bootstrap/ssr/
# with ASSET_URL set (in the build and on the server), upload public/build to the CDN as /build first
# then restart the server process (and the node bootstrap/ssr/app.js process, if used)
```

## Why

- **Production pages load the built, versioned assets**, never a developer's machine
- **Add a deploy check**: fail the deploy if `public/hot` exists in the artifact, and if `public/build/manifest.json` (or `public/build/.vite/manifest.json`) does not

Reference: `<docs>/deployment.md` (Building for production, What goes on the server) · `<docs>/vite.md` (Running Vite, Loading your scripts and styles, Serving assets from a CDN) · `<docs>/inertia.md` (Server-side rendering)
