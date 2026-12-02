"""puente_camara.py - Foto automatica de cada evento de la habitacion.

Corre en la computadora (CPython 3.9+, paquete requests). Reemplaza a monitor.py:
ya no lee el puerto serie ni habla con Telegram. El recorrido es:

  Pico (puerta GP15 / PIR GP14) --HTTPS--> ingesta --> evento + aviso de Telegram
                                                    --> fila en public.fotos (pendiente)
  este puente: ve la foto pendiente --> toma un cuadro de IP Camera Lite (telefono)
               --> lo sube al almacen privado fotos-habitacion --> registrar_foto
               --> el servidor marca la foto guardada y avisa "Se tomo una fotografia".

Usa la cuenta de la DUENA del modulo (la de la web), con la clave publicable: las
politicas de Supabase solo dejan subir fotos a los duenos. Nunca usa service_role.
La imagen no pasa por Telegram (CA-07.4): se ve en la web, pagina Habitacion.

Configuracion: camara.local.json junto a este archivo (copia de camara.example.json;
git lo ignora). Si "password" esta vacio, se pide al arrancar y no se guarda.

Uso:   python puente_camara.py [ruta_config.json]
Parar: Ctrl+C
"""
import datetime
import email.utils
import getpass
import json
import os
import sys
import time

BUCKET = "fotos-habitacion"
MOTIVO_SIN_CAMARA = "camara_no_disponible"
MAX_BYTES_CUADRO = 3 * 1024 * 1024      # tope de lectura del stream por foto
DEFECTOS = {
    "device_id": "cuna-habitacion-01",
    "camara_usuario": "",
    "camara_clave": "",
    "intervalo_s": 2,          # cada cuanto se consultan las fotos pendientes
    "antiguedad_max_s": 120,   # una foto pedida hace mas que esto ya no muestra el evento
    "intentos_camara": 3,      # intentos de captura antes de marcar la foto como fallida
}
OBLIGATORIAS = ("supabase_url", "publishable_key", "email", "camara_url")


def registrar(texto):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), texto), flush=True)


# ------------------------------------------------------------------ logica pura

def leer_config(ruta):
    with open(ruta, encoding="utf-8-sig") as archivo:   # el Bloc de notas puede guardar con BOM
        datos = json.load(archivo)
    cfg = dict(DEFECTOS)
    cfg.update({k: v for k, v in datos.items() if not k.startswith("_")})
    faltan = [k for k in OBLIGATORIAS if not cfg.get(k)]
    if faltan:
        raise ValueError("Faltan en la configuracion: " + ", ".join(faltan))
    cfg["supabase_url"] = cfg["supabase_url"].rstrip("/")
    if not cfg["supabase_url"].startswith("https://"):
        raise ValueError("supabase_url debe empezar con https://")
    if "service_role" in cfg["publishable_key"] or cfg["publishable_key"].startswith("sb_secret_"):
        raise ValueError("Usa la clave publicable, nunca la secreta ni service_role")
    return cfg


def extraer_jpeg(trozos, max_bytes=MAX_BYTES_CUADRO):
    """Primer JPEG completo (FFD8 ... FFD9) de un stream MJPEG, o None."""
    buf = b""
    for trozo in trozos:
        if not trozo:
            continue
        buf += trozo
        inicio = buf.find(b"\xff\xd8")
        if inicio == -1:
            buf = buf[-1:]                      # conserva un posible FF partido
            continue
        if inicio > 0:
            buf = buf[inicio:]
        fin = buf.find(b"\xff\xd9", 2)
        if fin != -1:
            return buf[:fin + 2]
        if len(buf) > max_bytes:
            return None
    return None


def ruta_foto(device_id, event_id):
    return "%s/%s.jpg" % (device_id, event_id)


def instante(texto):
    """ISO 8601 de PostgREST (con zona) -> datetime con zona."""
    texto = texto.strip().replace("Z", "+00:00")
    # Python < 3.11 solo acepta 0, 3 o 6 decimales: se normalizan a 6.
    if "." in texto:
        base, resto = texto.split(".", 1)
        cifras = "".join(c for c in resto if c.isdigit())
        zona = resto[len(cifras):]
        texto = "%s.%s%s" % (base, (cifras + "000000")[:6], zona)
    valor = datetime.datetime.fromisoformat(texto)
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=datetime.timezone.utc)
    return valor


