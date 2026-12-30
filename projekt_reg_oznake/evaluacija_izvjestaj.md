# End-to-End evaluacija ANPR sustava (YOLO + fast-plate-ocr)

- **Testni skup:** 130 neviđenih fotografija (`test_ground_truth.json`, ukupno **140** ručno verificiranih registarskih oznaka, uključujući rubne i komplicirane uzorke)
- **Produkcijski model (`anpr_server.py`):** `yolo11n` + `cct-s-v2-global-model` (alfabet: `0-9, A-Z`)
- **Hardver za mjerenje:** NVIDIA GeForce RTX 3050 Laptop GPU (CUDA) + CPU usporedba

## 1. Usporedba End-to-End točnosti svih 4 YOLO modela

| Model | Detekcija (Recall) | Exact Match (sve GT) | Exact Match (detektirane) | Near Match (≤1 znak) | CER (ukupno) | CER (detektirane) | Prosj. OCR conf | Višak detekcija | EU/HR prefiks greške |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **YOLOv5s** | 133/140 (95.0 %) | **121/140 (86.43 %)** | 90.98 % | 91.43 % | 6.18 % | 2.0 % | 98.39 % | 4 | 0 |
| **YOLOv8s** | 132/140 (94.29 %) | **123/140 (87.86 %)** | 93.18 % | 90.71 % | 6.5 % | 1.68 % | 98.46 % | 8 | 0 |
| **YOLO11s** | 136/140 (97.14 %) | **123/140 (87.86 %)** | 90.44 % | 92.86 % | 5.01 % | 2.19 % | 98.1 % | 5 | 0 |
| **YOLO11n** | 136/140 (97.14 %) | **125/140 (89.29 %)** | 91.91 % | 92.14 % | 4.37 % | 2.07 % | 97.58 % | 4 | 0 |

> **Ključni znanstveni uvid (*Confidence ≠ Accuracy*):** Prosječna OCR pouzdanost kreće se oko 98–99 %, dok stvarna End-to-End točnost (Exact Match) otkriva rubne slučajeve koje sama pouzdanost ne pokazuje (npr. izostavljena prva znamenka kod makro snimke ili zamjena `O`/`0` kod zamućenog kadra).

## 2. Usporedba brzine obrade: Lokalni GPU vs. CPU (simulacija Cloud/VPS poslužitelja)

| Konfiguracija | Uređaj | YOLO prosjek (ms) | OCR prosjek (ms) | Ukupno prosjek (ms) | Medijan (ms) | P95 (ms) | Propusnost (FPS) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| YOLOv5s + OCR | CUDA GPU | 17.9 | 18.5 | **36.4** | 33.1 | 56.2 | 27.5 |
| YOLOv8s + OCR | CUDA GPU | 18.2 | 18.0 | **36.2** | 33.6 | 49.2 | 27.6 |
| YOLO11s + OCR | CUDA GPU | 20.0 | 18.3 | **38.3** | 35.3 | 53.1 | 26.1 |
| YOLO11n + OCR | CUDA GPU | 19.7 | 18.6 | **38.3** | 35.8 | 54.4 | 26.1 |
| **YOLOv5s + OCR (Cloud/VPS CPU)** | **CPU** | 94.0 | 18.9 | **112.9** | 105.8 | 147.5 | 8.9 |
| **YOLO11n + OCR (Cloud/VPS CPU)** | **CPU** | 45.6 | 17.9 | **63.6** | 58.9 | 85.3 | 15.7 |

## 3. Detaljna analiza grešaka za produkcijski model (YOLO11n)

Ukupno pogrešaka / propusta: **15** od 140 registarskih oznaka (greške plave EU/HR trake: **0**).

| Datoteka | Očekivano (GT) | Očitano (ANPR) | OCR pouzdanost | Edit dist. | Tip greške | Uvjeti / objašnjenje |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `34927051.png` | `BRRP202` | `BRP2202` | 89.4 % | 2 | ocr_ili_izrez_greska | privremena crnogorska tablica s dvorednim RP/22 |
| `34942644.jpg` | `DXL` | `L7XL` | 60.2 % | 2 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34942656.jpg` | `NF498` | `*(nije detektirano)*` | 0.0 % | 5 | propustena_detekcija | rubni / komplicirani testni uzorak |
| `34942624.jpg` | `961BBS` | `96BB55` | 77.9 % | 3 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34942698.jpg` | `DGZ972` | `*(nije detektirano)*` | 0.0 % | 6 | propustena_detekcija | rubni / komplicirani testni uzorak |
| `34951779.jpg` | `TSS114` | `T55114` | 94.9 % | 2 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34951803.jpg` | `ITL646` | `TTL646` | 97.1 % | 1 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34951915.jpg` | `IRO292` | `RO292` | 74.4 % | 1 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34962435.jpg` | `51303` | `513033` | 87.7 % | 1 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34962784.jpg` | `6266` | `*(nije detektirano)*` | 0.0 % | 4 | propustena_detekcija | rubni / komplicirani testni uzorak |
| `34972086.jpg` | `904M653` | `904M65325` | 95.6 % | 2 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34972368.jpg` | `2FLY465` | `2FLY455` | 85.7 % | 1 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34972402.jpg` | `AZE3175` | `AZ5317E` | 71.8 % | 2 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34974014.jpg` | `2FSH109` | `21FSH10` | 66.3 % | 2 | ocr_ili_izrez_greska | rubni / komplicirani testni uzorak |
| `34976694.jpg` | `EHC8545` | `*(nije detektirano)*` | 0.0 % | 7 | propustena_detekcija | rubni / komplicirani testni uzorak |
