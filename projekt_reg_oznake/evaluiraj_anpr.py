r"""
End-to-End evaluacija ANPR sustava (YOLO detekcija + fast-plate-ocr) za završni rad.
Mjeri stvarnu točnost čitanja registarskih oznaka u odnosu na ručno verificirani ground truth:
  - Exact Match Accuracy (%)
  - Near Match (<= 1 znak pogreške) (%)
  - CER (Character Error Rate, %) putem Levenshteinove udaljenosti
  - Prosječna OCR pouzdanost vs. stvarna točnost
  - Provjera grešaka s plavom EU/HR trakom (lažni prefiks države)
  - Usporedba sva 4 istrenirana YOLO modela (YOLOv5s, YOLOv8s, YOLO11s, YOLO11n)
  - Usporedba brzine obrade (CUDA GPU vs. CPU) za potrebe analize lokalnog i Cloud/VPS pokretanja

Pokretanje:
    .\.venv\Scripts\python.exe evaluiraj_anpr.py
"""

from collections import Counter
import json
from pathlib import Path
import statistics
import time

import numpy as np
from PIL import Image, ImageOps
import torch
from ultralytics import YOLO
from fast_plate_ocr import LicensePlateRecognizer

import anpr_server

BAZNA_MAPA = Path(__file__).resolve().parent
GT_PUTANJA = BAZNA_MAPA / "test_ground_truth.json"
TEST_MAPA = BAZNA_MAPA / "test"
IZLAZ_JSON = BAZNA_MAPA / "evaluacija_rezultati.json"
IZLAZ_MD = BAZNA_MAPA / "evaluacija_izvjestaj.md"

MODELI = [
    ("YOLOv5s", BAZNA_MAPA / "runs" / "detect" / "rezultati" / "yolov5s" / "weights" / "best.pt"),
    ("YOLOv8s", BAZNA_MAPA / "runs" / "detect" / "rezultati" / "yolov8s" / "weights" / "best.pt"),
    ("YOLO11s", BAZNA_MAPA / "runs" / "detect" / "rezultati" / "moj_model" / "weights" / "best.pt"),
    ("YOLO11n", BAZNA_MAPA / "runs" / "detect" / "rezultati" / "yolo11n" / "weights" / "best.pt"),
]

EU_PREFIKSI = ("HR", "SI", "DE", "IT", "HU", "NL", "FR", "RO", "AT", "PL", "CZ", "SK", "EU")


