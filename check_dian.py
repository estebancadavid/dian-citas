import os
import re
import time
import requests
from playwright.sync_api import sync_playwright

URL = "https://agendamiento.dian.gov.co/"
NO_CUPO = re.compile(r"No\s*se\s*encontraron\s*especialidades", re.I)
CARGANDO = re.compile(r"^\s*Cargando", re.I)
paso = 0


class PasoNoAparecio(Exception):
    pass


def avisar(texto):
    r = requests.post(
        f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage",
        data={"chat_id": os.environ["TG_CHAT"], "text": texto},
        timeout=30,
    )
    print("Telegram:", r.status_code)


def avisar_foto(texto, ruta):
    try:
        with open(ruta, "rb") as f:
            r = requests.post(
                f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendPhoto",
                data={"chat_id": os.environ["TG_CHAT"], "caption": texto},
                files={"photo": f},
                timeout=60,
            )
        print("Telegram foto:", r.status_code)
        if r.status_code != 200:
            avisar(texto)
    except Exception as e:
        print("Fallo la foto:", e)
        avisar(texto)


def actual(ctx):
    return ctx.pages[-1]


def visible(ctx, patron):
    for fr in actual(ctx).frames:
        try:
            if fr.get_by_text(patron).locator("visible=true").count() > 0:
                return True
        except Exception:
            pass
    return False


def esperar_carga(ctx, maximo=60):
    fin = time.time() + maximo
    while time.time() < fin:
        if not visible(ctx, CARGANDO):
            return True
        actual(ctx).wait_for_timeout(1000)
    return False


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


def abrir(ctx):
    for intento in (1, 2, 3):
        try:
            actual(ctx).goto(URL, wait_until="domcontentloaded", timeout=60000)
            return
        except Exception as e:
            print("Fallo al abrir, intento", intento, ":", str(e)[:120])
            if intento == 3:
                raise
            actual(ctx).wait_for_timeout(5000)


def clic(ctx, patron, etiqueta):
    global paso
    esperar_carga(ctx, 40)
    el = buscar(ctx, patron, espera=75)
    if el is None:
        raise PasoNoAparecio("No aparecio: " + etiqueta)
    el.scroll_into_view_if_needed()
    el.click()
    paso += 1
    print("Clic en:", etiqueta, "| paginas:", len(ctx.pages), "| url:", actual(ctx).url)
    actual(ctx).wait_for_timeout(3000)
    foto(ctx, f"paso_{paso}_{etiqueta}.png")


def flujo(ctx, n):
    abrir(ctx)
    foto(ctx, f"paso_0_inicio_{n}.png")
    clic(ctx, re.compile(r"Agendar\s*cita", re.I), "AgendarCita")
    clic(ctx, re.compile(r"Persona\s*Natural", re.I), "PersonaNatural")
    clic(ctx, re.compile(r"Video\s*atención", re.I), "Videoatencion")
    clic(ctx, re.compile(r"Devoluciones", re.I), "Devoluciones")
    termino = esperar_carga(ctx, 60)
    actual(ctx).wait_for_timeout(3000)
    foto(ctx, f"resultado_{n}.png")
    if not termino:
        return "lenta"
    if buscar(ctx, NO_CUPO, espera=20) is not None:
        return "sin"
    return "posible"


def consulta(b, n):
    ctx = b.new_context(
        locale="es-CO",
        timezone_id="America/Bogota",
        viewport={"width": 1366, "height": 900},
    )
    ctx.new_page()
    try:
        for intento in (1, 2):
            try:
                return flujo(ctx, n)
            except PasoNoAparecio as e:
                print("Portal lento, intento", intento, ":", e)
                foto(ctx, f"error_{n}_{intento}.png")
                try:
                    print("TEXTO:", actual(ctx).inner_text("body")[:300].replace("\n", " "))
                except Exception:
                    pass
        return "lenta"
    except Exception as e:
        print("ERROR:", e)
        foto(ctx, f"error_{n}.png")
        raise
    finally:
        ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        r1 = consulta(b, 1)
        print("Resultado 1:", r1)
        if r1 == "sin":
            print("Sin cupos")
        elif r1 == "lenta":
            print("PAGINA LENTA: el portal no respondio a tiempo, no se avisa")
        else:
            time.sleep(15)
            r2 = consulta(b, 2)
            print("Resultado 2:", r2)
            if r2 == "posible":
                avisar_foto(
                    "Posible cupo DIAN (Devoluciones, Videoatencion), confirmado 2 veces. Entra ya: " + URL,
                    "resultado_2.png",
                )
                print("POSIBLE CUPO")
            else:
                print("No confirmado en la segunda pasada, no se avisa")
    finally:
        b.close()
