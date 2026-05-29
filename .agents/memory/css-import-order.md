---
name: CSS import order with Tailwind
description: Google Fonts @import url() must come before @import "tailwindcss" in index.css
---

When using `@import "tailwindcss"` (Tailwind v4 PostCSS), any external `@import url(...)` must be placed **before** it, not after. PostCSS processes the Tailwind import first, and CSS rules require `@import` statements to precede all other statements.

**Why:** PostCSS/Tailwind v4's `@import "tailwindcss"` inlines CSS layers. After that point, any `@import` in the same file violates the CSS spec (only `@charset` or empty `@layer` can precede `@import`).

**How to apply:** Always put Google Fonts / other external URL imports at line 1 of `index.css`, then `@import "tailwindcss"` on line 2.
