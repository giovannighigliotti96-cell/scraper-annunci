# -*- coding: utf-8 -*-
"""Ricerca riorientata sul digitale (08/12/2026, richiesta di Giovanni: "siamo troppo sul sales, io sono un digital che unisce il sales").
Prompt con il CUORE DEL RUOLO, query di ricerca digital al posto di quelle sales, Hays spento, annunci senza testo in una sezione a parte della mail,
consegna serale anche senza candidati ATS. Nessuna rete, nessuna mail. Esecuzione:  python -m pytest test_digital_al_centro.py"""
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import scraper as S  # noqa: E402

OGGI = date.today().isoformat()


def offerta(titolo, testo, prob=70, data=OGGI):
    return S.ScrapedJob(titolo, "Azienda", "LinkedIn", "https://esempio.it/" + titolo.replace(" ", "-"), data, "", "Base", 0, "Milano",
                        "ibrido", "ok", prob, "motivo", testo, valutato_da="llm")


def portali(testo):
    righe = [r.split("#", 1)[0] for r in testo.splitlines()]
    return set(re.findall(r"\b(\w+Scraper)\(\)", " ".join(righe)))


class TestPromptCuoreDelRuolo(unittest.TestCase):
    def test_il_prompt_dei_portali_chiede_il_cuore_del_ruolo(self):
        p = S._MATCH_LLM_SYSTEM_TEMPLATE
        self.assertIn("IL CUORE DEL RUOLO", p)
        self.assertIn("su quali numeri viene misurata", p)
        for parola in ("Digital", "Marketing", "Vendita"):
            self.assertIn(f"- {parola}:", p)

    def test_la_vendita_resta_sotto_45_anche_se_l_azienda_e_digitale(self):
        p = S._MATCH_LLM_SYSTEM_TEMPLATE
        self.assertRegex(p, r"Vendita.*massimo e' 45|Vendita.*massimo è 45")
        self.assertIn("SaaS", p)
        self.assertIn("Agency Sales", p)

    def test_gli_altri_ruoli_restano_sotto_45(self):
        """08/12/2026: «solo digital, digital+marketing, solo marketing o digital+sales, ma non altro e non sales pura»."""
        p = S._MATCH_LLM_SYSTEM_TEMPLATE
        self.assertRegex(p, r"- Altro:.*operations.*customer success.*Il massimo è 45")
        for nome in ("PROMPT_VALUTAZIONE_1745.md", "PROMPT_VALUTAZIONE_BLOCCO.md"):
            f = os.path.join(QUI, "ats_diretto", nome)
            if os.path.exists(f):
                self.assertRegex(open(f, encoding="utf-8").read(), r"Altro \(il cuore.*massimo 45", nome)

    def test_la_consulenza_la_decide_il_contenuto_letto_nel_testo(self):
        """08/12/2026, Giovanni: «facciamo passare la consulenza ma va letto il testo» (caso JAKALA: consulenza CRM, secondo colloquio)."""
        p = S._MATCH_LLM_SYSTEM_TEMPLATE
        riga_altro = next(r for r in p.splitlines() if r.startswith("- Altro:"))
        self.assertNotIn("consulenza", riga_altro)
        self.assertRegex(p, r"- Consulenza.*CONTENUTO del lavoro.*letto nel testo.*Digital o Marketing.*Altro")
        for nome in ("PROMPT_VALUTAZIONE_1745.md", "PROMPT_VALUTAZIONE_BLOCCO.md"):
            f = os.path.join(QUI, "ats_diretto", nome)
            if os.path.exists(f):
                self.assertIn("La consulenza (societa' di consulenza, agenzie, advisory) la decide il CONTENUTO", open(f, encoding="utf-8").read(), nome)

    def test_la_vecchia_scappatoia_del_marketing_non_c_e_piu(self):
        self.assertNotIn("vendita senza componente digitale o di marketing", S._MATCH_LLM_SYSTEM_TEMPLATE)

    def test_la_motivazione_comincia_dal_cuore(self):
        self.assertIn("la prima parola è il cuore del ruolo", S._MATCH_LLM_SYSTEM_TEMPLATE)

    def test_il_prompt_si_formatta_ancora_col_cv(self):
        self.assertIn("CV_FINTO", S._MATCH_LLM_SYSTEM_TEMPLATE.format(cv_testo="CV_FINTO"))

    def test_i_due_prompt_della_sera_hanno_la_stessa_regola(self):
        for nome in ("PROMPT_VALUTAZIONE_1745.md", "PROMPT_VALUTAZIONE_BLOCCO.md"):
            p = os.path.join(QUI, "ats_diretto", nome)
            if not os.path.exists(p):
                self.skipTest("ats_diretto non presente (solo in locale)")
            t = open(p, encoding="utf-8").read()
            self.assertIn("Cuore del ruolo", t, nome)
            self.assertNotIn("Vendita pura senza componente digitale o di marketing", t, nome)


