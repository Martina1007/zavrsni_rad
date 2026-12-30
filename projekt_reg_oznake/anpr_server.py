r"""
ANPR (Automatic Number Plate Recognition) REST API poslužitelj za mobilnu aplikaciju Naplata Parkinga.
Koristi najbolji istrenirani YOLO model iz projekta (yolov5s: mAP@50 = 97.38%, mAP@50-95 = 81.95%)
i fast-plate-ocr (cct-s-v2-global-model) za čitanje registarskih oznaka.

Pokretanje:
    .venv\Scripts\python.exe anpr_server.py
"""

from contextlib import asynccontextmanager
import io
import os
from pathlib import Path
import re
import socket
import subprocess

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import numpy as np
from PIL import Image, ImageOps
import torch
from ultralytics import YOLO
from fast_plate_ocr import LicensePlateRecognizer

BAZNA_MAPA = Path(__file__).resolve().parent
MODEL_NAZIV = "yolov5s"
MODEL_PUTANJA = BAZNA_MAPA / "runs" / "detect" / "rezultati" / "yolov5s" / "weights" / "best.pt"
OCR_MODEL_NAZIV = "cct-s-v2-global-model"

stanje = {
    "yolo": None,
    "ocr": None,
    "device": "cpu",
}


def spoji_preklapajuce_okvire(okviri, sigurnosti):
    """Spaja dva okvira u jedan ako leže na istoj visini i preklapaju se (rješava makro slike)."""
    if len(okviri) <= 1:
        return list(zip(okviri, sigurnosti))

    stavke = [[list(b), float(c)] for b, c in zip(okviri, sigurnosti)]
    spojeno = True
    while spojeno:
        spojeno = False
        nove, iskoristeno = [], [False] * len(stavke)
        for i in range(len(stavke)):
            if iskoristeno[i]:
                continue
            x1, y1, x2, y2 = stavke[i][0]
            conf = stavke[i][1]
            iskoristeno[i] = True
            for j in range(i + 1, len(stavke)):
                if iskoristeno[j]:
                    continue
                ax1, ay1, ax2, ay2 = stavke[j][0]
                prekl_y = max(0.0, min(y2, ay2) - max(y1, ay1)) / max(1.0, min(y2 - y1, ay2 - ay1))
                prekl_x = (min(x2, ax2) - max(x1, ax1)) / max(1.0, min(x2 - x1, ax2 - ax1))
                if prekl_y >= 0.60 and prekl_x > 0.05:
                    x1, y1 = min(x1, ax1), min(y1, ay1)
                    x2, y2 = max(x2, ax2), max(y2, ay2)
                    conf = max(conf, stavke[j][1])
                    iskoristeno[j] = True
                    spojeno = True
            nove.append([[x1, y1, x2, y2], conf])
        stavke = nove
    return [(b, c) for b, c in stavke]


def prepoznaj_na_slici(slika: Image.Image):
    """Pokreće YOLO detekciju tablice + OCR prepoznavanje znakova na RGB slici."""
    yolo = stanje["yolo"]
    ocr = stanje["ocr"]
    device = stanje["device"]
    w, h = slika.size

    # 1. Korak: YOLO detekcija tablice (prvo s conf=0.35, a ako ne nađe ništa, pokuša s 0.20)
    okviri, sigurnosti = [], []
    for prag in (0.35, 0.20):
        rez = yolo.predict(source=slika, conf=prag, imgsz=640, device=device, verbose=False)[0]
        if rez.boxes is not None and len(rez.boxes) > 0:
            okviri = rez.boxes.xyxy.cpu().tolist()
            sigurnosti = rez.boxes.conf.cpu().tolist()
            break

    # 2. Korak: Spajanje preklapajućih okvira (makro snimke)
    spojeni = spoji_preklapajuce_okvire(okviri, sigurnosti)

    kandidati = []
    # 3. Korak: OCR čitanje i filtriranje naljepnica
    for (x1, y1, x2, y2), yolo_sig in spojeni:
        bw, bh = x2 - x1, y2 - y1
        izrez = slika.crop((
            max(0, int(x1 - bw * 0.04)),
            max(0, int(y1 - bh * 0.06)),
            min(w, int(x2 + bw * 0.04)),
            min(h, int(y2 + bh * 0.06)),
        ))

        pred = ocr.run(np.array(izrez), return_confidence=True)[0]
        tekst = re.sub(r"[^A-Z0-9]", "", (pred.plate or "").upper())
        probs = pred.char_probs
        ocr_sig = float(np.mean(probs[: len(tekst)])) if (probs is not None and len(tekst) > 0) else 0.0

        # Filter protiv naljepnica: 4-10 znakova, barem 1 brojka, OCR sigurnost >= 55%
        if not (4 <= len(tekst) <= 10 and any(z.isdigit() for z in tekst) and ocr_sig >= 0.55):
            continue

        kandidati.append({
            "registracija": tekst,
            "pouzdanost": round(ocr_sig, 4),
            "yolo_pouzdanost": round(float(yolo_sig), 4),
        })

    # Poredaj po najvećoj OCR pouzdanosti (pa YOLO pouzdanosti)
    kandidati.sort(key=lambda x: (x["pouzdanost"], x["yolo_pouzdanost"]), reverse=True)
    return kandidati


