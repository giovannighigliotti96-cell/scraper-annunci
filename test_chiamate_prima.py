# -*- coding: utf-8 -*-
"""Piu' possibilita' di essere chiamato (08/12/2026): avviso immediato da 70, Gemini con piu' tempo per gli annunci lunghi che Groq rifiuta,
testo recuperato per LHH e per gli annunci LinkedIn rimasti senza testo, ricerche in italiano per le PMI. Nessuna rete. python -m pytest test_chiamate_prima.py"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scraper as S  # noqa: E402


def offerta(titolo, testo, link):
    return S.ScrapedJob(titolo, "Azienda", "LinkedIn", link, "2026-12-08", "", "Base", 0, "Milano", "ibrido", "http_error", 50, "", testo)


class TestAvvisoImmediato(unittest.TestCase):
    def test_soglia_a_70(self):
        self.assertEqual(S.SOGLIA_ALERT_IMMEDIATO, 70)


class TestGeminiPiuTempo(unittest.TestCase):
    def test_timeout_almeno_due_minuti_ma_sotto_il_limite_della_chiamata(self):
        self.assertGreaterEqual(S.GEMINI_TIMEOUT_MS, 120_000)
        self.assertLess(S.GEMINI_TIMEOUT_MS / 1000, S.LIMITE_CHIAMATA_LLM_S)


class TestRicercheInItaliano(unittest.TestCase):
    def test_ci_sono_le_formule_italiane_delle_pmi(self):
        for q in ("Responsabile E-commerce", "Responsabile Marketing Digitale", "Responsabile CRM"):
            self.assertIn(q, S.SEARCH_KEYWORDS)
        self.assertEqual(len(S.SEARCH_KEYWORDS), len(set(S.SEARCH_KEYWORDS)))


class TestTestoLhh(unittest.TestCase):
    """I link LHH (myportal) sono pagine che si costruiscono nel browser: il testo sta nella pagina pubblica jobDescriptionUrl (JobPosting)."""

    def test_il_testo_si_scarica_da_job_description_url_e_il_link_resta(self):
        risposta = mock.Mock(status_code=200)
        risposta.json.return_value = {"jobs": [{"jobTitle": "Digital Marketing Manager", "brandName": "Cliente", "jobId": "1",
                                                "applyUri": "https://myportal.lhh.com/it/it/application/job-description/JN-1",
                                                "jobDescriptionUrl": "https://www.lhh.com/it-it/cerca-lavoro/digital-marketing-manager/jn-1",
                                                "cityName": "Milano", "postedDate": "2026-12-08", "description": ""}],
                                       "pagination": {"total": 1}}
        scaricate = []
        with mock.patch.object(S, "SEARCH_KEYWORDS", ["Digital Marketing Manager"]), \
             mock.patch.object(S.curl_requests, "post", return_value=risposta), \
             mock.patch.object(S, "prefetch_pagine", side_effect=lambda urls: scaricate.extend(urls)), \
             mock.patch.object(S, "calcola_punteggio_e_modalita",
                               side_effect=lambda url, *a, **k: (scaricate.append(url), ("Base", 0, "ibrido", "ok", 50, "", "testo " * 100))[1]):
            jobs = S.LhhScraper().scrape("Genova", S.CITIES["Genova"])
        self.assertEqual([j.link for j in jobs], ["https://myportal.lhh.com/it/it/application/job-description/JN-1"])
        self.assertTrue(scaricate)
        self.assertTrue(all(u.startswith("https://www.lhh.com/it-it/cerca-lavoro/") for u in scaricate), scaricate)


class TestSecondoGiroTesti(unittest.TestCase):
    def test_recupera_solo_quelli_senza_testo(self):
        vuota = offerta("Growth Manager", "Growth Manager", "https://it.linkedin.com/jobs/view/growth-manager-at-x-4499000001")
        piena = offerta("CRM Manager", "x" * 900, "https://it.linkedin.com/jobs/view/crm-manager-at-y-4499000002")
        chiesti = []

        def finto_get(url, **k):
            chiesti.append(url)
            return mock.Mock(status_code=200, text="<html><div class='description'>" + "Descrizione vera. " * 60 + "</div></html>")
        with mock.patch.object(S, "_safe_get", side_effect=finto_get):
            n = S.recupera_testi_mancanti([vuota, piena], pausa=0)
        self.assertEqual(n, 1)
        self.assertEqual(chiesti, ["https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/4499000001"])
        self.assertIn("Descrizione vera.", vuota.testo_completo)
        self.assertEqual(vuota.fetch_status, "ok")
        self.assertEqual(piena.testo_completo, "x" * 900)

    def test_rispetta_il_massimo_e_gli_errori_non_fermano(self):
        vuote = [offerta(f"Ruolo {i}", "", f"https://esempio.it/job/{i}") for i in range(5)]
        with mock.patch.object(S, "_safe_get", side_effect=Exception("rete")):
            self.assertEqual(S.recupera_testi_mancanti(vuote, pausa=0, massimo=3), 0)

    def test_il_secondo_giro_c_e_in_entrambi_gli_ingressi(self):
        qui = os.path.dirname(os.path.abspath(__file__))
        manuale = open(os.path.join(qui, "run_manual_scrape.py"), encoding="utf-8").read()
        sorgente = open(os.path.join(qui, "scraper.py"), encoding="utf-8").read()
        job = sorgente[sorgente.index("def esegui_scraping_job"):]
        job = job[:job.index("\ndef ", 10)]
        for testo in (manuale, job):
            self.assertLess(testo.index("recupera_testi_mancanti("), testo.index("arricchisci_offerte_con_llm("))


if __name__ == "__main__":
    unittest.main()
