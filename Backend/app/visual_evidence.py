"""Capture actual browser viewports with the current interaction highlighted."""
import hashlib
import os
import tempfile
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError


READINESS = """() => {
    const visible = el => {
        const r = el.getBoundingClientRect(), s = getComputedStyle(el);
        return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight &&
            r.right > 0 && r.left < innerWidth && s.visibility !== 'hidden' && s.display !== 'none';
    };
    const images = [...document.images].filter(visible);
    return {content: !!document.body && (document.body.innerText.trim().length > 0 || images.length > 0),
        images_ready: images.every(img => img.complete && img.naturalWidth > 0),
        pending_images: images.filter(img => !img.complete || !img.naturalWidth).length,
        fonts_ready: !document.fonts || document.fonts.status === 'loaded',
        busy: [...document.querySelectorAll('[aria-busy="true"], [data-loading="true"], .skeleton, .loading-skeleton')].some(visible)};
}"""


def wait_for_capture(page, timeout=8000):
    """Bounded viewport readiness; timeout is a capture limitation, not a defect."""
    timed_out = False
    try:
        page.wait_for_function('() => { const s = (' + READINESS + ')(); return s.content && s.images_ready && s.fonts_ready && !s.busy; }', timeout=timeout)
    except PlaywrightTimeoutError:
        timed_out = True
    status = page.evaluate(READINESS)
    return dict(status, timed_out=timed_out,
                ready=not timed_out and status['content'] and status['images_ready'] and status['fonts_ready'] and not status['busy'],
                scope='Viewport images, fonts and common loading indicators; CSS backgrounds and offscreen content are not verified.')


def capture_step(page, folder, step, phase, target=None, metadata=None):
    filename = f'step-{step}-{phase}.png'
    directory = folder / 'evidence'
    directory.mkdir(exist_ok=True)
    try:
        readiness = wait_for_capture(page)
    except Exception as exc:
        readiness = dict(ready=False, readiness_error=type(exc).__name__)
    if metadata is not None:
        metadata.update(readiness)
        try:
            title, url = page.title(), page.url
            if isinstance(title, str) and isinstance(url, str):
                metadata.update(title=title, url=url)
        except Exception as exc:
            metadata['title_error'] = type(exc).__name__
    marked = False
    original = None
    try:
        if target is not None:
            try:
                original = target.evaluate("el => el.getAttribute('style')")
                target.evaluate("el => { el.style.outline = '4px solid #f59e0b'; el.style.outlineOffset = '4px'; }")
                marked = True
            except Exception:
                pass  # A navigation can detach the previous target.
        for attempt in range(3):
            try:
                image = page.screenshot(type='png', animations='disabled', full_page=False,
                    timeout=3000, mask=[page.locator('input[type="password"], input[type="file"]')])
                if not isinstance(image, bytes) or not image.startswith(b'\x89PNG\r\n\x1a\n') or not image.endswith(b'IEND\xaeB`\x82'):
                    raise ValueError('Incomplete PNG capture')
                break
            except Exception:
                if attempt == 2 or page.is_closed() is True:
                    raise
                page.wait_for_timeout(200 * (attempt + 1))
        # Publish only a complete frame. Never replace it with a different step's image.
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
            try:
                tmp.write(image)
                tmp.flush()
                os.fsync(tmp.fileno())
            except BaseException:
                tmp.close()
                os.unlink(tmp.name)
                raise
        try:
            os.replace(tmp.name, directory / filename)
        finally:
            if os.path.exists(tmp.name):
                os.unlink(tmp.name)
        if metadata is not None:
            metadata['attempts'] = attempt + 1
            metadata['sha256'] = hashlib.sha256(image).hexdigest()
        return filename
    finally:
        if marked:
            try:
                target.evaluate("(el, value) => value === null ? el.removeAttribute('style') : el.setAttribute('style', value)", original)
            except Exception:
                pass
