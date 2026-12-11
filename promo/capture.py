"""
Снимает настоящие экраны сайта (как на телефоне) для рекламного видео.
ВНИМАНИЕ: скрипт по-настоящему записывает одну машину. Запускайте его на копии
сайта с демо-данными (seed.py), а не на рабочей базе мойки.
Запуск:  py promo/capture.py http://localhost:8010
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010"
OUT = Path(__file__).parent / "screens"
OUT.mkdir(exist_ok=True)

# Прячем меню (их снимаем отдельно и кладём поверх в видео)
HIDE_BARS = """
#nav, #topbar { display: none !important; }
#app { padding-top: 18px !important; padding-bottom: 30px !important; }
#toast { display: none !important; }
.washer-chip.on { border-color: var(--line) !important; background: #fff !important; box-shadow: none !important; }
"""


def login(page, username, password, start_page):
    page.goto(BASE)
    token = page.evaluate(
        """async ([u, p]) => {
            const r = await fetch('/api/auth/login', {method: 'POST', body: new URLSearchParams({username: u, password: p})});
            return (await r.json()).access_token;
        }""",
        [username, password],
    )
    page.evaluate(
        "([t, p]) => { localStorage.setItem('token', t); localStorage.setItem('page', p); localStorage.removeItem('selWasher'); }",
        [token, start_page],
    )
    page.goto(BASE)


def box(page, selector, index=0):
    b = page.locator(selector).nth(index).bounding_box()
    y = page.evaluate("window.scrollY")
    return {"x": b["x"], "y": b["y"] + y, "w": b["width"], "h": b["height"]}


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3)
    page = ctx.new_page()

    # ---------- Админ: смена ----------
    login(page, "admin", "admin123", "shift")
    page.wait_for_selector(".svc")
    page.wait_for_timeout(1000)
    page.locator("#topbar").screenshot(path=OUT / "topbar.png")
    page.locator("#nav").screenshot(path=OUT / "nav.png")

    style = page.add_style_tag(content=HIDE_BARS)
    page.wait_for_timeout(300)
    boxes = {
        "chip": box(page, ".washer-chip", 1),
        "service": box(page, ".svc", 2),
        "addCard": box(page, ".shift-grid .card", 0),
        "recCard": box(page, "#app > section.card", 0),
        "washerName": page.locator(".washer-chip").nth(1).locator("b").inner_text(),
        "serviceName": page.locator(".svc-name").nth(2).inner_text(),
        "servicePrice": page.locator(".svc-price").nth(2).inner_text(),
    }
    page.screenshot(path=OUT / "shift.png", full_page=True)

    # По-настоящему записываем машину — экран «после»
    page.locator(".washer-chip").nth(1).click()
    page.fill("#carNumber", "7070 AA 01")
    page.locator(".svc").nth(2).click()
    page.wait_for_timeout(1500)
    page.add_style_tag(content=HIDE_BARS)
    page.wait_for_timeout(300)
    boxes["recCardAfter"] = box(page, "#app > section.card", 0)
    page.screenshot(path=OUT / "shift_after.png", full_page=True)

    # ---------- Админ: отчёт за месяц ----------
    login(page, "admin", "admin123", "reports")
    page.wait_for_selector(".seg button")
    page.locator(".seg button", has_text="Месяц").click()
    page.wait_for_selector(".bars")
    page.wait_for_timeout(1000)
    page.screenshot(path=OUT / "reports.png")

    # ---------- Мойщик ----------
    login(page, "faridun", "123456", "me")
    page.wait_for_selector(".me-hero")
    page.wait_for_timeout(1000)
    page.screenshot(path=OUT / "me.png")

    (OUT / "boxes.js").write_text("window.BOXES = " + json.dumps(boxes, ensure_ascii=False) + ";", encoding="utf-8")
    browser.close()
    print("Готово:", OUT)