def es_duplicado(estado, cuerpo):
    """Storage responde 409 (o 400 con statusCode 409) si el objeto ya existe."""
    if estado == 409:
        return True
    return estado == 400 and ('"409"' in cuerpo or "Duplicate" in cuerpo or "already exists" in cuerpo)


# --------------------------------------------------------------------- servicios

class ErrorSupabase(Exception):
    pass


class Supabase:
    """Sesion de la duena del modulo contra Auth, PostgREST y Storage."""

    def __init__(self, http, cfg, password):
        self._http = http
        self._cfg = cfg
        self._url = cfg["supabase_url"]
        self._clave = cfg["publishable_key"]
        self._password = password
        self._token = None
        self._refresco = None
        self._vence = 0.0

    # -- sesion --
    def iniciar_sesion(self):
        self._pedir_token("password", {"email": self._cfg["email"], "password": self._password})

    def _pedir_token(self, tipo, cuerpo):
        r = self._http.post("%s/auth/v1/token?grant_type=%s" % (self._url, tipo),
                            headers={"apikey": self._clave}, json=cuerpo, timeout=10)
        if r.status_code != 200:
            raise ErrorSupabase("inicio de sesion rechazado (HTTP %d)" % r.status_code)
        datos = r.json()
        self._token = datos["access_token"]
        self._refresco = datos.get("refresh_token")
        self._vence = time.monotonic() + float(datos.get("expires_in", 3600))

    def _asegurar_sesion(self):
        if self._token is not None and time.monotonic() < self._vence - 60:
            return
        if self._refresco:
            try:
                self._pedir_token("refresh_token", {"refresh_token": self._refresco})
                return
            except ErrorSupabase:
                pass
        self.iniciar_sesion()

    def _cabeceras(self, extra=None):
        self._asegurar_sesion()
        cab = {"apikey": self._clave, "Authorization": "Bearer " + self._token}
        cab.update(extra or {})
        return cab

    # -- datos --
    def fotos_pendientes(self):
        """(lista de fotos pendientes, hora del servidor)."""
        r = self._http.get(
            "%s/rest/v1/fotos" % self._url,
            params={"select": "event_id,estado,solicitada_en",
                    "device_id": "eq." + self._cfg["device_id"],
                    "estado": "eq.pendiente",
                    "order": "solicitada_en.asc",
                    "limit": "10"},
            headers=self._cabeceras(), timeout=10)
        if r.status_code != 200:
            raise ErrorSupabase("no se pudieron consultar las fotos (HTTP %d)" % r.status_code)
        ahora = datetime.datetime.now(datetime.timezone.utc)
        fecha = r.headers.get("Date")
        if fecha:
            try:
                ahora = email.utils.parsedate_to_datetime(fecha)
            except (TypeError, ValueError):
                pass
        return r.json(), ahora

    def subir(self, ruta, jpeg):
        r = self._http.post(
            "%s/storage/v1/object/%s/%s" % (self._url, BUCKET, ruta),
            data=jpeg,
            headers=self._cabeceras({"Content-Type": "image/jpeg", "x-upsert": "false"}),
            timeout=20)
        if r.status_code in (200, 201) or es_duplicado(r.status_code, r.text):
            return
        raise ErrorSupabase("no se pudo subir la foto (HTTP %d)" % r.status_code)

    def rpc(self, funcion, argumentos):
        r = self._http.post("%s/rest/v1/rpc/%s" % (self._url, funcion), json=argumentos,
                            headers=self._cabeceras(), timeout=10)
        if r.status_code not in (200, 204):
            raise ErrorSupabase("%s rechazada (HTTP %d)" % (funcion, r.status_code))
        return r.json() if r.content else None


