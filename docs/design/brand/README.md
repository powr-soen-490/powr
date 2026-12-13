# powr brand identity

## Current brand (Dashboard v3)

From Dashboard v3 on, the whole product uses one brand: the landing page, the sign-in pages, the loading screens and the dashboard. We left the Release 2 look (Prussian Blue and Honey, the Greek key borders, Playfair Display) because the team and our stakeholder found it too heavy on the Greek theme.

### Logo

The logo is a bold, retro, lowercase **powr** wordmark with a small hand-drawn chef's hat on the "p", in forest green. The source files, made with the landing page:

| File | What it is |
|---|---|
| [`powr-logo.svg`](powr-logo.svg) | Full wordmark, vector. Use it in the app and on the web. |
| [`powr-logo.png`](powr-logo.png) | Full wordmark, 3000 x 1855 px. Use it for slides, docs, email and social. |
| [`powr-mark-p.svg`](powr-mark-p.svg) | The "p" with the hat on its own, vector. Use it for the favicon, app icon and avatars. |
| [`powr-mark-p.png`](powr-mark-p.png) | The "p" with the hat, 1097 x 2048 px. |

[`powr-wordmark-original.png`](powr-wordmark-original.png) is the full-size logo: the lowercase **powr** with a chef hat on the P, in forest green on a transparent background. The app uses resized copies from `frontend/src/assets/brand/`:

| File | Use |
|---|---|
| `powr-wordmark-green.png` | Light backgrounds: the sidebar, the sign-in page without a side panel |
| `powr-wordmark-white.png` | Green or dark backgrounds: the sign-in side panel, the sidebar in the dark theme |
| `powr-p-green.png`, `powr-p-white.png` | The P on its own: the loading animation, the app icon, the large faint P on the sign-in panel |
| `powr-owr-white.png` | The rest of the logo, which slides out beside the P at the end of the welcome animation |

The browser and phone icons (`frontend/public/favicon.png`, `apple-touch-icon.png`) are the white P on a forest green square.

### Colours

The tokens are in `frontend/src/styles/tokens.css`. Every text and background pair is checked for WCAG AA in both themes by `tokens.test.ts`.

| Name | Hex | Use |
|---|---|---|
| Forest | `#004736` | Logo, main buttons, links, busy days in charts, dark panels |
| Forest dark | `#00382A` | Button hover |
| Mint | `#9FD8BE` | Highlights on green panels (the sign-in tagline, progress on dark cards) |
| Cream | `#F7F4EC` | Page background (cards stay white) |
| Ink | `#17211C` | Titles and body text |
| Muted | `#56635D` | Secondary text, chart labels |
| Sage | `#A9C7BB` | Usual days in charts |
| Accent green | `#2F8A62` | Bars and progress on light cards |

Red (`#A63A2B`) still means urgent and green (`#2F6B3F`) good news. A warm background (`#F5EBD6`) with brown text marks things that wait on the user.

The dark theme uses the same greens on near-black green backgrounds (`#0E1A16`, cards `#15241F`) with a light mint primary (`#7FD1AA`).

### Font

**Inter** everywhere, with tabular digits for numbers. Big numbers and greetings use a light weight with tight letter spacing; there is no serif any more.

### Animation

Animations explain what changed; they never hold the user up. Pick the tool by the job:

| Job | Tool | Examples |
|---|---|---|
| Hover, press and focus | Plain CSS (`transition`, `:active`) | Buttons, cards, links |
| A component appearing, leaving or changing | [Motion](https://motion.dev) (`motion/react`) | Dashboard pages sliding in, the approve-orders card, the welcome and plug-in screens |
| Moving between the sign-in pages and the Toast connection page | View Transitions, through `withRouteTransition` in `frontend/src/lib/motion.ts` | Log in to Sign up, the curtain into Toast |
| Numbers counting up | `useCountTo` in `frontend/src/lib/useCountTo.ts` | Home's totals, the approve-orders total |

Rules:

- **Short.** Most animations last 150 to 500 ms. A full-screen moment (welcome, plug-in) lasts about a second, and a click or Esc ends it.
- **Never blocking.** Buttons stay usable while something animates, and Esc closes any overlay.
- **Reduced motion.** When the system asks for less motion, `prefersReducedMotion()` (in `frontend/src/lib/motion.ts`) is true: skip the movement and show the end state at once. Motion components check it themselves; CSS animations are listed in the `prefers-reduced-motion` block of `frontend/src/styles/motion.css`. In tests (no `matchMedia`) motion counts as reduced, so a test that checks an animation stubs `matchMedia`.

---

## Release 2 brand (Dashboard v2, replaced)

[`POWR-UI-improvements-and-brand-identity.pdf`](POWR-UI-improvements-and-brand-identity.pdf) is the team's proposal for the Dashboard v2 design meeting ([#190](https://github.com/powr-soen-490/powr/issues/190)). It covers:

- **Why change:** 9 problems with the Release 1 dashboard (text-only menu, hidden POS sync status, alerts that all look the same, KPI cards without context, a chart with no scale or message, and more).
- **What we will change:** the v2 dashboard, problem by problem, plus a dark mode.
- **Brand rules:** colours, fonts, logo, pictures and how we write.
- **Icons:** a comparison of Phosphor, Hugeicons, Tabler, Iconoir, Untitled UI and Lucide, and a proposal to switch to Phosphor.
- **Animations and states:** allowed animations, plus loading, sync-failed and empty screens.
- **Other pages:** what to keep, change or remove on Orders, Forecast, Menu mapping, Inventory, Vendors, Settings and Login.
- **Decisions** for the meeting (In / Later / Out) and next steps.
- **Inspiration:** palette, logo, mood board and reference dashboards.

The hi-fi mockups that apply this proposal are in [`../mockups/dashboard/v2/`](../mockups/dashboard/v2/).

### Logo (v2)

[`powr-logo-original.png`](powr-logo-original.png) is the Release 2 logo (white letters and chef hat, gold swoosh and bars). The app no longer uses it.

### Brand colours (v2)

| Name | Hex | Use |
|---|---|---|
| Prussian Blue | `#14233A` | Left menu, titles, body text |
| Parchment | `#FAF7F1` | Page background (cards stay white) |
| Steel Azure | `#2A4A9B` | Main buttons, links, chart bars |
| Honey Bronze | `#D9A94F` | Details only: active page line, badges, bars. Never text on a light background |
| Blue Slate | `#566174` | Secondary text, chart labels |
| Turf Green | `#2F6B3F` | Good news: synced, going up, waste avoided |
| Brick Red | `#A63A2B` | Urgent alerts, items running out |

Fonts: **Playfair Display** for page titles, **Montserrat** for everything else, with tabular digits for numbers.

> Note: the colour table in the PDF lists the main blue as "Baltic Blue `#2A5A9B`". The palette image in the same PDF and the mockups use `#2A4A9B`, which is the value to build with.
