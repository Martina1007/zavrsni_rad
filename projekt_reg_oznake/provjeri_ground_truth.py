r"""
Interaktivni alat za ručnu verifikaciju stvarnih registarskih oznaka (Ground Truth)
za sve nove fotografije u mapi test/.

Pokretanje:
    .\.venv\Scripts\python.exe provjeri_ground_truth.py

Kontrole:
    - Enter          : Spremi upisanu stvarnu tablicu i prijeđi na sljedeću sliku
    - Više tablica   : Odvoji zarezom (npr. NG179AC, ZG1734AJ)
    - Prazno polje   : Ako na slici nema čitljive tablice, koristi gumb "Preskoči"
"""

import json
import os
from pathlib import Path
import re
import sys

# Dinamičko pronalaženje tcl/tk biblioteka za tkinter unutar .venv-a na Windowsima
_tcl_dir = Path(sys.base_prefix) / "tcl"
if (_tcl_dir / "tcl8.6").exists():
    os.environ.setdefault("TCL_LIBRARY", str(_tcl_dir / "tcl8.6"))
    os.environ.setdefault("TK_LIBRARY", str(_tcl_dir / "tk8.6"))

import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageOps, ImageTk
import torch
from ultralytics import YOLO
from fast_plate_ocr import LicensePlateRecognizer

import anpr_server

BAZNA_MAPA = Path(__file__).resolve().parent
TEST_MAPA = BAZNA_MAPA / "test"
GT_PUTANJA = BAZNA_MAPA / "test_ground_truth.json"

DIJAKRITICI = str.maketrans("ČĆŠŽĐčćšžđ", "CCSZDCCSZD")


