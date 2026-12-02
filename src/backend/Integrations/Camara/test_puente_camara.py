"""Pruebas del puente de la camara (sin red: HTTP y Supabase simulados).

    python -m unittest test_puente_camara   (desde esta carpeta)
"""
import datetime
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import puente_camara as pc  # noqa: E402

UTC = datetime.timezone.utc
JPEG = b"\xff\xd8" + b"\x01\x02imagen" + b"\xff\xd9"
EVENTO = "0b7c3a5e-1111-4222-8333-444455556666"


class Respuesta:
    def __init__(self, estado=200, cuerpo=None, trozos=(), cabeceras=None, texto=""):
        self.status_code = estado
        self._cuerpo = cuerpo
        self._trozos = trozos
        self.headers = cabeceras or {}
        self.text = texto or (json.dumps(cuerpo) if cuerpo is not None else "")
        self.content = self.text.encode()

    def json(self):
        return self._cuerpo

    def iter_content(self, chunk_size=1):
        return iter(self._trozos)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class HttpFalso:
    """Responde segun la URL y anota cada llamada."""

    def __init__(self, camara=None, subida=None, rpc=None):
        self.llamadas = []
        self.camara = camara if camara is not None else [Respuesta(trozos=[b"--x\r\n", JPEG])]
        self.subida = subida or Respuesta(200, {"Key": "ok"})
        self.rpc_respuesta = rpc or Respuesta(200, {"estado": "guardada"})

    def get(self, url, **kw):
        self.llamadas.append(("GET", url, kw))
        if "/rest/v1/fotos" in url:
            return Respuesta(200, [], cabeceras={"Date": "Wed, 02 Dec 2026 15:00:00 GMT"})
        return self.camara.pop(0) if self.camara else Respuesta(503)

    def post(self, url, **kw):
        self.llamadas.append(("POST", url, kw))
        if "/auth/v1/token" in url:
            return Respuesta(200, {"access_token": "t", "refresh_token": "r", "expires_in": 3600})
        if "/storage/v1/object/" in url:
            return self.subida
        return self.rpc_respuesta

    def rpcs(self):
        return [(u.rsplit("/", 1)[1], kw["json"]) for m, u, kw in self.llamadas if "/rest/v1/rpc/" in u]


CFG = dict(pc.DEFECTOS, supabase_url="https://x.supabase.co", publishable_key="sb_publishable_x",
           email="aura@gmail.com", camara_url="http://172.20.10.1:8081/video",
           camara_usuario="admin", camara_clave="1234")


def puente(http):
    sb = pc.Supabase(http, CFG, "clave")
    return pc.Puente(http, CFG, sb, dormir=lambda s: None)


def foto(segundos_antes, ahora):
    return {"event_id": EVENTO, "estado": "pendiente",
            "solicitada_en": (ahora - datetime.timedelta(seconds=segundos_antes)).isoformat()}


class ExtraerJpegTests(unittest.TestCase):
    def test_cuadro_completo_entre_cabeceras_mjpeg(self):
        trozos = [b"--boundary\r\nContent-Type: image/jpeg\r\n\r\n", JPEG[:5], JPEG[5:], b"\r\n--boundary"]
        self.assertEqual(pc.extraer_jpeg(trozos), JPEG)

    def test_marcador_partido_entre_dos_trozos(self):
        self.assertEqual(pc.extraer_jpeg([b"basura\xff", b"\xd8datos\xff", b"\xd9resto"]),
                         b"\xff\xd8datos\xff\xd9")

    def test_sin_cuadro_completo_devuelve_none(self):
        self.assertIsNone(pc.extraer_jpeg([b"\xff\xd8sin fin"]))
        self.assertIsNone(pc.extraer_jpeg([]))

    def test_respeta_el_tope_de_bytes(self):
        self.assertIsNone(pc.extraer_jpeg([b"\xff\xd8" + b"a" * 100, b"a" * 100], max_bytes=50))


