"""A real, visible browser driven on your own laptop (Playwright).

* Uses a persistent profile in data/browser_profile, so if you log in to IndiaMART / JustDial once
  (by hand, with your own account) the session is remembered.
* Prefers the Microsoft Edge or Google Chrome already installed on your computer, so no extra download.
* Never tries to defeat CAPTCHAs: if a site shows one, the job pauses and asks you to solve it yourself.
"""
import os
import random
import time

from core import db

PROFILE_DIR = os.path.join(db.DATA_DIR, "browser_profile")

CAPTCHA_MARKERS = ("unusual traffic", "are you a robot", "verify you are human", "captcha", "recaptcha",
                   "access denied", "please verify", "security check", "too many requests")


class BrowserUnavailable(Exception):
    pass


class Browser:
    def __init__(self, ctx=None):
        self.ctx = ctx
        self.place = {}  # {"label": search text, "city": canonical city, "country": country} of the current search
        self.cfg = db.get_setting("scraper", {}) or {}
        self.headless = bool(self.cfg.get("headless", False))
        self._pw = None
        self.context = None
        self.page = None

    # ---------------------------------------------------------------- lifecycle
    def __enter__(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise BrowserUnavailable("Playwright is not installed. Run: pip install playwright")
        self._pw = sync_playwright().start()
        os.makedirs(PROFILE_DIR, exist_ok=True)
        pref = self.cfg.get("browser_channel") or "auto"
        channels = [pref] if pref not in ("auto", "") else ["msedge", "chrome", None]
        if None not in channels:
            channels.append(None)
        last = None
        for ch in channels:
            try:
                kw = dict(user_data_dir=PROFILE_DIR, headless=self.headless, viewport={"width": 1366, "height": 860},
                          locale="en-IN", timezone_id="Asia/Kolkata")
                if ch:
                    kw["channel"] = ch
                self.context = self._pw.chromium.launch_persistent_context(**kw)
                break
            except Exception as e:  # channel not installed → try next
                last = e
                self.context = None
        if not self.context:
            self._pw.stop()
            raise BrowserUnavailable(
                "Could not start a browser. Install Chrome or Edge, or run: python -m playwright install chromium\n"
                f"Details: {last}")
        self.context.set_default_timeout(25000)
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        return self

    def __exit__(self, *a):
        try:
            if self.context:
                self.context.close()
        finally:
            if self._pw:
                self._pw.stop()

    # ---------------------------------------------------------------- helpers
    def hint(self, label=None):
        """(city, country, state) to stamp on leads found by the current search."""
        p = self.place or {}
        return (p.get("city") or label or None), (p.get("country") or None), (p.get("state") or None)

    def log(self, msg):
        if self.ctx:
            self.ctx.log(msg)

    def pause(self, lo=None, hi=None):
        lo = float(self.cfg.get("delay_min", 2) if lo is None else lo)
        hi = float(self.cfg.get("delay_max", 5) if hi is None else hi)
        t = random.uniform(lo, max(lo, hi))
        end = time.time() + t
        while time.time() < end:
            if self.ctx and self.ctx.cancelled():
                return
            time.sleep(0.25)

    def goto(self, url, wait="domcontentloaded", idle=True):
        """idle=False: don't wait for the page to go quiet (Google Maps never does — that wait cost ~6 s a place)."""
        try:
            self.page.goto(url, wait_until=wait, timeout=45000)
        except Exception as e:
            self.log(f"  ! could not open {url[:90]}: {str(e).splitlines()[0][:120]}")
            return False
        if idle:
            try:
                self.page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:
                pass
        return self.check_blocked()

    def is_blocked(self):
        try:
            title = (self.page.title() or "").lower()
            body = (self.page.inner_text("body", timeout=3000) or "")[:3000].lower()
        except Exception:
            return False
        if "sorry" in title and "google" in self.page.url:
            return True
        if "/sorry/" in self.page.url:
            return True
        # only treat as blocked if the page is short (a challenge page), not a normal page mentioning captcha
        return len(body) < 2500 and any(m in body or m in title for m in CAPTCHA_MARKERS)

    def check_blocked(self, wait_minutes=4):
        """If a CAPTCHA / block page is showing, wait for the human to solve it in the visible window."""
        if not self.is_blocked():
            return True
        if self.headless:
            self.log("  ! The site is asking for human verification. Turn off 'Run browser hidden' in Settings, "
                     "then re-run so you can solve it yourself.")
            return False
        self.log(f"  ⏸ The site is showing a verification check. Please solve it in the browser window "
                 f"(waiting up to {wait_minutes} min)…")
        if self.ctx:
            self.ctx.set_status("paused", "Waiting for you to solve a verification check in the browser window")
        end = time.time() + wait_minutes * 60
        while time.time() < end:
            if self.ctx and self.ctx.cancelled():
                return False
            time.sleep(3)
            if not self.is_blocked():
                self.log("  ▶ Verification cleared, continuing.")
                if self.ctx:
                    self.ctx.set_status("running", "")
                return True
        self.log("  ! Gave up waiting for verification; skipping this search.")
        if self.ctx:
            self.ctx.set_status("running", "")
        return False

    def scroll(self, times=6, selector=None, step=2500):
        for _ in range(times):
            if self.ctx and self.ctx.cancelled():
                return
            try:
                if selector:
                    self.page.eval_on_selector(selector, f"el => el.scrollBy(0, {step})")
                else:
                    self.page.mouse.wheel(0, step)
            except Exception:
                try:
                    self.page.evaluate(f"window.scrollBy(0,{step})")
                except Exception:
                    pass
            self.pause(0.8, 1.6)

    def click_text(self, texts, timeout=1500):
        for t in texts:
            try:
                el = self.page.get_by_text(t, exact=False).first
                if el and el.is_visible(timeout=timeout):
                    el.click(timeout=timeout)
                    return True
            except Exception:
                continue
        return False

    def html(self):
        try:
            return self.page.content()
        except Exception:
            return ""

    def fetch_html(self, url):
        """Open a URL in a new tab and return its HTML (used as a fallback for sites that block plain requests)."""
        p = self.context.new_page()
        try:
            p.goto(url, wait_until="domcontentloaded", timeout=30000)
            try:
                p.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                pass
            return p.content()
        except Exception:
            return ""
        finally:
            p.close()
