# -*- coding: utf-8 -*-
"""Mail del 09/12/2026: i modelli piccoli hanno aggirato il tetto scrivendo un cuore diverso da Vendita/Altro ("Business Development:") o
chiamando Digital un ruolo da fondatore o da product manager di software; e il canarino segnalava portali spenti da tempo. Nessuna rete.
python -m pytest test_cuore_etichette.py"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scraper as S  # noqa: E402


class TestTettoSuEtichetteAggirate(unittest.TestCase):
    def test_business_development_e_vendita(self):
        self.assertEqual(S.limita_per_cuore(75, "Business Development: obiettivo principale e' acquisire clienti end-user."), 45)

    def test_altre_etichette_di_vendita_e_altro(self):
        for m in ("Sales: quota su nuovi clienti", "Commerciale: portafoglio", "Operations: logistica", "Product: roadmap di un'app", "Strategia: piano d'impresa"):
            self.assertEqual(S.limita_per_cuore(80, m), 45, m)

    def test_business_manager_it_di_akkodis_del_09_12(self):
        self.assertEqual(S.limita_per_cuore(78, "Business: gestione P&L, budgeting e sviluppo clienti."), 45)

    def test_digital_e_marketing_non_cambiano(self):
        for m in ("Digital: campagne a pagamento", "Marketing: brand e comunicazione", "  Digital: lead generation"):
            self.assertEqual(S.limita_per_cuore(80, m), 80, m)

    def test_il_tetto_non_alza_un_punteggio_gia_basso(self):
        self.assertEqual(S.limita_per_cuore(30, "Altro: finanza"), 30)

    def test_una_parola_che_comincia_come_vendita_ma_e_un_altra_non_scatta(self):
        self.assertEqual(S.limita_per_cuore(80, "Digital: vendite online su e-commerce"), 80)


class TestTettoSuTitoliDiVendita(unittest.TestCase):
    """10/12/2026: osapiens «Senior Account Executive Italy - Digital Sales» (quota, demo, chiusura) era a 90 perche' il modello l'aveva chiamato Digital."""

    def test_titoli_di_vendita_pura_a_45(self):
        for t in ("Senior Account Executive Italy - Digital Sales", "Account Executive", "KEY ACCOUNT MANAGER | COMMERCIALE B2B | NORD ITALIA",
                  "Territory Manager |Johnson & Johnson MedTech | Nord-Est Italy", "Team Lead BDR", "SDR - Sales Development Representative",
                  "PMC SIP-Outside Sales Representative VIII", "Area Manager", "National Account Manager", "Sr Partner Sales Manager"):
            self.assertEqual(S.limita_per_titolo(90, t), 45, t)

    def test_i_ruoli_digital_e_marketing_non_cambiano(self):
        for t in ("E-Commerce Business Developer", "CRM Campaign Specialist", "Growth Marketer", "Head of Digital Marketing",
                  "Digital Account Manager Italy - Burson", "Social Media Account Manager", "Marketing Account Manager",
                  "Digital Sales Manager e-commerce", "Responsabile E-commerce"):
            self.assertEqual(S.limita_per_titolo(90, t), 90, t)

    def test_non_alza_un_punteggio_basso(self):
        self.assertEqual(S.limita_per_titolo(30, "Account Executive"), 30)

    def test_titolo_vuoto_o_none(self):
        self.assertEqual(S.limita_per_titolo(80, ""), 80)
        self.assertEqual(S.limita_per_titolo(80, None), 80)


class TestPromptNomina(unittest.TestCase):
    def test_il_prompt_dice_dove_vanno_i_casi_che_sono_sfuggiti(self):
        p = S._MATCH_LLM_SYSTEM_TEMPLATE
        self.assertIn("Business Development", p)
        self.assertIn("fondatore", p.lower())
        self.assertIn("retail", p.lower())
        self.assertIn("nessun'altra", p)


class TestCanarinoSoloPortaliAttivi(unittest.TestCase):
    def _stato(self, voci):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(voci, f)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_i_portali_spenti_non_vengono_segnalati(self):
        voci = {n: {"run_a_zero": 130, "ultime_offerte": 0} for n in ("Adami", "Antal", "Hays", "Manpower", "PagePersonnel", "GiGroup")}
        voci["JobsCh"] = {"run_a_zero": 130, "ultime_offerte": 0}
        with mock.patch.object(S, "STATO_PORTALI_FILE", self._stato(voci)):
            righe = S.portali_sospetti()
        self.assertEqual(len(righe), 1)
        self.assertTrue(righe[0].startswith("JobsCh"))


if __name__ == "__main__":
    unittest.main()
