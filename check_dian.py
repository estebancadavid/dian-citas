import os
import requests
from playwright.sync_api import sync_playwright

URL = "https://agendamiento.dian.gov.co/"
NO_CUPO = "No se encontraron especialidades"


def avisar(texto):
    r = requests.get(
        "https://api.callmebot.com/whatsapp.php",
        params={
            "phone": os.environ["WA_PHONE"],
            "text": texto,
            "apikey": os.environ["WA_APIKEY"],
        },
        timeout=30,
    )
    print("WhatsApp:", r.status_code)


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(locale="es-CO", timezone_id="America/Bogota")
    try:
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.get_by_text("Agendar cita").first.click()
        page.get_by_text("Persona Natural").first.click()
        page.get_by_text("Videoatención").first.click()
        page.wait_for_load_state("networkidle")
        page.get_by_text("Devoluciones").first.click()
        page.wait_for_timeout(4000)
        if page.get_by_text(NO_CUPO).count() > 0:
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
