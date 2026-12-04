import os
import re
import time
import requests
from playwright.sync_api import sync_playwright

URL = "https://agendamiento.dian.gov.co/"
NO_CUPO = re.compile(r"No\s*se\s*encontraron\s*especialidades", re.I)
paso = 0


def avisar(texto):
    r = requests.post(
        f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage",
        data={"chat_id": os.environ["TG_CHAT"], "text": texto},
        timeout=30,
    )
    print("Telegram:", r.status_code)


def actual(ctx):
    return ctx.pages[-1]


def buscar(ctx, patron, espera=30):
    fin = time.time() + espera
    while time.time() < fin:
        page = actual(ctx)
        for fr in page.frames:
            try:
                loc = fr.get_by_text(patron).locator("visible=true")
                if loc.count() > 0:
                    return loc.first
            except Exception:
                pass
        page.wait_for_timeout(500)
    return None


def foto(ctx, nombre):
    try:
        actual(ctx).screenshot(path=nombre, full_page=True)
    except Exception as e:
        print("No se pudo capturar:", e)


def clic(ctx, patron, etiqueta):
    global paso
    el = buscar(ctx, patron)
    if el is None:
        raise RuntimeError("No aparecio: " + etiqueta)
    el.scroll_into_view_if_needed()
    el.click()
    paso += 1
    print("Clic en:", etiqueta, "| paginas:", len(ctx.pages), "| url:", actual(ctx).url)
    actual(ctx).wait_for_timeout(3000)
    foto(ctx, f"paso_{paso}_{etiqueta}.png")


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(
        locale="es-CO",
        timezone_id="America/Bogota",
        viewport={"width": 1366, "height": 900},
    )
    ctx.new_page()
    try:
        actual(ctx).goto(URL, wait_until="networkidle", timeout=60000)
        foto(ctx, "paso_0_inicio.png")
        clic(ctx, re.compile(r"Agendar\s*cita", re.I), "AgendarCita")
        clic(ctx, re.compile(r"Persona\s*Natural", re.I), "PersonaNatural")
        clic(ctx, re.compile(r"Video\s*atención", re.I), "Videoatencion")
        clic(ctx, re.compile(r"Devoluciones", re.I), "Devoluciones")
        actual(ctx).wait_for_timeout(4000)
        foto(ctx, "resultado.png")
        if buscar(ctx, NO_CUPO, espera=5) is not None:
            print("Sin cupos")
        else:
            foto(ctx, "cupo.png")
            avisar("Posible cupo DIAN (Devoluciones, Videoatencion). Entra ya: " + URL)
            print("POSIBLE CUPO")
    except Exception as e:
        print("ERROR:", e)
        foto(ctx, "error.png")
        try:
            print("URL:", actual(ctx).url)
            print("TEXTO:", actual(ctx).inner_text("body")[:800])
        except Exception:
            pass
        raise
    finally:
        b.close()
