#!/usr/bin/env python3
"""Genera el flyer del menú del día usando plantilla_flyer.html (diseño "Historia de Instagram").
Uso: python3 generar_flyer.py [AAAA-MM-DD] [--local]

El menú sale de la planilla de Google indicada en config.json ("planilla_menus").
menus.csv es solo una copia automática de esa planilla: no editarlo a mano.
--local usa la última copia de menus.csv (por ejemplo, sin internet)."""
import base64, csv, datetime, html, io, json, os, pathlib, re, sys, urllib.request
from playwright.sync_api import sync_playwright

AQUI = pathlib.Path(__file__).resolve().parent
MESES = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"]
DIAS = ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"]


def b64(path):
    p = pathlib.Path(path)
    if not p.exists():
        return ""
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def construir(dia, fila, cfg):
    t = (AQUI / "plantilla_flyer.html").read_text(encoding="utf-8")
    d = datetime.date.fromisoformat(dia)
    vals = {
        "LOGO": b64(AQUI / "logo_principal.png"),
        "TAM_1": "40" if len(fila["opcion_1"]) <= 36 else "35",
        "TAM_2": "40" if len(fila["opcion_2"]) <= 36 else "35",
        "FECHA": f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month-1]}",
        "PEDIDOS": cfg.get("pedidos_hasta", ""),
        "FOTO_1": b64(AQUI / "fotos" / fila["foto_1"]) if fila.get("foto_1") else "",
        "FOTO_2": b64(AQUI / "fotos" / fila["foto_2"]) if fila.get("foto_2") else "",
        "OPCION_1": fila["opcion_1"],
        "OPCION_2": fila["opcion_2"],
        "PRECIO": cfg.get("precio", ""),
        "WHATSAPP": cfg.get("whatsapp", ""),
        "INSTAGRAM": cfg.get("instagram", ""),
    }
    for k, v in vals.items():
        t = t.replace("{{" + k + "}}", v if k in ("LOGO", "FOTO_1", "FOTO_2", "TAM_1", "TAM_2") else html.escape(v))
    # el recorte original de la foto 1 era para otra foto: centrarlo
    t = t.replace("object-position: 43.765% 50%", "object-position: 50% 50%")
    return t


def descargar_menus(planilla_id):
    """Baja la planilla de Google como CSV. Falla si no se puede leer: nunca usa datos viejos en silencio."""
    url = f"https://docs.google.com/spreadsheets/d/{planilla_id}/export?format=csv"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            tipo, datos = r.headers.get_content_type(), r.read()
    except OSError as e:
        sys.exit(f"No se pudo leer la planilla de menús ({e}). Con --local se usa la última copia.")
    if tipo != "text/csv":
        sys.exit("La planilla de menús no es accesible: revisar que esté compartida con 'cualquier persona con el enlace'.")
    return datos.decode("utf-8").replace("\r\n", "\n")


def normalizar_fecha(s):
    """Acepta AAAA-MM-DD y también D/M/AAAA, por si la planilla cambia el formato."""
    s = s.strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else s


def leer_filas(texto):
    lector = csv.DictReader(io.StringIO(texto))
    faltan = {"fecha", "opcion_1", "foto_1", "opcion_2", "foto_2"} - set(lector.fieldnames or [])
    if faltan:
        sys.exit(f"Faltan columnas en la planilla de menús: {', '.join(sorted(faltan))}")
    return [{**r, "fecha": normalizar_fecha(r["fecha"] or "")} for r in lector]


def avisar(texto):
    print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "AVISO: ") + texto)


def actualizar_copia(copia, texto, filas):
    """Guarda la planilla en menus.csv, salvo que eso borre días que solo están en la copia."""
    if copia.exists():
        previas = leer_filas(copia.read_text(encoding="utf-8"))
        faltan = sorted({r["fecha"] for r in previas} - {r["fecha"] for r in filas} - {""})
        if faltan:
            avisar(f"menus.csv no se actualizó: tiene días que no están en la planilla ({', '.join(faltan)})")
            return
    copia.write_text(texto, encoding="utf-8")


def guardar_en_drive(archivo):
    """Sube el flyer a Drive (ver apps_script_drive.gs). Si falla, avisa pero no corta:
    el flyer ya quedó en salida/."""
    try:
        url, clave = os.environ.get("DRIVE_URL", ""), os.environ.get("DRIVE_CLAVE", "")
        local = AQUI / "drive_local.json"
        if not (url and clave) and local.exists():
            datos = json.loads(local.read_text(encoding="utf-8"))
            url, clave = datos.get("url", ""), datos.get("clave", "")
        if not (url and clave):
            raise RuntimeError("falta configurar la dirección y la clave")
        cuerpo = json.dumps({
            "clave": clave.strip(),
            "nombre": archivo.name,
            "contenido": base64.b64encode(archivo.read_bytes()).decode(),
        }).encode()
        pedido = urllib.request.Request(url.strip(), data=cuerpo, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(pedido, timeout=90) as r:
            texto = r.read().decode("utf-8", "replace")
        try:
            resp = json.loads(texto)
        except ValueError:
            raise RuntimeError("respuesta inesperada de Google; revisar la dirección y los permisos de la aplicación web")
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "error desconocido"))
        print(f"Guardado en Drive: {resp.get('url')}")
    except Exception as e:
        avisar(f"El flyer no se guardó en Drive: {e}")


def main():
    args = [a for a in sys.argv[1:] if a != "--local"]
    dia = args[0] if args else datetime.date.today().isoformat()
    cfg = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))
    copia = AQUI / "menus.csv"
    if "--local" in sys.argv:
        origen, filas = "menus.csv (copia local)", leer_filas(copia.read_text(encoding="utf-8"))
    else:
        texto = descargar_menus(cfg["planilla_menus"])
        origen, filas = "la planilla de Google", leer_filas(texto)
        actualizar_copia(copia, texto, filas)
    del_dia = [r for r in filas if r["fecha"] == dia]
    if not del_dia:
        sys.exit(f"No hay menú cargado para {dia} en {origen}")
    if len(del_dia) > 1:
        sys.exit(f"Hay {len(del_dia)} filas para {dia} en {origen}: dejar una sola")
    fila = {k: (v or "").strip() for k, v in del_dia[0].items() if isinstance(k, str)}
    for n in ("1", "2"):
        foto = fila[f"foto_{n}"]
        if not foto or not (AQUI / "fotos" / foto).exists():
            avisar(f"La opción {n} del {dia} sale sin foto ({foto or 'no hay foto cargada'})")
    out = AQUI / "salida"; out.mkdir(exist_ok=True)
    destino = out / f"flyer_{dia}.png"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.set_content(construir(dia, fila, cfg), wait_until="networkidle")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(destino))
        b.close()
    print(destino)
    guardar_en_drive(destino)


if __name__ == "__main__":
    main()