def povezi_adb_reverse():
    """Automatski prosljeđuje port 8000 na spojeni Android mobitel preko USB kabela."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    adb = Path(local_app_data) / "Android" / "Sdk" / "platform-tools" / "adb.exe"
    if not adb.exists():
        return
    try:
        res = subprocess.run(
            [str(adb), "reverse", "tcp:8000", "tcp:8000"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0:
            print("[ANPR] USB mobitel automatski povezan na port 8000 (adb reverse OK)!")
    except Exception:
        pass


def dohvati_lokalni_ip():
    """Vraća aktivnu Wi-Fi / hotspot IP adresu računala."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    povezi_adb_reverse()
    if not MODEL_PUTANJA.exists():
        raise FileNotFoundError(f"Model nije pronađen na putanji: {MODEL_PUTANJA}")
    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"[ANPR] Učitavam model {MODEL_NAZIV} ({MODEL_PUTANJA.name}) na uređaju: {'CUDA GPU' if device == 0 else 'CPU'}...")
    stanje["device"] = device
    stanje["yolo"] = YOLO(str(MODEL_PUTANJA))
    print(f"[ANPR] Učitavam OCR model ({OCR_MODEL_NAZIV})...")
    stanje["ocr"] = LicensePlateRecognizer(OCR_MODEL_NAZIV, device="cpu")
    ip = dohvati_lokalni_ip()
    print("=" * 60)
    print("[ANPR] Poslužitelj je spreman za prepoznavanje registarskih oznaka!")
    if ip:
        print(f"[ANPR] Wi-Fi / Hotspot IP za mobitel:  {ip}")
        print(f"[ANPR] Puna Wi-Fi / Hotspot adresa:    http://{ip}:8000/api/prepoznaj")
    print("[ANPR] USB kabel / preglednik adresa:  http://127.0.0.1:8000/api/prepoznaj")
    print("=" * 60)
    yield


app = FastAPI(
    title="ANPR API - Naplata Parkinga",
    description="REST API za automatsko prepoznavanje registarskih oznaka (YOLOv5s + fast-plate-ocr)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_NAZIV,
        "ocr": OCR_MODEL_NAZIV,
        "device": "cuda" if stanje["device"] == 0 else "cpu",
    }


@app.post("/api/prepoznaj")
async def prepoznaj(image: UploadFile = File(...)):
    sadrzaj = await image.read()
    if not sadrzaj:
        raise HTTPException(status_code=400, detail="Slika nije poslana.")

    try:
        # ImageOps.exif_transpose ispravlja rotaciju fotografija s mobitela (Samsung/Android EXIF)
        slika = ImageOps.exif_transpose(Image.open(io.BytesIO(sadrzaj))).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Neispravna slikovna datoteka: {exc}") from exc

    kandidati = prepoznaj_na_slici(slika)
    if not kandidati:
        return {
            "registracija": None,
            "pouzdanost": 0.0,
            "model": MODEL_NAZIV,
            "sve_tablice": [],
        }

    najbolji = kandidati[0]
    return {
        "registracija": najbolji["registracija"],
        "pouzdanost": najbolji["pouzdanost"],
        "yolo_pouzdanost": najbolji["yolo_pouzdanost"],
        "model": MODEL_NAZIV,
        "sve_tablice": kandidati,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
