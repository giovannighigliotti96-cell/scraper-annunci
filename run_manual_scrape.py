#!/usr/bin/env python3
"""
Script per eseguire manualmente uno scraping completo.
Simula l'esecuzione schedulata delle 09:00 o 12:00.
"""
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from aziende_dirette import AziendeDiretteScraper
from scraper import (
    LinkedInScraper, MichaelPageScraper, PagePersonnelScraper,
    WyserScraper, LhhScraper, GiGroupScraper, ManpowerScraper,
    IQMSelezioneScraper, PraxiScraper, AntalScraper, HaysScraper,
    ReverseGroupScraper, AdamiScraper, JobsChScraper,
    CITIES, load_viste, save_viste, load_giornaliere,
    save_giornaliere, filtra_offerte_per_citta,
    dedup_offerte, aggiorna_stato_portali, arricchisci_offerte_con_llm,
    invia_alert_immediato, accumula_segnalazioni_aziende, recupera_testi_mancanti
)
from state_io import atomic_write_json

if __name__ == "__main__":
    print("="*70)
    print(f"SCRAPING MANUALE — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    print()

    scrapers = [
        LinkedInScraper(),
        JobsChScraper(),        # solo Ticino: negli altri cicli esce subito. Va qui E in esegui_scraping_job: il workflow lancia questo script (il 19/11 era solo li' e non girava)
        MichaelPageScraper(),
        WyserScraper(),
        LhhScraper(),
        IQMSelezioneScraper(),
        PraxiScraper(),
        # HaysScraper() spento l'08/12/2026: zero offerte grezze da 102 run consecutivi.
        ReverseGroupScraper(),
        # Siti careers delle grandi aziende, letti alla fonte (ATS): un
        # "portale" solo per la pipeline, molte aziende dentro.
        AziendeDiretteScraper(),
    # Spenti il 06/10/2026 dopo 122 run consecutivi a zero offerte grezze:
    # PagePersonnel (reindirizza a MichaelPage, e' un doppione), Manpower
    # (offerte di tutt'altro mercato), Antal (API 401 senza token pubblico),
    # Adami (boutique troppo piccola). In un mese non hanno consegnato una
    # sola offerta, e ogni run spendeva tempo su di loro. Spento anche
    # GiGroup il 06/10/2026: cinque minuti per restituire due offerte
    # (fa 18 ricerche per parola chiave con 2 secondi di pausa fissa) e
    # nessuna consegnata in un mese.
    ]

    print(f"Avvio scraping con {len(scrapers)} portali...")
    print()

    tutte_le_offerte = []
    # Conteggio delle offerte GREZZE per portale (prima dei filtri città/modalità),
    # sommato sulle tre città: alimenta il canarino salute-portali che segnala in
    # email un portale fermo a zero da troppi run — vedi aggiorna_stato_portali().
    conteggi_grezzi = {s.portal_name: 0 for s in scrapers}
    errori_portali = {}

    for city_name, city_config in CITIES.items():
        print(f"  {city_name}:")
        for scraper in scrapers:
            print(f"    {scraper.portal_name}...", end=" ", flush=True)
            try:
                offerte_scraper = scraper.scrape(city_name, city_config)
                conteggi_grezzi[scraper.portal_name] += len(offerte_scraper)
                tutte_le_offerte.extend(filtra_offerte_per_citta(offerte_scraper, city_config))
                # flush: senza, i timestamp nel log di GitHub non sono
                # attribuibili al portale giusto e diagnosticare un
                # rallentamento diventa impossibile (06/10/2026: dieci minuti
                # non assegnabili a nessuno).
                print(f"OK {len(offerte_scraper)} offerte", flush=True)
            except Exception as e:
                errori_portali[scraper.portal_name] = f"{type(e).__name__}: {e}"
                print(f"ERRORE: {str(e)[:80]}", flush=True)
        print()

    aggiorna_stato_portali(conteggi_grezzi, errori_portali)

    # Aziende target: pagine careers monitorate a rotazione, sezione a parte
    # nell'email. Isolato in try/except come sopra: e' un canale accessorio.
    try:
        import aziende_target
        # Avviso prima: controlla 50 aziende provando fino a dodici percorsi
        # ciascuna, e il 06/10/2026 ha preso undici minuti in silenzio, che nel
        # log sembravano un blocco.
        print("Aziende target: controllo pagine careers (puo' richiedere minuti)...", flush=True)
        off_az, auto_az = aziende_target.controlla_aziende_target()
        if off_az or auto_az:
            accumula_segnalazioni_aziende(off_az, auto_az)
            print(f"Aziende target: {len(off_az)} posizioni aperte, {len(auto_az)} da autocandidatura")
    except Exception as e:
        print(f"Monitoraggio aziende target fallito: {str(e)[:90]}")

    # Deduplicazione (logica condivisa con esegui_scraping_job in scraper.py:
    # match_level/work_mode/probabilita/motivazione sono già stati calcolati una
    # volta dentro scraper.scrape(), dedup_offerte non li ricalcola).
    viste = load_viste()
    nuove_offerte = dedup_offerte(tutte_le_offerte, viste)
    save_viste(viste)

    # Valutazione semantica solo sulle offerte superstiti (vedi
    # arricchisci_offerte_con_llm): stessa scelta di esegui_scraping_job.
    print(f"Valutazione semantica di {len(nuove_offerte)} offerte...")
    # Il valore di ritorno e' la lista FILTRATA: arricchisci_offerte_con_llm
    # scarta le offerte che, lette dall'LLM, restano sotto la soglia minima.
    # Secondo giro, lento, per le offerte rimaste senza testo (08/12/2026): senza testo non si possono giudicare.
    recupera_testi_mancanti(nuove_offerte)
    nuove_offerte = arricchisci_offerte_con_llm(nuove_offerte)

    # Alert immediato per le offerte ad alta affinita': il valore sta nel
    # candidarsi lo stesso giorno, non nove ore dopo (vedi invia_alert_immediato).
    segnalate = invia_alert_immediato(nuove_offerte)
    if segnalate:
        print(f"Alert immediato inviato per {segnalate} offerte sopra la soglia.")

    giornaliere = load_giornaliere()
    for job in nuove_offerte:
        giornaliere.append(job.to_dict())
    save_giornaliere(giornaliere)

    # Delta di SOLE le offerte trovate in QUESTO run (non l'intero accumulo
    # locale, che include offerte già presenti prima di questo run): il workflow
    # lo usa per il merge invece di offerte_giornaliere.json intero, altrimenti
    # riaggiungerebbe al remoto offerte già rimosse nel frattempo da un run
    # email.yml concorrente (l'email.yml le rimuove dal remoto dopo l'invio,
    # ma questo processo le aveva già caricate in memoria prima di quel momento).
    atomic_write_json("nuove_offerte_run.json", [job.to_dict() for job in nuove_offerte], ensure_ascii=False, indent=2)

    print()
    print("="*70)
    print("SCRAPING COMPLETATO")
    print("="*70)
    print()
    print(f"Totale offerte trovate (inclusi duplicati): {len(tutte_le_offerte)}")
    print(f"Nuove offerte (dopo dedup): {len(nuove_offerte)}")
    print(f"Offerte giornaliere accumulate: {len(giornaliere)}")

    if nuove_offerte:
        print()
        print("Nuove offerte:")
        for i, job in enumerate(nuove_offerte, 1):
            print(f"  {i}. [{job.portal}] {job.title} — {job.company} ({job.city}, {job.work_mode})")
            print(f"     {job.link[:100]}")
    else:
        print()
        print("Nessuna nuova offerta trovata (tutte gia' viste in precedenza).")

    print()
