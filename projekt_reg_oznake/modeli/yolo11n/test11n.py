import os
import re
import sys
from pathlib import Path

# Dinamičko pronalaženje tcl/tk biblioteka za tkinter unutar .venv-a na Windowsima
_tcl_dir = Path(sys.base_prefix) / "tcl"
if (_tcl_dir / "tcl8.6").exists():
    os.environ.setdefault("TCL_LIBRARY", str(_tcl_dir / "tcl8.6"))
    os.environ.setdefault("TK_LIBRARY", str(_tcl_dir / "tk8.6"))

import tkinter as tk
from tkinter import filedialog
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from ultralytics import YOLO
from fast_plate_ocr import LicensePlateRecognizer

# Putanja do istreniranog modela i mape za spremanje rezultata
MODEL_PUTANJA = Path("runs/detect/rezultati/yolo11n/weights/best.pt")
IZLAZ_MAPA = Path("rezultati_testa_yolo11n")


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


def odaberi_slike():
    """Otvara Windows prozor za odabir jedne ili više slika."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    putanje = filedialog.askopenfilenames(
        title="Odaberi slike vozila za prepoznavanje registracije",
        filetypes=[("Slike", "*.jpg *.jpeg *.png"), ("Sve datoteke", "*.*")]
    )
    root.destroy()
    return [Path(p) for p in putanje]


def main():
    slike = odaberi_slike()
    if not slike:
        print("Nije odabrana nijedna slika.")
        return

    IZLAZ_MAPA.mkdir(exist_ok=True)
    device = 0 if torch.cuda.is_available() else "cpu"

    print("Učitavam YOLO model i OCR...")
    yolo = YOLO(str(MODEL_PUTANJA))
    ocr = LicensePlateRecognizer("cct-s-v2-global-model", device="cpu")

    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 24)
    except Exception:
        font = ImageFont.load_default()

    print("\n=== REZULTATI PREPOZNAVANJA ===")
    for putanja in slike:
        slika = Image.open(putanja).convert("RGB")
        w, h = slika.size

        # 1. Korak: YOLO pronalazi okvire tablica
        rez = yolo.predict(source=str(putanja), conf=0.35, imgsz=640, device=device, verbose=False)[0]
        okviri = rez.boxes.xyxy.cpu().tolist() if rez.boxes is not None else []
        sigurnosti = rez.boxes.conf.cpu().tolist() if rez.boxes is not None else []

        # 2. Korak: spajanje preklapajućih okvira (za makro fotografije)
        spojeni = spoji_preklapajuce_okvire(okviri, sigurnosti)

        crtaj = ImageDraw.Draw(slika)
        pronadene = []

        # 3. Korak: OCR čitanje i odbacivanje naljepnica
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
            ocr_sig = float(np.mean(probs[:len(tekst)])) if (probs is not None and len(tekst) > 0) else 0.0

            # Filter protiv naljepnica: 4-10 znakova, barem 1 brojka, OCR sigurnost >= 55 %
            if not (4 <= len(tekst) <= 10 and any(z.isdigit() for z in tekst) and ocr_sig >= 0.55):
                continue

            pronadene.append(f"{tekst} ({ocr_sig * 100:.0f}%)")

            # Crtanje zelenog okvira i teksta na sliku
            natpis = f"{tekst} ({ocr_sig * 100:.0f}%)"
            crtaj.rectangle([x1, y1, x2, y2], outline=(0, 230, 80), width=4)
            tb = crtaj.textbbox((0, 0), natpis, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            ty = max(2, int(y1) - th - 8)
            crtaj.rectangle([x1, ty, x1 + tw + 10, ty + th + 6], fill=(0, 150, 50))
            crtaj.text((x1 + 5, ty + 2), natpis, fill=(255, 255, 255), font=font)

        slika.save(IZLAZ_MAPA / f"{putanja.stem}_rezultat.jpg", quality=93)
        ispis = ", ".join(pronadene) if pronadene else "nije pronađena tablica"
        print(f"  {putanja.name:25s} -> {ispis}")

    print(f"\nGotovo! Obrađene slike spremljene su u mapu: {IZLAZ_MAPA.resolve()}")
    os.startfile(IZLAZ_MAPA.resolve())  # Automatski otvara mapu s rezultatima u Windowsima


if __name__ == "__main__":
    main()