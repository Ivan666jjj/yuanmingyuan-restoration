# Changelog

## 2026-12-24
- Added unofficial-project identity strip, About page and unified canonical domain (ymy-restoration.pages.dev).
- Added JSON-LD, Twitter/Open Graph metadata, sitemap hreflang/lastmod, `/llms.txt`, versioned `/api/v1/scenes.json` and single-scene JSON endpoints, RSS feed.
- Added `/visit`, `/start`, `/routes`, `/learn`, `/about`, `/cite`, `/data`, `/accessibility` pages (zh/en).
- AI guide now appends evidence links and official-information boundaries.
- All 107 GLB models served same-origin from Cloudflare Pages with jsDelivr fallback.
- Accessibility/performance: contrast tokens, keyboard controls for the 3D canvas, touch scrolling fix, offscreen hotspot tab indices, reduced-motion carousel stop, eager first-row images, search combobox semantics and focus trap.
- Fixed 37 models whose exported GLB included a hero-only far backdrop (visible as a grey ground with floating pins).

## 2026-12-25 (patch)
- Added strict CSP allowlist and HSTS includeSubDomains on Cloudflare Pages.
- 3D viewer: pause rendering when hidden/out of view, WebGL context-lost fallback message, load progress and slow-network hint, geometry/material/texture disposal.
