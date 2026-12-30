# End-to-End evaluacija ANPR sustava (YOLO + fast-plate-ocr)

- **Testni skup:** 38 neviđenih fotografija (`test_ground_truth.json`, ukupno **39** jasno čitljivih registarskih oznaka iz 9 europskih država)
- **OCR model:** `cct-s-v2-global-model` (alfabet: `0-9, A-Z`)
- **Hardver za mjerenje:** NVIDIA GeForce RTX 3050 Laptop GPU (CUDA) + CPU usporedba

## 1. Usporedba End-to-End točnosti svih 4 YOLO modela

| Model | Detekcija (Recall) | Exact Match (sve GT) | Exact Match (detektirane) | Near Match (≤1 znak) | CER (ukupno) | CER (detektirane) | Prosj. OCR conf | Višak detekcija | EU/HR prefiks greške |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **YOLOv5s** | 38/39 (97.44 %) | **35/39 (89.74 %)** | 92.11 % | 92.31 % | 4.69 % | 1.86 % | 98.9 % | 1 | 0 |
| **YOLOv8s** | 38/39 (97.44 %) | **37/39 (94.87 %)** | 97.37 % | 94.87 % | 3.61 % | 0.74 % | 98.69 % | 2 | 0 |
| **YOLO11s** | 38/39 (97.44 %) | **37/39 (94.87 %)** | 97.37 % | 94.87 % | 3.61 % | 0.74 % | 98.68 % | 2 | 0 |
| **YOLO11n** | 39/39 (100.0 %) | **38/39 (97.44 %)** | 97.44 % | 97.44 % | 0.72 % | 0.72 % | 98.53 % | 2 | 0 |

> **Ključni znanstveni uvid (*Confidence ≠ Accuracy*):** Prosječna OCR pouzdanost kreće se oko 98–99 %, dok stvarna End-to-End točnost (Exact Match) otkriva rubne slučajeve koje sama pouzdanost ne pokazuje (npr. izostavljena prva znamenka kod makro snimke ili zamjena `O`/`0` kod zamućenog kadra).

## 2. Usporedba brzine obrade: Lokalni GPU vs. CPU (simulacija Cloud/VPS poslužitelja)

| Konfiguracija | Uređaj | YOLO prosjek (ms) | OCR prosjek (ms) | Ukupno prosjek (ms) | Medijan (ms) | P95 (ms) | Propusnost (FPS) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| YOLOv5s + OCR | CUDA GPU | 18.2 | 17.9 | **36.1** | 33.0 | 56.5 | 27.7 |
| YOLOv8s + OCR | CUDA GPU | 15.7 | 17.6 | **33.3** | 31.0 | 48.0 | 30.0 |
| YOLO11s + OCR | CUDA GPU | 19.1 | 17.7 | **36.9** | 34.6 | 52.3 | 27.1 |
| YOLO11n + OCR | CUDA GPU | 18.5 | 19.2 | **37.7** | 34.6 | 57.2 | 26.5 |
| **YOLOv5s + OCR (Cloud/VPS CPU)** | **CPU** | 85.3 | 18.5 | **103.8** | 100.8 | 132.4 | 9.6 |
| **YOLO11n + OCR (Cloud/VPS CPU)** | **CPU** | 43.9 | 19.5 | **63.4** | 57.6 | 90.7 | 15.8 |

## 3. Detaljna analiza grešaka za produkcijski model (YOLOv5s)

Ukupno pogrešaka / propusta: **4** od 39 registarskih oznaka (greške plave EU/HR trake: **0**).

| Datoteka | Očekivano (GT) | Očitano (ANPR) | OCR pouzdanost | Edit dist. | Tip greške | Uvjeti / objašnjenje |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `34888567.png` | `OSNFSU2` | `0SNFS02` | 73.0 % | 2 | ocr_ili_izrez_greska | pokret / zamućenje, personalizirana tablica |
| `34917155.png` | `788E617` | `88E617` | 99.1 % | 1 | ocr_ili_izrez_greska | makro snimka (tablica preko cijele širine) |
| `34927051.png` | `BRRP202` | `BRP2202` | 92.0 % | 2 | ocr_ili_izrez_greska | privremena crnogorska tablica s dvorednim RP/22 |
| `eu_multi_0024.jpg` | `TO27785D` | `*(nije detektirano)*` | 0.0 % | 8 | propustena_detekcija | starodobna crna tablica u prvom planu + zaklonjeni auto u pozadini |
