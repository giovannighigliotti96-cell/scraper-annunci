# -*- coding: utf-8 -*-
"""LinkedIn risponde 429 (troppe richieste) a una ricerca ogni tanto (misurato il 09/12/2026: 2 su 12). Prima la ricerca veniva abbandonata
senza riprovare e senza traccia nel log: si perdevano proprio le query digital. Nessuna rete. python -m pytest test_linkedin_429.py"""
import logging
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scraper as S  # noqa: E402


def risposta(codice, headers=None):
    r = mock.Mock(status_code=codice, text="<html></html>")
    r.headers = headers or {}
    return r


class TestGetConRiprova(unittest.TestCase):
    def test_un_429_poi_200_restituisce_la_risposta_buona(self):
        with mock.patch.object(S.requests, "get", side_effect=[risposta(429), risposta(200)]) as g, \
             mock.patch.object(S.time, "sleep") as dorme:
            r = S.get_con_riprova("http://x", {}, {}, 12, etichetta="q")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(g.call_count, 2)
        dorme.assert_called()

    def test_429_sempre_si_arrende_dopo_i_tentativi_e_lo_scrive_nel_log(self):
        with mock.patch.object(S.requests, "get", return_value=risposta(429)) as g, \
             mock.patch.object(S.time, "sleep"), self.assertLogs(level=logging.WARNING) as log:
            r = S.get_con_riprova("http://x", {}, {}, 12, etichetta="Growth Manager - Milano")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(g.call_count, S.LINKEDIN_TENTATIVI)
        self.assertTrue(any("Growth Manager - Milano" in m and "429" in m for m in log.output))

    def test_retry_after_della_risposta_viene_rispettato_ma_con_un_tetto(self):
        with mock.patch.object(S.requests, "get", side_effect=[risposta(429, {"Retry-After": "9999"}), risposta(200)]), \
             mock.patch.object(S.time, "sleep") as dorme:
            S.get_con_riprova("http://x", {}, {}, 12, etichetta="q")
        self.assertLessEqual(dorme.call_args[0][0], S.LINKEDIN_PAUSA_MAX_S)

    def test_altri_errori_non_si_riprovano(self):
        with mock.patch.object(S.requests, "get", return_value=risposta(404)) as g, mock.patch.object(S.time, "sleep"):
            r = S.get_con_riprova("http://x", {}, {}, 12, etichetta="q")
        self.assertEqual((r.status_code, g.call_count), (404, 1))


if __name__ == "__main__":
    unittest.main()
