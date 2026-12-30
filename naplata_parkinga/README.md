# Naplata Parkinga ANPR (Završni rad)

Hibridna mobilna aplikacija za naplatu i terensku kontrolu parkinga temeljena na automatskom prepoznavanju registarskih oznaka (**Quasar + Vue 3 + Capacitor 8 + Supabase + FastAPI ANPR**).

> **Napomena za instalaciju na Android:** Aplikacija koristi zaseban `applicationId` (`hr.veleri.naplataparkinga.anpr`) i naziv **Naplata Parkinga ANPR**, pa se može instalirati paralelno uz izvornu RMA aplikaciju bez prepisivanja.

## 1. Postavljanje baze na Supabaseu

1. Otvorite svoj Supabase projekt na [supabase.com](https://supabase.com/dashboard).
2. U lijevom izborniku otvorite **SQL Editor → New query**, zalijepite sadržaj datoteke `migration/01_naplata_parkinga.sql` i kliknite **Run**.
3. U **Authentication → Sign In / Providers → Email** isključite **Confirm email** (kako bi registracija odmah prijavila korisnika).
4. Kopirajte `naplata_parkinga/.env.example` u `naplata_parkinga/.env` i upišite `Project URL` i javni `publishable / anon` ključ:
   ```env
   VITE_SUPABASE_URL=https://tvoj-projekt.supabase.co
   VITE_SUPABASE_ANON_KEY=tvoj-javni-kljuc
   ```

## 2. Postavljanje uloge administratora (kontrolora)

1. Registrirajte administratorski račun kroz aplikaciju (npr. `admin@parking.hr`).
2. U Supabaseu otvorite **Table Editor → `profili`** i za taj račun promijenite stupac `uloga` iz `user` u `admin` (ili pokrenite `update public.profili set uloga = 'admin' where ime = 'Admin Kontrolor';` u SQL Editoru).
3. Prijavite se kao admin — aplikacija automatski otvara sučelje za terensku kontrolu kamerom, povijest kontrola sa statistikom i upravljanje zonama.

## 3. Pokretanje (preglednik i Android mobitel)

```powershell
# U web pregledniku:
npm.cmd run dev

# Na fizičkom Android mobitelu (USB debugging) ili emulatoru:
npm.cmd run dev:android

# Izrada instalacijske APK datoteke:
npm.cmd run build:android
```

## 4. Automatsko prepoznavanje tablica (ANPR — YOLOv5s + fast-plate-ocr)

Aplikacija se spaja na lokalni FastAPI poslužitelj (`..\projekt_reg_oznake\anpr_server.py`) koji koristi istrenirani **YOLOv5s** detektor i `fast-plate-ocr`:

```powershell
cd ..\projekt_reg_oznake
.\.venv\Scripts\python.exe anpr_server.py
```

- U web pregledniku aplikacija automatski koristi `http://localhost:8000/api/prepoznaj`.
- Na fizičkom mobitelu spojenom USB kabelom (`adb reverse`) koristi `http://127.0.0.1:8000/api/prepoznaj`, a na emulatoru `http://10.0.2.2:8000/api/prepoznaj`.
- Za bežični rad (Wi-Fi / hotspot) upišite IP adresu računala iz terminala u **Postavke → ANPR (AI) servis**.
