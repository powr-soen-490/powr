# Landing page mockups

Mockups of the public landing page at `/` for U-S #19 ([#230](https://github.com/powr-soen-490/powr/issues/230)). They were designed on a Claude Design canvas ("powr landing page") with the powr design system, and exported as PNG.

| # | Screen | File |
|---|---|---|
| 1 | Landing page, desktop (1440 px) | [01-landing-page-desktop.png](01-landing-page-desktop.png) |
| 2 | Landing page, phone (390 px) | [02-landing-page-mobile.png](02-landing-page-mobile.png) |
| 3 | Hero screenshot: the dashboard with a sample restaurant and mock Toast data | [03-hero-dashboard.png](03-hero-dashboard.png) |
| 4 | Top bar for a signed-in visitor, with the Profile menu open | [04-top-bar-signed-in.png](04-top-bar-signed-in.png) |

## Sections

Sticky top bar, hero, the problem (one sourced stat: ReFED, 2024 data), how it works in 3 steps, 4 feature cards (Release 2 features only), about us, request access form (fields from U-S #20, [#231](https://github.com/powr-soen-490/powr/issues/231)) and footer. French copy comes later; the EN/FR toggle is a placeholder.

## Open items

- John's quote is a placeholder until he gives his written OK.
- The signed-in top bar still shows "Request access", because #230 only swaps "Log in" for "Profile".

## Source

`source/` holds the canvas files: one `.dc.html` per artboard, `canvas.json`, and the two logo SVGs. To export the PNGs again, follow the steps at the top of [`source/export_pngs.py`](source/export_pngs.py).