def capturar(http, cfg):
    """Un cuadro JPEG del stream de IP Camera Lite, o None si no se pudo."""
    auth = (cfg["camara_usuario"], cfg["camara_clave"]) if cfg["camara_usuario"] else None
    try:
        with http.get(cfg["camara_url"], auth=auth, stream=True, timeout=(5, 5)) as r:
            if r.status_code != 200:
                registrar("Camara: HTTP %d%s" % (r.status_code, " (revisa usuario y clave de IP Camera Lite)"
                                                 if r.status_code in (401, 403) else ""))
                return None
            return extraer_jpeg(r.iter_content(chunk_size=8192))
    except Exception as error:  # requests.RequestException y cortes del stream
        registrar("Camara: sin conexion (%s)" % type(error).__name__)
        return None


# ------------------------------------------------------------------------ puente

class Puente:
    def __init__(self, http, cfg, supabase, dormir=time.sleep):
        self._http = http
        self._cfg = cfg
        self._sb = supabase
        self._dormir = dormir

    def procesar(self, foto, ahora):
        """Resuelve una foto pendiente. Devuelve 'guardada', 'vieja' o 'sin_camara'."""
        event_id = foto["event_id"]
        edad = (ahora - instante(foto["solicitada_en"])).total_seconds()
        if edad > self._cfg["antiguedad_max_s"]:
            # Ocurrio con el puente apagado: una foto de ahora no mostraria ese evento.
            self._sb.rpc("marcar_foto_fallida", {"p_event_id": event_id, "p_motivo": MOTIVO_SIN_CAMARA})
            registrar("Evento %s de hace %d s: sin foto (el puente no estaba corriendo)" % (event_id[:8], edad))
            return "vieja"

        jpeg = None
        for intento in range(int(self._cfg["intentos_camara"])):
            jpeg = capturar(self._http, self._cfg)
            if jpeg:
                break
            self._dormir(1)
        if not jpeg:
            self._sb.rpc("marcar_foto_fallida", {"p_event_id": event_id, "p_motivo": MOTIVO_SIN_CAMARA})
            registrar("Evento %s: la camara no respondio; queda registrado sin foto" % event_id[:8])
            return "sin_camara"

        ruta = ruta_foto(self._cfg["device_id"], event_id)
        self._sb.subir(ruta, jpeg)
        self._sb.rpc("registrar_foto", {"p_event_id": event_id, "p_ruta": ruta})
        registrar("Evento %s: foto guardada (%.1f KB)" % (event_id[:8], len(jpeg) / 1024))
        return "guardada"

    def vuelta(self):
        fotos, ahora = self._sb.fotos_pendientes()
        for foto in fotos:
            try:
                self.procesar(foto, ahora)
            except ErrorSupabase as error:
                registrar("Evento %s: %s; se reintenta" % (foto.get("event_id", "?")[:8], error))


def main(argv):
    import requests

    ruta = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                       "camara.local.json")
    try:
        cfg = leer_config(ruta)
    except FileNotFoundError:
        print("No existe %s. Copia camara.example.json con ese nombre y completalo." % ruta)
        return 1
    except ValueError as error:
        print("Configuracion invalida: %s" % error)
        return 1

    password = cfg.get("password") or os.environ.get("CAMARA_PUENTE_PASSWORD") \
        or getpass.getpass("Contrasena de %s: " % cfg["email"])
    http = requests.Session()
    sb = Supabase(http, cfg, password)
    try:
        sb.iniciar_sesion()
    except (ErrorSupabase, requests.RequestException) as error:
        print("No se pudo iniciar sesion: %s" % error)
        return 1
    registrar("Sesion iniciada como %s" % cfg["email"])

    prueba = capturar(http, cfg)
    if prueba:
        registrar("Camara lista (%.1f KB por foto): %s" % (len(prueba) / 1024, cfg["camara_url"]))
    else:
        registrar("AVISO: la camara no responde todavia; se reintentara en cada evento")

    puente = Puente(http, cfg, sb)
    registrar("Esperando eventos de %s (Ctrl+C para salir)..." % cfg["device_id"])
    try:
        while True:
            try:
                puente.vuelta()
            except ErrorSupabase as error:
                registrar("Supabase: %s; se reintenta" % error)
            except requests.RequestException as error:
                registrar("Supabase: sin conexion (%s); se reintenta" % type(error).__name__)
            time.sleep(cfg["intervalo_s"])
    except KeyboardInterrupt:
        registrar("Puente detenido")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
