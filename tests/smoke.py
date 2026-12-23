"""Local browser regression checks, no real WhatsApp traffic."""
from playwright.sync_api import sync_playwright
from urllib.parse import unquote
import os
BASE=os.environ.get("GHRITAM_URL","http://localhost:8080")
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":900})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(BASE+"/index.html",wait_until="domcontentloaded")
    page.wait_for_selector(".category-tile")
    assert page.locator(".category-tile").count()==14
    assert page.locator(".food-pick").count()==16
    assert page.locator("#hero-price").inner_text()=="₹80"
    page.screenshot(path="/tmp/ghritam-home.png")
    page.locator("#next").click()
    assert page.locator("#hero-name").inner_text()=="Maharaja Burger"
    assert page.locator("#hero-price").inner_text()=="₹110"
    page.locator("#hero-visual").focus()
    page.keyboard.press("ArrowRight")
    assert page.locator("#hero-name").inner_text()=="Margarita Pizza"
    page.locator('[data-pick="0"]').click()
    page.locator("#hero-category").click()
    assert page.locator('.chip[aria-pressed="true"]').inner_text()=="Bold Series"
    page.locator("#search").fill("latte")
    assert page.locator("#menu .card").count()>=1
    page.locator('[data-add="Latte"]').click()
    assert "₹80" in page.locator("#cartinfo").inner_text()
    page.reload(wait_until="domcontentloaded")
    assert "₹80" in page.locator("#cartinfo").inner_text()
    page.goto(BASE+"/menu.html?add=maharaja-burger")
    page.wait_for_selector("#customise",state="visible")
    page.locator("#custnote").fill('No onion "please"')
    page.locator('[data-spice="Less spicy"]').click()
    page.locator("#custadd").click()
    page.locator("#viewcart").click()
    assert page.locator("#carttotal").inner_text()=="₹190"
    message=unquote(page.locator("#wabtn").get_attribute("href"))
    assert "Maharaja Burger" in message and "Latte" in message and 'No onion "please"' in message and "919069003133" in message
    page.locator("#closebtn").click()
    page.locator("#vegtoggle").click()
    assert page.locator('#menu .mark.nonveg').count()==0
    page.locator("#vegtoggle").click()
    page.screenshot(path="/tmp/ghritam-menu.png")
    page.goto(BASE+"/index.html")
    assert page.locator("#home-cart-count").inner_text()=="2"
    page.locator('.hero-actions a[href="#booktable"]').first.click()
    page.wait_for_selector("#booktable",state="visible")
    page.locator("#bt-go").click()
    assert "name" in page.locator("#bt-err").inner_text()
    page.locator(".bt-close").click()
    assert not errors,errors
    mobile=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    mobile.goto(BASE+"/index.html",wait_until="domcontentloaded")
    mobile.wait_for_selector(".category-tile")
    assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth")
    mobile.screenshot(path="/tmp/ghritam-mobile.png")
    mobile.locator('[data-pick="4"]').click()
    assert mobile.locator("#hero-name").inner_text()=="Nutella Hazelnut Shake"
    mobile.locator("#hero-add").click()
    assert "₹160" in mobile.locator("#cartinfo").inner_text()
    assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth")
    mobile.screenshot(path="/tmp/ghritam-mobile-menu.png")
    browser.close()
print("Desktop and mobile smoke checks passed")
