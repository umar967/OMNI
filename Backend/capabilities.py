"""Developer-only inspection. Never reuse the inspection browser or export page content."""
import asyncio
from contextlib import suppress
import ipaddress
import os
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, Error

from Backend.action_safety import same_origin

from Backend import public_browser
_slots = BoundedSemaphore(2)

SIGNALS = (
    'search', 'products', 'priced_products', 'same_currency_options', 'cart', 'add_to_cart',
    'price_filter', 'sort', 'returns_link', 'details_link', 'video', 'play_control',
    'video_titles', 'ratings', 'duration', 'flight_search', 'date_input', 'flight_options',
    'priced_flights', 'same_currency_fares', 'cancellation_link', 'forms', 'login', 'navigation',
)

# Structural hints only. None of these checks prove actionability or an outcome.
REQUIREMENTS = {
    'general.discover': ('search',),
    'general.browse': ('navigation',),
    'general.details': ('details_link',),
    'shopping.discover': ('priced_products',),
    'shopping.compare': ('same_currency_options',),
    'shopping.browse': ('products',),
    'shopping.returns': ('returns_link',),
    'shopping.cart': ('products', 'add_to_cart'),
    'shopping.details': ('products', 'details_link'),
    'shopping.filter': ('products', 'price_filter'),
    'entertainment.discover': ('video_titles',),
    'entertainment.browse': ('video_titles',),
    'entertainment.play': ('video',),
    'entertainment.details': ('video_titles', 'duration'),
    'entertainment.find-play': ('search', 'video'),
    'entertainment.rating': ('video_titles', 'ratings'),
    'travel.discover': ('priced_flights',),
    'travel.compare': ('same_currency_fares',),
    'travel.browse': ('flight_options', 'date_input'),
    'travel.terms': ('cancellation_link',),
    'travel.select': ('priced_flights',),
}


def prioritize(library, inspection):
    """Stable grouping preserves dataset order and never changes a goal or removes it."""
    seen = inspection['signals']
    choices = []
    for candidate in library['suggestions']:
        needed = REQUIREMENTS.get(candidate['id'], ())
        found = [k for k in needed if seen.get(k)]
        missing = [k for k in needed if not seen.get(k)]
        status = 'unknown' if not found else 'partial' if missing else 'observed'
        choices.append(dict(candidate, evidence=dict(status=status, observed=found, unknown=missing)))
    choices.sort(key=lambda c: ('observed', 'partial', 'unknown').index(c['evidence']['status']))
    return dict(library, inspection=inspection, suggestions=choices)


def browser_options(headless=True):
    if public_browser.enabled():
        return public_browser.launch()
    if os.getenv('OMNI_CONTAINER_PILOT') == '1':
        return dict(headless=True, chromium_sandbox=True)
    return dict(channel='chrome',headless=headless)


def validate_target(url):
    parts = urlsplit(url)
    allowed = os.getenv('OMNI_PILOT_ORIGIN')
    if (parts.scheme not in ('http','https') or not parts.hostname or parts.username is not None
            or parts.password is not None or '\\' in url or any(c.isspace() for c in url)
            or parts.port in (0, 8000) or (allowed and not same_origin(url, allowed))):
        raise ValueError('Use an authorized HTTP(S) staging URL within the configured pilot origin.')
    try:
        address = ipaddress.ip_address(parts.hostname)
    except ValueError:
        return
    if address.is_link_local or address.is_unspecified or address.is_multicast:
        raise ValueError('Use a staging website or a local test fixture.')


async def _read(browser, url):
    reader = await asyncio.to_thread(public_browser.Reader, url, 15) if public_browser.enabled() else None
    async with await browser.new_context(service_workers='block', accept_downloads=False,
                                         viewport={'width':1366, 'height':768}) as context:
        page = await context.new_page()
        context.on('page', lambda popup: popup.close())
        await context.route_web_socket('**/*', lambda ws: ws.close())
        counts = dict(requests=0, blocked=0)

        async def serve(route):
            req = route.request
            counts['requests'] += 1
            if (counts['requests'] > 120 or req.method not in ('GET','HEAD') or
                    (not reader and not same_origin(req.url, url)) or
                    req.resource_type not in ('document','stylesheet','script','xhr','fetch','image','font')
                    or (req.is_navigation_request() and
                        (req.frame != page.main_frame or counts['requests'] != 1))):
                counts['blocked'] += 1
                return await route.abort()
            if reader:
                try:
                    reply = await asyncio.to_thread(reader.request, req)
                    return await route.fulfill(**reply)
                except Exception:
                    counts['blocked'] += 1
                    return await route.abort()
            # route.continue_ can follow redirects outside the interception callback.
            response = await route.fetch(max_redirects=0, timeout=6000)
            try:
                if 300 <= response.status < 400:
                    counts['blocked'] += 1
                    return await route.abort()
                await route.fulfill(response=response)
            finally:
                await response.dispose()

        async def guard(route):
            try:
                await serve(route)
            except Error:
                # Failed subresources cannot relax the guard or expose a request URL.
                counts['blocked'] += 1
                with suppress(Error):
                    await route.abort()

        await context.route('**/*', guard)
        response = await page.goto(url, wait_until='domcontentloaded', timeout=10000)
        if not response or not response.ok:
            raise ValueError('The staging page did not return a successful document.')
        await page.wait_for_timeout(800)
        if not same_origin(page.url, url):
            raise ValueError('Inspection left the authorized origin.')
        raw = await page.evaluate(Path(__file__).with_name('capability_signals.js').read_text(encoding='utf8'))
        signals = {k: v for k in SIGNALS if type(v := raw.get(k)) is int and 0 < v <= 2000}
        return dict(version='page-signals-1', signals=signals, blocked=counts['blocked'],
                    truncated=raw.get('truncated') is True)


async def inspect_site(url):
    validate_target(url)
    slots = public_browser.slot if public_browser.enabled() else _slots
    if not slots.acquire(blocking=False):
        raise RuntimeError('Inspection is busy. Try again when another scan finishes.')
    try:
        async with async_playwright() as pw:
            async with await pw.chromium.launch(**browser_options(), timeout=10000) as browser:
                return await asyncio.wait_for(_read(browser, url), timeout=15)
    except (Error, asyncio.TimeoutError, ValueError, AttributeError):
        raise RuntimeError('Inspection unavailable. Check Chrome and the direct staging URL. You can still suggest tasks without inspection.') from None
    finally:
        slots.release()