class TestQueryDiRicerca(unittest.TestCase):
    def test_tolte_le_query_di_vendita_pura(self):
        for q in ("Head of Sales", "Responsabile Commerciale", "Country Manager"):
            self.assertNotIn(q, S.SEARCH_KEYWORDS)

    def test_aggiunte_le_query_digital(self):
        for q in ("E-commerce Sales Manager", "Performance Marketing Manager", "Marketing Automation Manager",
                  "Growth Marketing Manager", "Digital Business Development"):
            self.assertIn(q, S.SEARCH_KEYWORDS)

    def test_restano_le_formule_miste_digital_e_sales(self):
        for q in ("Digital Sales Manager", "Digital Sales & Marketing Manager", "Sales & Marketing Manager", "Responsabile Marketing e Vendite"):
            self.assertIn(q, S.SEARCH_KEYWORDS)

    def test_nessuna_query_doppia(self):
        self.assertEqual(len(S.SEARCH_KEYWORDS), len(set(S.SEARCH_KEYWORDS)))


class TestHaysSpento(unittest.TestCase):
    def test_hays_non_gira_in_nessuno_dei_due_ingressi(self):
        manuale = open(os.path.join(QUI, "run_manual_scrape.py"), encoding="utf-8").read()
        sorgente = open(os.path.join(QUI, "scraper.py"), encoding="utf-8").read()
        job = sorgente[sorgente.index("def esegui_scraping_job"):]
        job = job[:job.index("\ndef ", 10)]
        self.assertNotIn("HaysScraper", portali(manuale))
        self.assertNotIn("HaysScraper", portali(job))


class TestSezioneSenzaTesto(unittest.TestCase):
    def test_separa_per_lunghezza_del_testo(self):
        buona = offerta("Digital Marketing Manager", "x" * 900)
        vuota = offerta("Outside Sales Representative", "Outside Sales Representative")
        con, senza = S.separa_senza_testo([buona, vuota])
        self.assertEqual([j.title for j in con], ["Digital Marketing Manager"])
        self.assertEqual([j.title for j in senza], ["Outside Sales Representative"])

    def test_il_testo_troppo_scarno_per_il_modello_va_nella_sezione(self):
        for m in ("L'annuncio è troppo scarno per valutarlo: restano due righe", "Annuncio troppo scarno per valutarlo"):
            j = offerta("SEO Specialist", "x" * 900, prob=50)
            j.motivazione = m
            con, senza = S.separa_senza_testo([j])
            self.assertEqual((con, [x.title for x in senza]), ([], ["SEO Specialist"]), m)

    def test_al_massimo_dieci_le_piu_recenti(self):
        vuote = [offerta(f"Ruolo {i}", "", data=f"2026-11-{10 + i:02d}") for i in range(14)]
        _, senza = S.separa_senza_testo(vuote)
        self.assertEqual(len(senza), S.MAX_SENZA_TESTO)
        self.assertEqual(S.MAX_SENZA_TESTO, 10)
        self.assertEqual(senza[0].title, "Ruolo 13")

    def test_la_mail_le_mostra_in_fondo_senza_punteggio(self):
        buona = offerta("Digital Marketing Manager", "x" * 900, prob=80)
        vuota = offerta("Sr Partner Sales Manager", "", prob=50)
        html = S._corpo_html([buona], {"Milano": [buona]}, {}, [], [], {}, {}, {"offerte": [], "autocandidature": []}, "08/12/2026",
                             senza_testo=[vuota])
        testo = S._corpo_testo([buona], {"Milano": [buona]}, {}, [], [], {}, {}, {"offerte": [], "autocandidature": []}, senza_testo=[vuota])
        for corpo in (html, testo):
            self.assertIn("senza descrizione, da aprire", corpo.lower())
            self.assertIn("Sr Partner Sales Manager", corpo)
            self.assertGreater(corpo.index("Sr Partner Sales Manager"), corpo.index("Digital Marketing Manager"))
        self.assertNotIn("50%", html[html.index("Senza descrizione"):])

    def test_senza_offerte_vuote_la_mail_non_cambia(self):
        buona = offerta("Digital Marketing Manager", "x" * 900)
        args = ([buona], {"Milano": [buona]}, {}, [], [], {}, {}, {"offerte": [], "autocandidature": []})
        self.assertEqual(S._corpo_testo(*args), S._corpo_testo(*args, senza_testo=[]))
        self.assertNotIn("Senza descrizione", S._corpo_html(*args, "08/12/2026"))