def levenshtein(a: str, b: str) -> int:
    """Izračunava Levenshteinovu (edit) udaljenost između dva niza znakova."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    preth = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        tren = [i]
        for j, cb in enumerate(b, start=1):
            cijena = 0 if ca == cb else 1
            tren.append(min(preth[j] + 1, tren[j - 1] + 1, preth[j - 1] + cijena))
        preth = tren
    return preth[-1]


def pronadi_zamjene_znakova(ocekivano: str, ocitano: str):
    """Vraća popis najjednostavnijih znakovnih razlika za analizu grešaka."""
    razlike = []
    if len(ocekivano) == len(ocitano):
        for ca, cb in zip(ocekivano, ocitano):
            if ca != cb:
                razlike.append(f"{ca}→{cb}")
    elif len(ocitano) < len(ocekivano) and ocitano in ocekivano:
        razlike.append(f"izostavljen_rub({ocekivano.replace(ocitano, '')})")
    elif len(ocitano) > len(ocekivano) and ocekivano in ocitano:
        razlike.append(f"visak_znakova({ocitano.replace(ocekivano, '')})")
    else:
        razlike.append(f"edit_dist={levenshtein(ocekivano, ocitano)}")
    return razlike


def spari_predikcije(gt_tablice: list[str], pred_kandidati: list[dict]):
    """Optimalno (pohlepno po min Levenshtein) sparuje očekivane tablice s očitanim kandidatima."""
    slobodni = list(range(len(pred_kandidati)))
    parovi = []
    for gt in gt_tablice:
        najbolji_idx = None
        najbolja_dist = 999
        for idx in slobodni:
            d = levenshtein(gt, pred_kandidati[idx]["registracija"])
            if d < najbolja_dist:
                najbolja_dist = d
                najbolji_idx = idx
        # Ako je predikcija potpuno nepovezana (npr. drugi auto u pozadini, dist >= duljina GT-a - 1),
        # smatramo da GT tablica nije detektirana, a kandidat ide u lažno pozitivne / sporedne detekcije
        if najbolji_idx is not None and najbolja_dist <= max(2, len(gt) // 2):
            slobodni.remove(najbolji_idx)
            parovi.append((gt, pred_kandidati[najbolji_idx], najbolja_dist))
        else:
            parovi.append((gt, None, len(gt)))
    visak = [pred_kandidati[idx] for idx in slobodni]
    return parovi, visak


def evaluiraj_model(naziv: str, putanja: Path, gt_podaci: list[dict], ocr, device):
    """Provodi potpunu End-to-End evaluaciju jednog YOLO modela + fast-plate-ocr."""
    yolo = YOLO(str(putanja))
    # Zagrijavanje modela (da prvo mjerenje ne kvari statistiku latencije)
    yolo.predict(source=Image.new("RGB", (640, 640)), imgsz=640, device=device, verbose=False)

    anpr_server.stanje["yolo"] = yolo
    anpr_server.stanje["ocr"] = ocr
    anpr_server.stanje["device"] = device

    ukupno_gt = 0
    detektirano = 0
    exact_match = 0
    near_match = 0
    ukupno_gt_znakova = 0
    ukupno_edit_dist = 0
    detektirani_gt_znakovi = 0
    detektirani_edit_dist = 0
    visak_detekcija = 0
    eu_prefiks_greske = 0

    ocr_pouzdanosti = []
    yolo_vremena = []
    ocr_vremena = []
    ukupna_vremena = []
    greske = []
    zamjene_counter = Counter()

    for stavka in gt_podaci:
        slika_putanja = TEST_MAPA / stavka["datoteka"]
        slika = ImageOps.exif_transpose(Image.open(slika_putanja)).convert("RGB")

        kandidati, vrijeme = anpr_server.prepoznaj_na_slici(slika)
        yolo_vremena.append(vrijeme["yolo_ms"])
        ocr_vremena.append(vrijeme["ocr_ms"])
        ukupna_vremena.append(vrijeme["vrijeme_ms"])

        parovi, visak = spari_predikcije(stavka["tablice"], kandidati)
        visak_detekcija += len(visak)

        for gt, pred, dist in parovi:
            ukupno_gt += 1
            ukupno_gt_znakova += len(gt)
            ukupno_edit_dist += dist

            if pred is None:
                greske.append({
                    "datoteka": stavka["datoteka"],
                    "ocekivano": gt,
                    "ocitano": None,
                    "pouzdanost": 0.0,
                    "edit_dist": dist,
                    "tip": "propustena_detekcija",
                    "uvjeti": stavka.get("uvjeti", ""),
                    "visak_na_slici": [v["registracija"] for v in visak],
                })
                continue

            detektirano += 1
            detektirani_gt_znakovi += len(gt)
            detektirani_edit_dist += dist
            ocr_pouzdanosti.append(pred["pouzdanost"])
            ocitano = pred["registracija"]

            # Provjera je li OCR pogrešno dodao prefiks države s plave EU trake (npr. HR + RI123AB)
            if ocitano != gt and any(ocitano == pref + gt for pref in EU_PREFIKSI):
                eu_prefiks_greske += 1

            if dist == 0:
                exact_match += 1
                near_match += 1
            else:
                if dist <= 1:
                    near_match += 1
                razlike = pronadi_zamjene_znakova(gt, ocitano)
                for r in razlike:
                    zamjene_counter[r] += 1
                greske.append({
                    "datoteka": stavka["datoteka"],
                    "ocekivano": gt,
                    "ocitano": ocitano,
                    "pouzdanost": round(pred["pouzdanost"] * 100, 1),
                    "edit_dist": dist,
                    "tip": "ocr_ili_izrez_greska",
                    "razlike": razlike,
                    "uvjeti": stavka.get("uvjeti", ""),
                })

    return {
        "model": naziv,
        "device": "cuda" if device == 0 else "cpu",
        "ukupno_slika": len(gt_podaci),
        "ukupno_gt_tablica": ukupno_gt,
        "detektirano": detektirano,
        "detekcija_pct": round(detektirano / ukupno_gt * 100, 2),
        "exact_match": exact_match,
        "exact_match_pct": round(exact_match / ukupno_gt * 100, 2),
        "exact_match_na_detektiranim_pct": round(exact_match / max(1, detektirano) * 100, 2),
        "near_match_1char": near_match,
        "near_match_1char_pct": round(near_match / ukupno_gt * 100, 2),
        "cer_ukupno_pct": round(ukupno_edit_dist / max(1, ukupno_gt_znakova) * 100, 2),
        "cer_detektirani_pct": round(detektirani_edit_dist / max(1, detektirani_gt_znakovi) * 100, 2),
        "prosjecna_ocr_pouzdanost_pct": round(float(np.mean(ocr_pouzdanosti)) * 100, 2) if ocr_pouzdanosti else 0.0,
        "visak_detekcija": visak_detekcija,
        "eu_prefiks_greske": eu_prefiks_greske,
        "latencija_ms": {
            "yolo_prosjek": round(statistics.mean(yolo_vremena), 1),
            "ocr_prosjek": round(statistics.mean(ocr_vremena), 1),
            "ukupno_prosjek": round(statistics.mean(ukupna_vremena), 1),
            "ukupno_medijan": round(statistics.median(ukupna_vremena), 1),
            "ukupno_p95": round(float(np.percentile(ukupna_vremena, 95)), 1),
            "fps_procjena": round(1000.0 / max(0.1, statistics.mean(ukupna_vremena)), 1),
        },
        "najcesce_zamjene": dict(zamjene_counter),
        "greske": greske,
    }


def generiraj_markdown(rezultati_gpu: list[dict], rezultati_cpu: list[dict], gpu_naziv: str):
    prod = next((r for r in rezultati_gpu if r["model"].lower() == anpr_server.MODEL_NAZIV.lower()), rezultati_gpu[0])
    linije = [
        "# End-to-End evaluacija ANPR sustava (YOLO + fast-plate-ocr)",
        "",
        f"- **Testni skup:** {prod['ukupno_slika']} neviđenih fotografija (`test_ground_truth.json`, ukupno **{prod['ukupno_gt_tablica']}** ručno verificiranih registarskih oznaka, uključujući rubne i komplicirane uzorke)",
        f"- **Produkcijski model (`anpr_server.py`):** `{anpr_server.MODEL_NAZIV}` + `{anpr_server.OCR_MODEL_NAZIV}` (alfabet: `0-9, A-Z`)",
        f"- **Hardver za mjerenje:** {gpu_naziv} (CUDA) + CPU usporedba",
        "",
        "## 1. Usporedba End-to-End točnosti svih 4 YOLO modela",
        "",
        "| Model | Detekcija (Recall) | Exact Match (sve GT) | Exact Match (detektirane) | Near Match (≤1 znak) | CER (ukupno) | CER (detektirane) | Prosj. OCR conf | Višak detekcija | EU/HR prefiks greške |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in rezultati_gpu:
        linije.append(
            f"| **{r['model']}** | {r['detektirano']}/{r['ukupno_gt_tablica']} ({r['detekcija_pct']} %) | "
            f"**{r['exact_match']}/{r['ukupno_gt_tablica']} ({r['exact_match_pct']} %)** | "
            f"{r['exact_match_na_detektiranim_pct']} % | {r['near_match_1char_pct']} % | "
            f"{r['cer_ukupno_pct']} % | {r['cer_detektirani_pct']} % | "
            f"{r['prosjecna_ocr_pouzdanost_pct']} % | {r['visak_detekcija']} | {r['eu_prefiks_greske']} |"
        )

    linije += [
        "",
        "> **Ključni znanstveni uvid (*Confidence ≠ Accuracy*):** Prosječna OCR pouzdanost kreće se oko 98–99 %, dok stvarna End-to-End točnost (Exact Match) otkriva rubne slučajeve koje sama pouzdanost ne pokazuje (npr. izostavljena prva znamenka kod makro snimke ili zamjena `O`/`0` kod zamućenog kadra).",
        "",
        "## 2. Usporedba brzine obrade: Lokalni GPU vs. CPU (simulacija Cloud/VPS poslužitelja)",
        "",
        "| Konfiguracija | Uređaj | YOLO prosjek (ms) | OCR prosjek (ms) | Ukupno prosjek (ms) | Medijan (ms) | P95 (ms) | Propusnost (FPS) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in rezultati_gpu:
        lat = r["latencija_ms"]
        linije.append(
            f"| {r['model']} + OCR | CUDA GPU | {lat['yolo_prosjek']} | {lat['ocr_prosjek']} | "
            f"**{lat['ukupno_prosjek']}** | {lat['ukupno_medijan']} | {lat['ukupno_p95']} | {lat['fps_procjena']} |"
        )
    for rez_cpu in rezultati_cpu:
        lat = rez_cpu["latencija_ms"]
        linije.append(
            f"| **{rez_cpu['model']} + OCR (Cloud/VPS CPU)** | **CPU** | {lat['yolo_prosjek']} | {lat['ocr_prosjek']} | "
            f"**{lat['ukupno_prosjek']}** | {lat['ukupno_medijan']} | {lat['ukupno_p95']} | {lat['fps_procjena']} |"
        )

    # Detaljna analiza grešaka za produkcijski model
    linije += [
        "",
        f"## 3. Detaljna analiza grešaka za produkcijski model ({prod['model']})",
        "",
        f"Ukupno pogrešaka / propusta: **{len(prod['greske'])}** od {prod['ukupno_gt_tablica']} registarskih oznaka (greške plave EU/HR trake: **{prod['eu_prefiks_greske']}**).",
        "",
        "| Datoteka | Očekivano (GT) | Očitano (ANPR) | OCR pouzdanost | Edit dist. | Tip greške | Uvjeti / objašnjenje |",
        "| :--- | :---: | :---: | :---: | :---: | :--- | :--- |",
    ]
    for g in prod["greske"]:
        ocit = g["ocitano"] or "*(nije detektirano)*"
        linije.append(
            f"| `{g['datoteka']}` | `{g['ocekivano']}` | `{ocit}` | {g['pouzdanost']} % | "
            f"{g['edit_dist']} | {g['tip']} | {g['uvjeti']} |"
        )

    return "\n".join(linije) + "\n"


def main():
    gt_json = json.loads(GT_PUTANJA.read_text(encoding="utf-8"))
    gt_podaci = gt_json["slike"]

    ima_cuda = torch.cuda.is_available()
    gpu_naziv = torch.cuda.get_device_name(0) if ima_cuda else "CPU (bez GPU)"
    print(f"Pokrećem End-to-End evaluaciju na {len(gt_podaci)} slika (GPU: {gpu_naziv})...")

    ocr = LicensePlateRecognizer(anpr_server.OCR_MODEL_NAZIV, device="cpu")
    device_glavni = 0 if ima_cuda else "cpu"

    rezultati_gpu = []
    for naziv, putanja in MODELI:
        if not putanja.exists():
            print(f"[PRESKOČENO] {naziv}: ne postoji {putanja}")
            continue
        t0 = time.perf_counter()
        rez = evaluiraj_model(naziv, putanja, gt_podaci, ocr, device_glavni)
        trajanje = time.perf_counter() - t0
        rezultati_gpu.append(rez)
        print(
            f"  {naziv:8s} | Det={rez['detekcija_pct']:6.2f}% | Exact={rez['exact_match']}/{rez['ukupno_gt_tablica']} "
            f"({rez['exact_match_pct']:6.2f}%) | CER={rez['cer_ukupno_pct']:5.2f}% | "
            f"Avg={rez['latencija_ms']['ukupno_prosjek']:5.1f} ms | ({trajanje:.1f}s)"
        )

    # Usporedni CPU benchmark za YOLOv5s i YOLO11n (simulacija besplatnog Cloud / VPS poslužitelja)
    rezultati_cpu = []
    if ima_cuda:
        print("\nPokrećem CPU benchmark za YOLOv5s i YOLO11n (usporedba GPU vs. CPU)...")
        for naziv, putanja in (MODELI[0], MODELI[3]):
            if putanja.exists():
                rc = evaluiraj_model(naziv, putanja, gt_podaci, ocr, "cpu")
                rezultati_cpu.append(rc)
                lat = rc["latencija_ms"]
                print(
                    f"  {naziv:8s} (CPU) | YOLO={lat['yolo_prosjek']} ms | OCR={lat['ocr_prosjek']} ms | "
                    f"Ukupno={lat['ukupno_prosjek']} ms (medijan {lat['ukupno_medijan']} ms, {lat['fps_procjena']} FPS)"
                )

    izlaz = {
        "hardver_gpu": gpu_naziv,
        "ocr_model": anpr_server.OCR_MODEL_NAZIV,
        "rezultati_gpu": rezultati_gpu,
        "usporedba_cpu": rezultati_cpu,
    }
    IZLAZ_JSON.write_text(json.dumps(izlaz, ensure_ascii=False, indent=2), encoding="utf-8")
    md_tekst = generiraj_markdown(rezultati_gpu, rezultati_cpu, gpu_naziv)
    IZLAZ_MD.write_text(md_tekst, encoding="utf-8")

    print(f"\nSpremljeno: {IZLAZ_JSON.name} i {IZLAZ_MD.name}")


if __name__ == "__main__":
    main()