def normaliziraj(tekst: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", tekst.upper().translate(DIJAKRITICI))


def ucitaj_gt() -> dict:
    if GT_PUTANJA.exists():
        return json.loads(GT_PUTANJA.read_text(encoding="utf-8"))
    return {
        "opis": "Ručno vizualno verificirane stvarne registarske oznake (ground truth) za testne fotografije.",
        "napomena": "Oznake su normalizirane u ASCII format (bez razmaka, crtica i dijakritičkih znakova: Č→C, Š→S, Ž→Z).",
        "slike": [],
    }


def spremi_gt(podaci: dict):
    GT_PUTANJA.write_text(json.dumps(podaci, ensure_ascii=False, indent=2), encoding="utf-8")


class GroundTruthApp:
    def __init__(self, root: tk.Tk, nove_slike: list[Path], gt_podaci: dict, yolo_v5, yolo_11n, ocr, device):
        self.root = root
        self.nove_slike = nove_slike
        self.gt_podaci = gt_podaci
        self.yolo_v5 = yolo_v5
        self.yolo_11n = yolo_11n
        self.ocr = ocr
        self.device = device
        self.idx = 0
        self.tk_slika = None
        self.tk_izrez = None

        self.root.title("Ručna provjera testnih fotografija (Ground Truth)")
        self.root.geometry("1120x720")
        self.root.configure(bg="#f4f6f9")

        # Gornja traka s napretkom
        top = tk.Frame(root, bg="#0d47a1", padx=14, pady=10)
        top.pack(fill=tk.X)
        self.lbl_naslov = tk.Label(top, text="", fg="white", bg="#0d47a1", font=("Segoe UI", 13, "bold"))
        self.lbl_naslov.pack(side=tk.LEFT)
        self.lbl_napredak = tk.Label(top, text="", fg="#bbdefb", bg="#0d47a1", font=("Segoe UI", 11))
        self.lbl_napredak.pack(side=tk.RIGHT)

        # Glavni sadržaj: lijevo slika, desno izrez i unos
        glavni = tk.Frame(root, bg="#f4f6f9", padx=14, pady=14)
        glavni.pack(fill=tk.BOTH, expand=True)

        lijevo = tk.Frame(glavni, bg="#111827", width=680, height=580)
        lijevo.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 14))
        lijevo.pack_propagate(False)
        self.lbl_slika = tk.Label(lijevo, bg="#111827")
        self.lbl_slika.pack(expand=True)

        desno = tk.Frame(glavni, bg="#ffffff", width=390, padx=16, pady=16, relief=tk.SOLID, bd=1)
        desno.pack(side=tk.RIGHT, fill=tk.Y)
        desno.pack_propagate(False)

        tk.Label(desno, text="Uvećani izrez tablice:", bg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        okvir_izrez = tk.Frame(desno, bg="#e5e7eb", height=110)
        okvir_izrez.pack(fill=tk.X, pady=(4, 12))
        okvir_izrez.pack_propagate(False)
        self.lbl_izrez = tk.Label(okvir_izrez, bg="#e5e7eb", wraplength=340)
        self.lbl_izrez.pack(expand=True)

        tk.Label(desno, text="Što su modeli pročitali:", bg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.lbl_v5 = tk.Label(desno, text="", bg="#eef2ff", fg="#1e3a8a", anchor="w", padx=8, pady=6, font=("Consolas", 10))
        self.lbl_v5.pack(fill=tk.X, pady=(4, 4))
        self.lbl_11n = tk.Label(desno, text="", bg="#ecfdf5", fg="#065f46", anchor="w", padx=8, pady=6, font=("Consolas", 10))
        self.lbl_11n.pack(fill=tk.X, pady=(0, 14))

        tk.Label(
            desno,
            text="Stvarna registarska oznaka (ako ih je više, odvoji zarezom):",
            bg="white",
            font=("Segoe UI", 10, "bold"),
            wraplength=350,
            justify="left",
        ).pack(anchor="w")
        self.var_tablica = tk.StringVar()
        self.entry_tablica = ttk.Entry(desno, textvariable=self.var_tablica, font=("Consolas", 16, "bold"))
        self.entry_tablica.pack(fill=tk.X, pady=(6, 12))

        tk.Label(desno, text="Uvjeti / kratka napomena (opcionalno, npr. noć, kosi kut, prljava):", bg="white", font=("Segoe UI", 9)).pack(anchor="w")
        self.var_uvjeti = tk.StringVar()
        self.entry_uvjeti = ttk.Entry(desno, textvariable=self.var_uvjeti, font=("Segoe UI", 10))
        self.entry_uvjeti.pack(fill=tk.X, pady=(4, 16))

        btn_spremi = tk.Button(
            desno,
            text="Potvrdi i sljedeća (Enter)",
            bg="#1b873f",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            pady=10,
            relief=tk.FLAT,
            command=self.potvrdi_i_dalje,
        )
        btn_spremi.pack(fill=tk.X, pady=(0, 8))

        donji_gumbi = tk.Frame(desno, bg="white")
        donji_gumbi.pack(fill=tk.X)
        tk.Button(donji_gumbi, text="← Natrag", command=self.natrag, pady=6).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        tk.Button(donji_gumbi, text="Preskoči (nečitljivo)", command=self.preskoci, pady=6).pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(4, 0))

        self.lbl_info = tk.Label(
            desno,
            text="Savjet: Pritisni Enter ako je predložena tablica točna, ili je ispravi prije Entera. Napredak se sprema odmah.",
            bg="white",
            fg="#6b7280",
            wraplength=350,
            justify="left",
            font=("Segoe UI", 9),
        )
        self.lbl_info.pack(side=tk.BOTTOM, anchor="w", pady=(10, 0))

        self.root.bind("<Return>", lambda _e: self.potvrdi_i_dalje())
        self.prikazi_trenutnu()

    def _predikcija(self, model, slika: Image.Image):
        anpr_server.stanje["yolo"] = model
        anpr_server.stanje["ocr"] = self.ocr
        anpr_server.stanje["device"] = self.device
        kand, _ = anpr_server.prepoznaj_na_slici(slika)
        return kand

    def prikazi_trenutnu(self):
        if self.idx >= len(self.nove_slike):
            messagebox.showinfo(
                "Završeno!",
                f"Sve nove fotografije su pregledane i spremljene u {GT_PUTANJA.name}.\n"
                "Sada možeš pokrenuti evaluiraj_anpr.py!",
            )
            self.root.destroy()
            return

        putanja = self.nove_slike[self.idx]
        self.lbl_naslov.config(text=f"Datoteka: {putanja.name}")
        self.lbl_napredak.config(text=f"Slika {self.idx + 1} / {len(self.nove_slike)}")

        slika = ImageOps.exif_transpose(Image.open(putanja)).convert("RGB")
        w, h = slika.size

        kand_v5 = self._predikcija(self.yolo_v5, slika)
        kand_11n = self._predikcija(self.yolo_11n, slika)

        txt_v5 = ", ".join(f"{k['registracija']} ({k['pouzdanost']*100:.0f}%)" for k in kand_v5) or "NIJE PRONAĐENA"
        txt_11n = ", ".join(f"{k['registracija']} ({k['pouzdanost']*100:.0f}%)" for k in kand_11n) or "NIJE PRONAĐENA"
        self.lbl_v5.config(text=f"YOLOv5s : {txt_v5}")
        self.lbl_11n.config(text=f"YOLO11n : {txt_11n}")

        # Nacrtaj okvir najboljeg detektora na kopiju slike
        slika_prikaz = slika.copy()
        glavni_kand = kand_11n or kand_v5
        izrez_img = None
        if glavni_kand:
            draw = ImageDraw.Draw(slika_prikaz)
            for k in glavni_kand:
                bx1, by1, bx2, by2 = k["bbox"]
                draw.rectangle([bx1 * w, by1 * h, bx2 * w, by2 * h], outline=(0, 230, 80), width=3)
            bx1, by1, bx2, by2 = glavni_kand[0]["bbox"]
            px, py = (bx2 - bx1) * 0.12, (by2 - by1) * 0.20
            izrez_img = slika.crop((
                max(0, int((bx1 - px) * w)),
                max(0, int((by1 - py) * h)),
                min(w, int((bx2 + px) * w)),
                min(h, int((by2 + py) * h)),
            ))

        slika_prikaz.thumbnail((660, 560))
        self.tk_slika = ImageTk.PhotoImage(slika_prikaz)
        self.lbl_slika.config(image=self.tk_slika)

        if izrez_img is not None:
            izrez_img.thumbnail((340, 100))
            self.tk_izrez = ImageTk.PhotoImage(izrez_img)
            self.lbl_izrez.config(image=self.tk_izrez, text="")
        else:
            self.tk_izrez = None
            self.lbl_izrez.config(image="", text="(Tablica nije detektirana — pročitaj s glavne slike)")

        # Ako već postoji unos za ovu sliku u GT-u, učitaj ga; inače predloži iz YOLO11n / YOLOv5s
        postojeci = next((s for s in self.gt_podaci["slike"] if s["datoteka"] == putanja.name), None)
        if postojeci:
            self.var_tablica.set(", ".join(postojeci["tablice"]))
            self.var_uvjeti.set(postojeci.get("uvjeti", ""))
        else:
            prijedlog = [k["registracija"] for k in (kand_11n or kand_v5)]
            self.var_tablica.set(", ".join(prijedlog))
            self.var_uvjeti.set("rubni / komplicirani testni uzorak")

        self.entry_tablica.focus_set()
        self.entry_tablica.select_range(0, tk.END)

    def potvrdi_i_dalje(self):
        unos = self.var_tablica.get().strip()
        tablice = [normaliziraj(x) for x in unos.split(",") if normaliziraj(x)]
        if not tablice:
            messagebox.showwarning("Prazno polje", "Upiši stvarnu registarsku oznaku ili klikni 'Preskoči'.")
            return

        putanja = self.nove_slike[self.idx]
        uvjeti = self.var_uvjeti.get().strip() or "testni uzorak"
        zapis = {
            "datoteka": putanja.name,
            "tablice": tablice,
            "drzava": "EU",
            "izvor": "dodatni_test",
            "uvjeti": uvjeti,
        }

        # Ažuriraj ili dodaj zapis
        lista = self.gt_podaci["slike"]
        for i, s in enumerate(lista):
            if s["datoteka"] == putanja.name:
                lista[i] = zapis
                break
        else:
            lista.append(zapis)

        spremi_gt(self.gt_podaci)
        self.idx += 1
        self.prikazi_trenutnu()

    def preskoci(self):
        self.idx += 1
        self.prikazi_trenutnu()

    def natrag(self):
        if self.idx > 0:
            self.idx -= 1
            self.prikazi_trenutnu()


def main():
    gt_podaci = ucitaj_gt()
    vec_oznacene = {s["datoteka"] for s in gt_podaci["slike"]}
    sve_slike = sorted(
        p for p in TEST_MAPA.iterdir()
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")
    )
    pregledaj_sve = "--sve" in sys.argv
    za_provjeru = sve_slike if pregledaj_sve else [p for p in sve_slike if p.name not in vec_oznacene]

    if not za_provjeru:
        print("Sve slike u mapi test/ već su označene u test_ground_truth.json!")
        print("Za ponovni pregled svih slika pokreni: .\\.venv\\Scripts\\python.exe provjeri_ground_truth.py --sve")
        return

    print(f"Pronađeno {len(za_provjeru)} novih slika za ručnu provjeru. Učitavam modele...")
    device = 0 if torch.cuda.is_available() else "cpu"
    yolo_v5 = YOLO(str(BAZNA_MAPA / "runs/detect/rezultati/yolov5s/weights/best.pt"))
    yolo_11n = YOLO(str(BAZNA_MAPA / "runs/detect/rezultati/yolo11n/weights/best.pt"))
    ocr = LicensePlateRecognizer(anpr_server.OCR_MODEL_NAZIV, device="cpu")

    root = tk.Tk()
    GroundTruthApp(root, za_provjeru, gt_podaci, yolo_v5, yolo_11n, ocr, device)
    root.mainloop()


if __name__ == "__main__":
    main()
