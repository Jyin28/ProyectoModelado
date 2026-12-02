"""Hora del hilo de red: varios servidores NTP y, si UDP no pasa, la cabecera Date
de Supabase por HTTPS. Python de escritorio con red simulada: acredita la logica,
no que el hotspot deje pasar NTP ni HTTPS."""
import io
import types
import unittest
from contextlib import redirect_stdout

import _ruta  # noqa: F401
from test_ambiente_tls import TOKEN, cargar_ambiente


class NtpFalso:
    def __init__(self, fallan):
        self.fallan = fallan
        self.hosts = []
        self.host = None
        self.timeout = 0

    def settime(self):
        self.hosts.append((self.host, self.timeout))
        if len(self.hosts) <= self.fallan:
            raise OSError(110)


class RelojTests(unittest.TestCase):
    def setUp(self):
        self.ambiente, restaurar = cargar_ambiente(
            AMBIENTE_URL="https://abc.supabase.co/functions/v1/ingesta",
            AMBIENTE_DEVICE_ID="cuna-ambiente-01", AMBIENTE_TOKEN=TOKEN)
        self.addCleanup(restaurar)
        self.fijada = []
        self.ambiente._fijar_reloj = self.fijada.append

    def envio(self, ntp, host="abc.supabase.co"):
        return self.ambiente.EnvioAmbiente(host, "cuna-ambiente-01", TOKEN, object(), ntp)

    def sincronizar(self, envio):
        salida = io.StringIO()
        with redirect_stdout(salida):
            ok = envio._sincronizar_reloj()
        return ok, salida.getvalue()

    def test_ntp_al_primer_intento(self):
        ntp = NtpFalso(fallan=0)
        ok, _ = self.sincronizar(self.envio(ntp))
        self.assertTrue(ok)
        self.assertEqual(ntp.hosts, [("pool.ntp.org", 4)])

    def test_si_falla_un_servidor_prueba_otro(self):
        ntp = NtpFalso(fallan=1)
        ok, _ = self.sincronizar(self.envio(ntp))
        self.assertTrue(ok)
        self.assertEqual([h for h, _ in ntp.hosts], ["pool.ntp.org", "time.google.com"])

    def test_sin_ntp_usa_la_hora_de_supabase(self):
        self.ambiente._hora_por_https = lambda host, ctx, t: (2026, 12, 2, 20, 15, 3)
        ok, salida = self.sincronizar(self.envio(NtpFalso(fallan=99)))
        self.assertTrue(ok)
        self.assertEqual(self.fijada, [(2026, 12, 2, 20, 15, 3)])
        self.assertIn("hora tomada de Supabase", salida)

    def test_sin_ntp_ni_https_informa_el_motivo(self):
        def falla(host, ctx, t):
            raise OSError("ETIMEDOUT")
        self.ambiente._hora_por_https = falla
        ok, salida = self.sincronizar(self.envio(NtpFalso(fallan=99)))
        self.assertFalse(ok)
        self.assertEqual(self.fijada, [])
        self.assertIn("hora pendiente de sincronizar (pool.ntp.org", salida)
        self.assertIn("HTTPS: ETIMEDOUT", salida)

    def test_la_rotacion_sigue_en_el_siguiente_intento(self):
        self.ambiente._hora_por_https = lambda host, ctx, t: None
        ntp = NtpFalso(fallan=99)
        envio = self.envio(ntp)
        self.sincronizar(envio)
        self.sincronizar(envio)
        self.assertEqual([h for h, _ in ntp.hosts],
                         ["pool.ntp.org", "time.google.com", "time.cloudflare.com", "time.nist.gov"])


class FechaHttpTests(unittest.TestCase):
    def setUp(self):
        self.ambiente, restaurar = cargar_ambiente()
        self.addCleanup(restaurar)

    def test_lee_la_cabecera_date(self):
        self.assertEqual(self.ambiente._fecha_http(b"Date: Wed, 02 Dec 2026 20:15:03 GMT\r\n"),
                         (2026, 12, 2, 20, 15, 3))

    def test_cabecera_invalida(self):
        self.assertIsNone(self.ambiente._fecha_http(b"Date: ayer\r\n"))
        self.assertIsNone(self.ambiente._fecha_http(b"Date: Thu, 01 Jan 1970 00:00:00 GMT\r\n"))

    def test_lee_date_de_la_respuesta_https(self):
        respuesta = io.BytesIO(b"HTTP/1.1 405 Method Not Allowed\r\nServer: x\r\n"
                               b"date: Wed, 02 Dec 2026 20:15:03 GMT\r\n\r\n")
        escrito = []

        class Conexion:
            def settimeout(self, t): pass
            def connect(self, d): pass
            def write(self, datos): escrito.append(datos); return len(datos)
            def readline(self, n): return respuesta.readline(n)
            def close(self): pass

        conexion = Conexion()
        self.ambiente.socket = types.SimpleNamespace(
            AF_INET=2, SOCK_STREAM=1,
            getaddrinfo=lambda h, p, f, t: [(2, 1, 0, "", ("1.2.3.4", 443))],
            socket=lambda *a: conexion)
        contexto = types.SimpleNamespace(wrap_socket=lambda tcp, server_hostname: conexion)
        fecha = self.ambiente._hora_por_https("abc.supabase.co", contexto, 5)
        self.assertEqual(fecha, (2026, 12, 2, 20, 15, 3))
        self.assertTrue(escrito[0].startswith(b"HEAD /functions/v1/ingesta HTTP/1.1"))


if __name__ == "__main__":
    unittest.main()
