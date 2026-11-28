"""The page loads and connects: the browser tests `make verify-fast` runs inside the
merge lock (once, a clean rebase dropped an import and the deployed page threw on
every load for 58 minutes while lint and unit tests passed)."""

from playwright.sync_api import Page, expect


def test_page_loads_without_errors(page: Page, server_url: str):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(server_url)
    expect(page.locator('[data-testid="status"]')).to_have_attribute("data-state", "ready", timeout=15000)
    assert errors == [], errors


def test_two_pages_stay_connected(page: Page, server_url: str):
    """Two people (or tabs) on the same profile: neither disconnects the other (once,
    each new connection closed the others, and two open tabs knocked each other off for
    hours while the one-page test passed)."""
    other = page.context.browser.new_context().new_page()
    sockets = {"first": 0, "second": 0}
    page.on("websocket", lambda ws: sockets.__setitem__("first", sockets["first"] + 1))
    other.on("websocket", lambda ws: sockets.__setitem__("second", sockets["second"] + 1))
    page.goto(server_url)
    other.goto(server_url)
    for p in (page, other):
        expect(p.locator('[data-testid="status"]')).to_have_attribute("data-state", "ready", timeout=15000)
    page.wait_for_timeout(8000)
    for p in (page, other):
        expect(p.locator('[data-testid="status"]')).to_have_attribute("data-state", "ready")
    assert sockets["first"] <= 2 and sockets["second"] <= 2, sockets
    other.context.close()