class UtilidadesTests(unittest.TestCase):
    def test_ruta_igual_a_la_que_exige_el_servidor(self):
        self.assertEqual(pc.ruta_foto("cuna-habitacion-01", EVENTO), "cuna-habitacion-01/%s.jpg" % EVENTO)

    def test_instante_con_microsegundos_variables(self):
        for texto in ("2026-12-02T15:00:00.12345+00:00", "2026-12-02T15:00:00Z",
                      "2026-12-02T09:00:00-06:00", "2026-12-02T15:00:00.1234567+00:00"):
            self.assertEqual(pc.instante(texto).astimezone(UTC).replace(microsecond=0),
                             datetime.datetime(2026, 12, 2, 15, 0, tzinfo=UTC), texto)

    def test_duplicado_de_storage(self):
        self.assertTrue(pc.es_duplicado(409, ""))
        self.assertTrue(pc.es_duplicado(400, '{"statusCode":"409","error":"Duplicate"}'))
        self.assertFalse(pc.es_duplicado(400, '{"statusCode":"403"}'))
        self.assertFalse(pc.es_duplicado(200, ""))

    def test_config_rechaza_la_clave_secreta_y_lo_incompleto(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "c.json")
            for datos, error in (
                    ({"supabase_url": "https://x.supabase.co", "publishable_key": "sb_secret_x",
                      "email": "a@b.c", "camara_url": "http://c"}, "publicable"),
                    ({"supabase_url": "https://x.supabase.co", "publishable_key": "sb_publishable_x",
                      "email": "a@b.c"}, "camara_url"),
                    ({"supabase_url": "http://x", "publishable_key": "sb_publishable_x",
                      "email": "a@b.c", "camara_url": "http://c"}, "https")):
                with open(ruta, "w", encoding="utf-8") as f:
                    json.dump(datos, f)
                with self.assertRaisesRegex(ValueError, error):
                    pc.leer_config(ruta)


class PuenteTests(unittest.TestCase):
    ahora = datetime.datetime(2026, 12, 2, 15, 0, tzinfo=UTC)

    def test_evento_reciente_sube_la_foto_y_la_registra(self):
        http = HttpFalso()
        self.assertEqual(puente(http).procesar(foto(3, self.ahora), self.ahora), "guardada")
        subida = [kw for m, u, kw in http.llamadas if "/storage/v1/object/fotos-habitacion/" in u]
        self.assertEqual(len(subida), 1)
        self.assertEqual(subida[0]["data"], JPEG)
        self.assertEqual(subida[0]["headers"]["Content-Type"], "image/jpeg")
        self.assertEqual(http.rpcs(), [("registrar_foto", {
            "p_event_id": EVENTO, "p_ruta": "cuna-habitacion-01/%s.jpg" % EVENTO})])
        camara = [kw for m, u, kw in http.llamadas if u == CFG["camara_url"]]
        self.assertEqual(camara[0]["auth"], ("admin", "1234"))

    def test_subida_repetida_igual_registra(self):
        http = HttpFalso(subida=Respuesta(400, texto='{"statusCode":"409","error":"Duplicate"}'))
        self.assertEqual(puente(http).procesar(foto(3, self.ahora), self.ahora), "guardada")
        self.assertEqual([n for n, _ in http.rpcs()], ["registrar_foto"])

    def test_subida_rechazada_no_registra(self):
        http = HttpFalso(subida=Respuesta(403, texto="{}"))
        with self.assertRaises(pc.ErrorSupabase):
            puente(http).procesar(foto(3, self.ahora), self.ahora)
        self.assertEqual(http.rpcs(), [])

    def test_camara_caida_marca_la_foto_como_fallida(self):
        http = HttpFalso(camara=[Respuesta(503), Respuesta(503), Respuesta(503)])
        self.assertEqual(puente(http).procesar(foto(3, self.ahora), self.ahora), "sin_camara")
        self.assertEqual(http.rpcs(), [("marcar_foto_fallida", {
            "p_event_id": EVENTO, "p_motivo": "camara_no_disponible"})])

    def test_camara_que_responde_al_segundo_intento(self):
        http = HttpFalso(camara=[Respuesta(503), Respuesta(trozos=[JPEG])])
        self.assertEqual(puente(http).procesar(foto(3, self.ahora), self.ahora), "guardada")

    def test_evento_viejo_no_lleva_una_foto_de_ahora(self):
        http = HttpFalso()
        self.assertEqual(puente(http).procesar(foto(600, self.ahora), self.ahora), "vieja")
        self.assertEqual(http.rpcs(), [("marcar_foto_fallida", {
            "p_event_id": EVENTO, "p_motivo": "camara_no_disponible"})])
        self.assertFalse(any(u == CFG["camara_url"] for m, u, kw in http.llamadas))

    def test_consulta_solo_las_pendientes_del_modulo_con_la_sesion(self):
        http = HttpFalso()
        fotos, ahora = pc.Supabase(http, CFG, "clave").fotos_pendientes()
        self.assertEqual(ahora, datetime.datetime(2026, 12, 2, 15, 0, tzinfo=UTC))
        m, u, kw = [ll for ll in http.llamadas if "/rest/v1/fotos" in ll[1]][0]
        self.assertEqual(kw["params"]["device_id"], "eq.cuna-habitacion-01")
        self.assertEqual(kw["params"]["estado"], "eq.pendiente")
        self.assertEqual(kw["headers"]["Authorization"], "Bearer t")
        self.assertEqual(kw["headers"]["apikey"], "sb_publishable_x")


if __name__ == "__main__":
    unittest.main()