class TestTettoPerCuore(unittest.TestCase):
    """Prova del 9 dell'08/12: su 351 offerte il modello ha dato 50 a due «Altro» (consulenze PwC). La regola non si affida solo al modello:
    se la motivazione dichiara Vendita o Altro, il punteggio si ferma a 45, sotto la soglia di 50."""

    def test_vendita_e_altro_si_fermano_a_45(self):
        for m in ("Vendita: quota sui clienti enterprise.", "Altro: consulenza advisory.", "  vendita/consulenza: origination", "Altro (operations): turni"):
            self.assertEqual(S.limita_per_cuore(70, m), 45, m)

    def test_digital_e_marketing_restano(self):
        for m in ("Digital: traffico e-commerce.", "Marketing: brand B2B.", "Marketing/strategia commerciale: sconti", "Doppione: stessa offerta"):
            self.assertEqual(S.limita_per_cuore(70, m), 70, m)

    def test_sotto_45_non_cambia(self):
        self.assertEqual(S.limita_per_cuore(30, "Vendita: quota"), 30)

    def test_vale_per_la_risposta_dei_modelli(self):
        r = S._leggi_valutazione({"probabilita": 72, "motivazione": "Altro: customer success su clienti SaaS.", "modalita": "ibrido"})
        self.assertEqual(r[0], 45)

    def test_vale_per_la_valutazione_serale_di_claude(self):
        import coda_ats as C
        coda = [{"title": "Customer Success Manager", "company": "X", "city": "Milano", "link": "https://es.it/jobs/1", "portal": "LinkedIn"}]
        nuova, rimosse, _ = C.applica_valutazioni(coda, {S.get_job_id("https://es.it/jobs/1"): {"p": 70, "m": "Altro: customer success."}})
        self.assertEqual((nuova, [p for _, p in rimosse]), ([], [45]))
        voce = C.voce_coda({"titolo": "AE", "azienda": "X", "link": "https://es.it/2", "citta": "Milano"}, {"p": 80, "m": "Vendita: quota."})
        self.assertEqual(voce["probabilita"], 45)


class TestNonValutateTrattenute(unittest.TestCase):
    """08/12/2026, decisione di Giovanni: un'offerta che nessun modello ha valutato (punteggio a parole chiave) non arriva: resta in coda per
    Claude della sera dopo. Quelle senza testo arrivano comunque, nella loro sezione."""

    def _gira(self, offerte):
        from unittest import mock
        inviate, salvate = [], []
        with mock.patch.object(S, "load_giornaliere", return_value=[j.to_dict() for j in offerte]), \
             mock.patch.object(S, "arricchisci_offerte_con_llm", side_effect=lambda o, scadenza=None: o), \
             mock.patch.object(S, "invia_email", side_effect=lambda o: inviate.extend(o) or True), \
             mock.patch.object(S, "save_giornaliere", side_effect=lambda d: salvate.extend(d)):
            S.invia_email_job()
        return [j.title for j in inviate], [d["title"] for d in salvate]

    def test_l_euristica_con_testo_resta_in_coda(self):
        valutata = offerta("Digital Marketing Manager", "x" * 900)
        euristica = offerta("National Account Manager", "y" * 900)
        euristica.valutato_da = "euristica"
        vuota = offerta("Outside Sales", "")
        vuota.valutato_da = "euristica"
        inviate, in_coda = self._gira([valutata, euristica, vuota])
        self.assertEqual(sorted(inviate), ["Digital Marketing Manager", "Outside Sales"])
        self.assertEqual(in_coda, ["National Account Manager"])

    def test_tutte_valutate_la_coda_si_svuota(self):
        inviate, in_coda = self._gira([offerta("Digital Marketing Manager", "x" * 900)])
        self.assertEqual((inviate, in_coda), (["Digital Marketing Manager"], []))

    def test_il_workflow_non_toglie_dalla_coda_le_trattenute(self):
        wf = open(os.path.join(QUI, ".github", "workflows", "email.yml"), encoding="utf-8").read()
        self.assertIn("cp offerte_giornaliere.json /tmp/trattenute.json", wf)
        self.assertIn("/tmp/trattenute.json", wf[wf.index("link_inviati"):])


class TestConsegnaSenzaCandidatiAts(unittest.TestCase):
    """01 e 02/12/2026: il giro ATS si e' interrotto (PC), mancava candidati.json e la consegna buttava via anche la valutazione di Claude sui portali."""

    def _cartella(self, **file):
        d = tempfile.mkdtemp()
        for nome, contenuto in file.items():
            with open(os.path.join(d, nome + ".json"), "w", encoding="utf-8") as f:
                json.dump(contenuto, f)
        return d

    def test_solo_la_valutazione_dei_portali_si_consegna_lo_stesso(self):
        import pubblica_offerte_ats as P
        d = self._cartella(valutazioni_coda={"123": {"p": 70, "m": "ok", "mod": "ibrido", "ral": ""}})
        cand, val, vc = P.dati_consegna(d)
        self.assertEqual((cand, val), ([], {}))
        self.assertIn("123", vc)

    def test_niente_di_niente_resta_un_errore(self):
        import pubblica_offerte_ats as P
        with self.assertRaises(SystemExit):
            P.dati_consegna(self._cartella())

    def test_con_i_candidati_ats_tutto_come_prima(self):
        import pubblica_offerte_ats as P
        d = self._cartella(candidati=[{"n": 1}], valutazioni={"1": {"p": 60}})
        cand, val, vc = P.dati_consegna(d)
        self.assertEqual(cand, [{"n": 1}])
        self.assertIsNone(vc)


if __name__ == "__main__":
    unittest.main()
