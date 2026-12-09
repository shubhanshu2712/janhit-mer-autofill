"""Live Playwright DOM & script inspector for Janhit UP MER portal.

Used to capture the unredacted HTML, hidden Page 2 controls, and inline <script>
handlers directly from Chrome so automation selectors are 100% verified.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Callable

from playwright.async_api import async_playwright, Page

from app.config import (
    DATA_DIR,
    INSPECT_DIR,
    LOGIN_URL,
    MER_FORM_URL,
    MER_INSTRUCTIONS_URL,
    MER_LIST_URL,
)

CHROME_PROFILE_DIR = DATA_DIR / "chrome_profile"


def _log(cb: Callable[[str], None] | None, msg: str) -> None:
    if cb:
        cb(msg)


async def wait_until_logged_in(page: Page, timeout_seconds: int = 300, log_cb=None) -> bool:
    """Wait while user solves the login CAPTCHA and reaches an authenticated route."""
    deadline = asyncio.get_event_loop().time() + timeout_seconds
    while asyncio.get_event_loop().time() < deadline:
        url = page.url.lower()
        if "/online/" in url and "account/logout" not in url and not url.rstrip("/").endswith("/online"):
            # Confirm login link is not present and sidebar/dashboard loaded
            has_login_btn = await page.locator("input[name*='Captcha' i], img[src*='Captcha' i]").count()
            if has_login_btn == 0:
                return True
        await asyncio.sleep(1.0)
    _log(log_cb, "Timed out waiting for portal login.")
    return False


async def inspect_mer_portal(
    mobile: str = "",
    password: str = "",
    log_cb: Callable[[str], None] | None = None,
) -> Path:
    """Launch visible Chrome, pause for user CAPTCHA login, and dump MER DOM + scripts."""
    INSPECT_DIR.mkdir(parents=True, exist_ok=True)
    CHROME_PROFILE_DIR.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(CHROME_PROFILE_DIR),
            channel="chrome",
            headless=False,
            viewport={"width": 1280, "height": 860},
        )
        page = context.pages[0] if context.pages else await context.new_page()

        try:
            _log(log_cb, f"Opening {LOGIN_URL} ...")
            await page.goto(MER_FORM_URL, wait_until="domcontentloaded", timeout=60000)

            if "account/logout" in page.url.lower() or page.url.rstrip("/").endswith("/online"):
                await page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60000)

            # Check if login screen is shown
            captcha_count = await page.locator("input[name*='Captcha' i], input[id*='Captcha' i]").count()
            if captcha_count > 0:
                if mobile:
                    mob_loc = page.locator("input[type='text']").first
                    if await mob_loc.is_visible():
                        await mob_loc.fill(mobile)
                if password:
                    pwd_loc = page.locator("input[type='password']").first
                    if await pwd_loc.is_visible():
                        await pwd_loc.fill(password)

                _log(log_cb, "CAPTCHA_REQUIRED: Please enter the CAPTCHA in Chrome and click Login.")
                ok = await wait_until_logged_in(page, timeout_seconds=300, log_cb=log_cb)
                if not ok:
                    raise TimeoutError("User did not complete login within 5 minutes.")

            _log(log_cb, "Authenticated! Navigating to RegistrationInstructions & MERRegistration_New...")
            await page.goto(MER_INSTRUCTIONS_URL, wait_until="domcontentloaded", timeout=60000)
            await page.goto(MER_FORM_URL, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(1500)

            raw_html = await page.content()
            (INSPECT_DIR / "MERRegistration_New.html").write_text(raw_html, encoding="utf-8")

            # Extract complete unredacted DOM metadata and all inline scripts
            schema_dump = await page.evaluate(
                """() => {
                    const frm = document.querySelector('#frmdata');
                    const scripts = Array.from(document.querySelectorAll('script')).map((s, idx) => ({
                        index: idx,
                        src: s.getAttribute('src') || null,
                        text: s.getAttribute('src') ? null : (s.textContent || '')
                    }));

                    const fields = Array.from(document.querySelectorAll('#frmdata input, #frmdata select, #frmdata textarea, #frmdata button')).map((el, idx) => {
                        const tag = el.tagName.toLowerCase();
                        const fg = el.closest('.form-group, td, tr, div');
                        const lbl = fg ? (fg.querySelector('label')?.innerText || '') : '';
                        const opts = tag === 'select'
                            ? Array.from(el.options).slice(0, 60).map(o => ({ value: o.value, text: o.textContent.trim() }))
                            : null;
                        const sec = el.closest('section');
                        return {
                            index: idx,
                            tag,
                            type: el.getAttribute('type') || null,
                            id: el.id || null,
                            name: el.getAttribute('name') || null,
                            value: el.value || null,
                            className: el.className || null,
                            onchange: el.getAttribute('onchange') || null,
                            onclick: el.getAttribute('onclick') || null,
                            placeholder: el.getAttribute('placeholder') || null,
                            maxlength: el.getAttribute('maxlength') || null,
                            sectionId: sec ? (sec.id || 'section_' + Array.from(document.querySelectorAll('#frmdata section')).indexOf(sec)) : null,
                            visible: !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length),
                            label: lbl.replace(/\\s+/g, ' ').trim(),
                            optionsCount: tag === 'select' ? el.options.length : null,
                            optionsSample: opts
                        };
                    });

                    const sections = Array.from(document.querySelectorAll('#frmdata section, #frmdata > .row > div')).map((s, idx) => ({
                        index: idx,
                        tag: s.tagName.toLowerCase(),
                        id: s.id || null,
                        className: s.className || null,
                        style: s.getAttribute('style') || null,
                        headings: Array.from(s.querySelectorAll('h2, h3, h4, h5')).map(h => h.textContent.replace(/\\s+/g, ' ').trim()),
                        tables: Array.from(s.querySelectorAll('table')).map(t => ({
                            id: t.id || null,
                            className: t.className || null,
                            tbodyId: t.querySelector('tbody')?.id || null,
                            headers: Array.from(t.querySelectorAll('th')).map(th => th.textContent.replace(/\\s+/g, ' ').trim())
                        }))
                    }));

                    return {
                        url: location.href,
                        title: document.title,
                        formAction: frm ? frm.getAttribute('action') : null,
                        sections,
                        fieldsCount: fields.length,
                        fields,
                        scripts
                    };
                }"""
            )

            out_json = INSPECT_DIR / "mer_registration_schema.json"
            out_json.write_text(json.dumps(schema_dump, indent=2, ensure_ascii=False), encoding="utf-8")
            _log(log_cb, f"Saved {schema_dump['fieldsCount']} form controls and {len(schema_dump['scripts'])} scripts to {out_json}")

            # Also inspect ViewMERList for any existing links/status
            await page.goto(MER_LIST_URL, wait_until="domcontentloaded", timeout=60000)
            (INSPECT_DIR / "ViewMERList.html").write_text(await page.content(), encoding="utf-8")

            return out_json
        finally:
            await context.close()
