# Razvoj mobilne aplikacije za naplatu parkinga temeljene na automatskom prepoznavanju registarskih oznaka

Završni rad — **Veleučilište u Rijeci**, stručni studij Informatike  
Autorica: **Martina Antunović**

## Struktura repozitorija

- [`naplata_parkinga/`](naplata_parkinga/) — Hibridna mobilna aplikacija za naplatu i terensku kontrolu parkinga (**Quasar / Vue 3 + Capacitor 8 + Supabase**).
  - Korisnički dio: prijava/registracija, spremljena vozila, kupnja i produženje parkirne karte, pregled aktivnih i prošlih karata, GPS lokacija parkiranog vozila.
  - Administratorski dio: terenska kontrola kamerom uz ANPR prepoznavanje tablica, offline red za slanje, povijest kontrola i upravljanje zonama.
- [`projekt_reg_oznake/`](projekt_reg_oznake/) — Modul računalnog vida i ANPR REST API poslužitelj (**FastAPI + YOLOv5s + fast-plate-ocr**).
  - Skripte za pripremu skupa podataka, treniranje i usporedbu 4 YOLO modela (`YOLOv5s`, `YOLOv8s`, `YOLO11s`, `YOLO11n`), testni skup (`test/`) te lokalni REST API (`anpr_server.py`) za integraciju s mobilnom aplikacijom.

## Brzo pokretanje

### 1. ANPR (AI) poslužitelj
```powershell
cd projekt_reg_oznake
.\.venv\Scripts\python.exe anpr_server.py
```

### 2. Mobilna aplikacija
1. Kopirajte `naplata_parkinga/.env.example` u `naplata_parkinga/.env` i unesite `VITE_SUPABASE_URL` i `VITE_SUPABASE_ANON_KEY`.
2. Pokrenite aplikaciju:
```powershell
cd naplata_parkinga
npm install
npm run dev
```

## Verzioniranje

- **`v1.0`** — Polazna verzija (objedinjeni kod mobilne aplikacije i ANPR AI modula iz izvornih projekata prije nadogradnji za završni rad).
- **`v2.0`** — Sigurnosni i funkcionalni popravci aplikacije i baze: zabrana direktnog upisa karata (RLS + RPC), privatni Storage (`signed URL` / GDPR), provjera zone pri kontroli (`placeno` / `kriva_zona` / `nije_placeno`), retroaktivna provjera za offline sinkronizaciju, transliteracija hrvatskih dijakritičkih znakova (`ČĆŠŽĐ`), odabir svih europskih država tablice, stepper trajanja 1–24 h, izdavanje DPK, ANPR telemetrija, pretraga/filtri/statistika kontrola i zaseban Android `applicationId` (`hr.veleri.naplataparkinga.anpr`).
- **`v3.0`** — ANPR poslužitelj v3.0 (ne-blokirajući FastAPI endpoint, normalizirani `bbox` okvir, mjerenje latencije `vrijeme_ms`/`yolo_ms`/`ocr_ms`, limit veličine slike 10 MB, opcionalni `X-API-Key`, `requirements.txt`, `Dockerfile` i popravci Python skripti) + mobilna aplikacija s **Live Scan kamerom uživo**, zelenim okvirom detekcije i automatskom provjerom statusa naplate.
- **`v4.0`** — End-to-End evaluacija ANPR sustava (`test_ground_truth.json`, `evaluiraj_anpr.py`, `evaluacija_izvjestaj.md`, `evaluacija_rezultati.json`): stvarna točnost očitanja (Exact Match, Near Match, CER) za sva 4 YOLO modela, analiza grešaka, provjera EU/HR trake i usporedba latencije CUDA GPU vs. CPU.
- **`v4.1`** — Prošireni testni skup na 130 ručno verificiranih fotografija (140 tablica, uključujući komplicirane i rubne uvjete), interaktivni alat `provjeri_ground_truth.py`, pametni filtar za personalizirane tablice bez brojki (`IBRAHIM`, `HOTEL`, `PROGIMPX`, `EDELKJ`) i prebacivanje produkcijskog ANPR poslužitelja na pobjednički model **`YOLO11n`** (5,25 MB).
