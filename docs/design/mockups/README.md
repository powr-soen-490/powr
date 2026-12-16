# POWR hi-fi mockups

High-fidelity mockups of the POWR web app, one folder per feature and version. They show Mykonos Grill's data as the example restaurant.

| Folder | What it holds | User story |
|---|---|---|
| [`dashboard/v2/`](dashboard/v2/) | Release 2 dashboard (Dashboard v2), designed in Canva. Replaced by v3. | See [Dashboard v2](#dashboard-v2) |
| [`dashboard/v3/`](dashboard/v3/) | Current dashboard (Dashboard v3), in the current brand | See [Dashboard v3](#dashboard-v3) |
| [`landing-page/`](landing-page/) | Landing page (desktop, phone, signed-in top bar) | [#230](https://github.com/powr-soen-490/powr/issues/230), U-S #19 |
| [`onboarding/v1/`](onboarding/v1/) | Owner onboarding v1: the 7 setup steps, their states, and mobile screens | [#218](https://github.com/powr-soen-490/powr/issues/218), U-S #24 |

## Dashboard v2

Designed in Canva ("Mockups - POWR", [view in Canva](https://www.canva.com/d/hZ3DfgDPUiAvLcl)) and exported as PNG at 1440 px wide. They build on the rough sketches in [`../sketches/`](../sketches/), the design foundations in [`../foundations/`](../foundations/), and the Release 2 brand and UI proposal in [`../brand/`](../brand/).

| # | Screen | User story | File |
|---|---|---|---|
| 1 | Home (dashboard) | [#119](https://github.com/powr-soen-490/powr/issues/119) | [01-home.png](dashboard/v2/01-home.png) |
| 2 | Home, earlier version (kept to show how the design changed) | [#119](https://github.com/powr-soen-490/powr/issues/119) | [02-home-earlier-version.png](dashboard/v2/02-home-earlier-version.png) |
| 3 | Recommended orders | [#121](https://github.com/powr-soen-490/powr/issues/121), U-S #10 | [03-recommended-orders.png](dashboard/v2/03-recommended-orders.png) |
| 4 | Forecast | [#120](https://github.com/powr-soen-490/powr/issues/120), U-S #7 | [04-forecast.png](dashboard/v2/04-forecast.png) |
| 5 | Inventory & vendors | [#124](https://github.com/powr-soen-490/powr/issues/124), U-S #8 | [05-inventory-and-vendors.png](dashboard/v2/05-inventory-and-vendors.png) |
| 6 | Menu mapping | [#123](https://github.com/powr-soen-490/powr/issues/123), U-S #5 | [06-menu-mapping.png](dashboard/v2/06-menu-mapping.png) |
| 7 | Settings | [#122](https://github.com/powr-soen-490/powr/issues/122) | [07-settings.png](dashboard/v2/07-settings.png) |
| 8 | Log in | [#125](https://github.com/powr-soen-490/powr/issues/125), U-S #1 | [08-login.png](dashboard/v2/08-login.png) |
| 9 | Sign up (step 1 of 3) | [#125](https://github.com/powr-soen-490/powr/issues/125), U-S #1 | [09-sign-up.png](dashboard/v2/09-sign-up.png) |
| 10 | Toast connection (step 2 of 3) | [#49](https://github.com/powr-soen-490/powr/issues/49), U-S #3 | [10-toast-connection.png](dashboard/v2/10-toast-connection.png) |

### What the mockups show

- **Home:** what needs attention first (ingredients running out, orders to approve, unmapped dishes), and how POWR is doing: waste and cost avoided, forecast accuracy, food cost, ordered vs. used.
- **Recommended orders:** one order per supplier, built from the 14-day forecast and stock on hand. Each line says why, the manager can change any quantity, and nothing is sent until the order is approved.
- **Forecast:** ingredients that will run out this week, a daily usage chart, and when to reorder.
- **Inventory & vendors:** stock, pack sizes, prices and delivery times per vendor, with items missing details flagged.
- **Menu mapping:** dishes from Toast sorted by sales so the best sellers are mapped first, ingredients per order, and Toast modifiers ("no onions") linked to ingredients.
- **Settings:** restaurant and account, units (metric or US), light or dark theme, and email notifications.
- **Log in, sign up and Toast connection:** a three-step onboarding: create the account, connect Toast, map the best sellers.

### Stakeholder feedback

From the Release 1 walkthrough with John (Mykonos Grill, Nov 17, 2026):
- Menu mapping: items like soda don't need mapping. Shown: Toast extras such as "Add fountain soda" can be marked "Not an ingredient".
- Recommended orders: compare each order with previous ones (price change in %). Not in these mockups yet; planned for U-S #10.
- Notifications: tell him when an ingredient's price drops. Not in these mockups yet (Settings only has "Orders to approve", "Running low" and "Monday summary"); not yet in a user story, fits epic #14 Alerts & ordering calendar ([#110](https://github.com/powr-soen-490/powr/issues/110)).
- Menu mapping: sub-recipes for homemade items such as feta and tzatziki. Not in these mockups yet; planned for U-S #5.

To update these images, edit the Canva design, export each page as PNG, and replace the files in [`dashboard/v2/`](dashboard/v2/) with the same names.

## Dashboard v3

The current dashboard, in the brand described in [`../brand/`](../brand/) (Current brand, Dashboard v3).

| # | Screen | File |
|---|---|---|
| 1 | Home (approved mockup) | [01-home-mockup-approved.png](dashboard/v3/01-home-mockup-approved.png) |
| 2 | Log in | [02-login.png](dashboard/v3/02-login.png) |
| 3 | Home, light theme | [03-home-light.png](dashboard/v3/03-home-light.png) |
| 4 | Home, dark theme | [04-home-dark.png](dashboard/v3/04-home-dark.png) |
| 5 | Forecast | [05-forecast.png](dashboard/v3/05-forecast.png) |
| 6 | Recommended orders | [06-recommended-orders.png](dashboard/v3/06-recommended-orders.png) |
| 7 | Vendors | [07-vendors.png](dashboard/v3/07-vendors.png) |
| 8 | Settings | [08-settings.png](dashboard/v3/08-settings.png) |

## Onboarding v1

The owner's first setup, from the invite email to the first forecast, in the Dashboard v3 brand ([#218](https://github.com/powr-soen-490/powr/issues/218), [#223](https://github.com/powr-soen-490/powr/issues/223)). Designed with Claude Design, original mockups are available [here](https://claude.ai/artifact/PaorGXraCWoHrCAh7e5qL9#page-227cd962ddd2). The file names group the screens:

- `00`–`61`: the desktop flow, from the invite email through steps 1 to 7, with the setup checklist, a locked page, the kitchen manager's waiting page and the step 1 edge cases.
- `s0`–`s7`: the loading, Needs attention and done states of each step, and the checklist and banner states.
- `m01`–`m60`: the mobile versions of the main screens.
