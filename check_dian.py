import os
import requests
from playwright.sync_api import sync_playwright

URL = "https://agendamiento.dian.gov.co/"
NO_CUPO = "No se encontraron especialidades"


def avisar(texto):
    r = requests.post(
        f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage",
        data={"chat_id": os.environ["TG_CHAT"], "text": texto},
        timeout=30,
    )
    print("Telegram:", r.status_code)


def visible(page, texto):
    return page.get_by_text(texto).locator("visible=true").first


def clic(page, texto):
    el = visible(page, texto)
    el.wait_for(state="visible", timeout=30000)
    el.scroll_into_view_if_needed()
    el.click()
    print("Clic en:", texto)
    page.wait_for_timeout(2000)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(
        locale="es-CO",
        timezone_id="America/Bogota",
        viewport={"width": 1366, "height": 900},
    )
    page = ctx.new_page()
    try:
        page.goto(URL, wait_until="networkidle", timeout=60000)
        clic(page, "Agendar cita")
        clic(page, "Persona Natural")
        clic(page, "Videoatención")
        page.wait_for_load_state("networkidle")
        clic(page, "Devoluciones")
        page.wait_for_timeout(4000)
        if page.get_by_text(NO_CUPO).locator("visible=true").count() > 0:
            print("Sin cupos")
        else:
            page.screenshot(path="cupo.png", full_page=True)
            avisar("Posible cupo DIAN (Devoluciones, Videoatencion). Entra ya: " + URL)
            print("POSIBLE CUPO")
    except Exception as e:
        page.screenshot(path="error.png", full_page=True)
        print("ERROR:", e)
        raise
    finally:
        b.close()
