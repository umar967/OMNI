# Milestone 5 · Isolated starting-page inspection

## Use

In Testing Deck, select **Live persona session**, enter the final URL of an authorized staging page containing synthetic data, and optionally enter a broad brief such as “Test shopping for beard oils”. Confirm authorization and choose **Inspect website**. Expand the available choices by restoring the original brief if necessary. **Suggest tasks** remains available without opening the target. No Gemini key is needed for either planning operation.

The existing local OMNI dashboard sends the URL, authorization confirmation and optional objective to the authenticated engineer route POST /api/tasks/inspect. The browser inspector receives only the URL. The browser and target site are the only runtime dependencies beyond Python, Playwright and OMNI's local code. No external analysis service, model, website-specific API adapter or dataset is needed.

For an independent local inspection, from the repository root with the project environment active and an authorized local fixture running, use:

```powershell
python -c "import asyncio; from Backend.capabilities import inspect_site; print(asyncio.run(inspect_site('http://127.0.0.1:5173/')))"
```

## Evidence and selection

The browser reads visible rendered DOM structures, including content below the fold. It reports only positive integer counts from a fixed vocabulary, a blocked request count, truncation and version. No page text, input values, screenshots, HTML, URLs, discovered names, prices, selectors or handles are returned as evidence.

Examples include search inputs, navigation, forms, product cards, prices, cart controls, filters, returns links, video sources, rating and duration indicators, flight fields and fares. A same-currency comparison signal requires at least two distinct rendered cards with detected prices sharing a currency token. The token does not resolve ambiguous currency symbols. The inspection does not establish that products match the requested topic, that offers are comparable, that seats are available or that controls work.

The original provider-free library generates the candidates from the developer's objective alone. All 18 templates have an explicit mapping to signal names. Within the existing candidate set, OMNI places **observed** signal groups first, **partial** groups second and **unknown** groups last. Original dataset order is preserved within each group. These labels refer to signals only. No candidates disappear. A single page cannot prove site-wide absence. Specific instructions remain unchanged. There is no automatic task dispatch.

## Isolation and safety

- Each inspection starts and closes its own headless Chrome process and nonpersistent context. It receives no saved browser state. There is no persistent scan cache.
- No links are followed and no clicks, typing, form submissions, scrolls or media operations are issued. The inspection intercepts requests before the initial navigation. It permits a bounded set of same-origin GET/HEAD resources, blocks redirects, additional document navigation, WebSockets, service workers and downloads, and enforces OMNI_PILOT_ORIGIN when configured. Supply the direct URL after any normal redirects.
- The library response and signal counts stay in the developer's temporary deck state. Plan creation sends the selected template ID and original brief through the existing library selection flow. The server reconstructs the selected task without inspection data. The persona receives its ordinary goal and only its own permitted observations and history. The live runner still opens a separate browser. No scan is counted as a persona interaction or task-verification result.
- This is a local tool for authorized test environments. A page load can itself change server state or trigger analytics. An origin check does not provide network sandboxing. Use an isolated staging environment and configure the pilot origin. Never use real customer data.

## Limits and testing

One starting document, 1366 × 768, up to 2,000 matching DOM candidates, 120 intercepted requests, 800 ms settling after DOMContentLoaded, 10 s browser launch timeout, 15 s inspection timeout and two simultaneous inspections per process. Browser startup and cleanup add overhead. English labels and common DOM conventions are heuristic. Client-side rendering, cross-origin assets, iframes, shadow roots, occlusion, custom widgets and login walls can hide capabilities. A failed scan leaves manual planning available.

Run the local Chrome fixtures and mocked-provider dashboard flow:

```powershell
python -m unittest Backend.tests.test_capabilities Backend.tests.test_engineer_pilot.PilotTests.test_dashboard_journey
```

The tests check structure, delayed changes, duplicates, mixed currencies, hidden elements, request boundaries, redirect blocking, fresh storage, preservation of the original task set and exclusion of inspection-only markers from persona requests. They do not establish detector accuracy on arbitrary websites.
