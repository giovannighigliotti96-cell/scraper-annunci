# -*- coding: utf-8 -*-
"""Le offerte degli ATS diretti, gia' VALUTATE, entrano nella coda della mail unica "Job Alert" (offerte_giornaliere.json) - 09/11/2026.

Non invia nulla e non scrive nulla da solo: `prepara` e' una funzione pura che da candidati + valutazioni produce le voci per la coda,
con GLI STESSI CRITERI dei portali: soglia 50, link gia' visto, ripubblicazioni gia' recapitate (titolo+azienda dallo storico), doppioni nel lotto.
La pubblicazione su git e' in pubblica_offerte_ats.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scraper as S  # noqa: E402

PORTALE_ATS = S.PORTALE_ATS
SOGLIA = 50
MODELLO = "Claude Sonnet 5.5 (testo intero dell'annuncio, valutato in chat)"


def _modalita(testo):
    t = (testo or "").strip().lower()
    return "unverified" if t in ("", "non indicata", "n.d.", "non specificata") else t


def voce_coda(o, v):
    """Una voce nel formato di offerte_giornaliere.json (lo stesso di ScrapedJob.to_dict)."""
    p = S.limita_per_titolo(S.limita_per_cuore(int(v["p"]), v.get("m", "")), o["titolo"])          # Vendita/Altro al massimo 45 (08/12/2026)
    return {
        "title": o["titolo"], "company": o["azienda"], "portal": PORTALE_ATS, "link": o["link"],
        "date": o.get("data") or "", "snippet": "",
        "match_level": "Alto" if p >= 75 else "Medio" if p >= 60 else "Base", "match_count": 0,
        "city": o["citta"], "work_mode": _modalita(v.get("mod")), "fetch_status": "ok",
        "probabilita": p, "motivazione": v.get("m", ""), "testo_completo": o.get("testo_pieno", ""),
        "ral": v.get("ral", "") or "", "dettaglio_modalita": "", "valutato_da": "llm", "modello": MODELLO, "recruiter": "",
    }


def prepara(candidati, valutazioni, viste, coda, soglia=SOGLIA):
    """-> (voci per la coda, job_id da aggiungere a offerte_viste, scartate [(ScrapedJob, motivo)])"""
    voci = []
    for o in candidati:
        v = valutazioni.get(str(o["n"]))
        if v is not None and S.limita_per_titolo(S.limita_per_cuore(int(v["p"]), v.get("m", "")), o["titolo"]) >= soglia:
            voci.append(voce_coda(o, v))
    jobs = [S.ScrapedJob.from_dict(x) for x in voci]
    firme_coda = set()
    for d in coda:
        try:
            firme_coda.add(S.firma_forte(d.get("title", ""), d.get("company", ""), d.get("city", "")))
        except Exception:
            continue
    # storico delle offerte gia' RECAPITATE: qui il confronto e' sul nome base dell'azienda e sul titolo, senza la citta' (nello storico spesso e' diversa/mancante)
    firme_storico = {S.firma_forte(x.get("titolo", ""), x.get("azienda", ""))[:2] for x in S.carica_storico_offerte()
                     if isinstance(x, dict) and S.firma_forte(x.get("titolo", ""), x.get("azienda", ""))}
    nuove = S.dedup_offerte(jobs, set(viste))              # link gia' visto, ripubblicazione gia' recapitata, doppione nel lotto: come per i portali
    ids = {id(j) for j in nuove}
    tenute, scartate = [], []
    for j in jobs:
        if id(j) not in ids:
            scartate.append((j, "gia' visto, ripubblicazione gia' recapitata o doppione nel lotto"))
            continue
        f = S.firma_forte(j.title, j.company, j.city)
        if f and f[:2] in firme_storico:
            scartate.append((j, "ripubblicazione: stesso titolo e azienda (anche con altra forma societaria) gia' recapitati"))
            continue
        if f and f in firme_coda:
            scartate.append((j, "gia' nella coda di oggi (offerta di portale)"))
            continue
        tenute.append(j)
    return [j.to_dict() for j in tenute], [S.get_job_id(j.link) for j in tenute], scartate


def applica_valutazioni(coda, valutazioni, soglia=SOGLIA):
    """La MIA valutazione sostituisce quella di Groq su tutte le voci della coda (formato di produzione: una sola mail, un solo valutatore).

    valutazioni: {job_id (get_job_id del link): {"p", "m", "mod", "ral"}}. Ritorna (coda nuova, rimosse [(voce, punteggio)] sotto soglia, voci senza mia valutazione).
    Le voci senza mia valutazione restano com'erano e vengono segnalate: chi consegna decide se valutarle prima o lasciarle."""
    nuova, rimosse, senza = [], [], []
    for v in coda:
        val = valutazioni.get(S.get_job_id(v.get("link", "")))
        if val is None:
            senza.append(v)
            nuova.append(v)
            continue
        p = S.limita_per_titolo(S.limita_per_cuore(int(val["p"]), val.get("m", "")), v.get("title"))          # Vendita/Altro al massimo 45 (08/12/2026)
        if p < soglia:
            rimosse.append((v, p))
            continue
        v = dict(v)
        v.update({"probabilita": p, "motivazione": val.get("m", ""), "work_mode": _modalita(val.get("mod")), "ral": val.get("ral", "") or "",
                  "match_level": "Alto" if p >= 75 else "Medio" if p >= 60 else "Base", "valutato_da": "llm", "modello": MODELLO})
        nuova.append(v)
    return nuova, rimosse, senza
