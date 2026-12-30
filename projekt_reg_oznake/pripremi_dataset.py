import random
import shutil
from pathlib import Path
import yaml

# 1. Putanje unutar projekta
ulaz_slike = Path("ulazni_podaci/slike")
ulaz_oznake = Path("ulazni_podaci/oznake")
dataset = Path("dataset")

# Ako mapa dataset već postoji, prvo je očisti da nema starih slika
if dataset.exists():
    shutil.rmtree(dataset)

# Kreiraj strukturu za YOLO 
for podmapa in ["images/train", "images/val", "labels/train", "labels/val"]:
    (dataset / podmapa).mkdir(parents=True, exist_ok=True)

# 2. Pronađi sve prihvaćene slike i njihove .txt oznake
slike = sorted([
    p for p in ulaz_slike.rglob("*")
    if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
])
oznake = {
    p.stem: p
    for p in ulaz_oznake.rglob("*.txt")
    if p.name.lower() not in ["labels.txt", "classes.txt"]
}

print("Pronađeno slika:", len(slike))
print("Pronađeno oznaka:", len(oznake))

# Provjera da svaka slika ima svoju oznaku
bez_oznaka = [p.name for p in slike if p.stem not in oznake]
assert not bez_oznaka, f"Nedostaju oznake za: {bez_oznaka[:5]}"

# 3. Nasumična podjela 80 % train / 20 % val 
#  Broj 42 omogućuje ponovljivu podjelu
random.seed(42)
random.shuffle(slike)

granica = int(len(slike) * 0.8)
train_slike = slike[:granica]
val_slike = slike[granica:]

#  Funkcija kopira fotografije i njihove oznake
def kopiraj_podatke(popis, skup):
    for slika in popis:
        shutil.copy2(slika, dataset / "images" / skup / slika.name)
        shutil.copy2(oznake[slika.stem], dataset / "labels" / skup / f"{slika.stem}.txt")

# Izrađujemo oba skupa
kopiraj_podatke(train_slike, "train")
kopiraj_podatke(val_slike, "val")

print("Train:", len(train_slike))
print("Validation:", len(val_slike))

# 4. Automatsko stvaranje data.yaml datoteke 
klase = ["registracija"]

# Provjeravamo ispravnost YOLO oznaka.
for datoteka in (dataset / "labels").rglob("*.txt"):
    for red in datoteka.read_text(encoding="utf-8").splitlines():
        if not red.strip():
            continue  # preskače eventualni prazni redak (ili praznu background oznaku)
        dijelovi = red.split()

        assert len(dijelovi) == 5, f"Neispravna oznaka: {datoteka}"

        klasa = int(dijelovi[0])
        koordinate = [float(x) for x in dijelovi[1:]]

        assert 0 <= klasa < len(klase), f"Nepoznata klasa u {datoteka}"
        assert all(0 <= x <= 1 for x in koordinate), f"Neispravne koordinate u {datoteka}"

print("Sve YOLO oznake su ispravne!")

# Konfiguracija dataseta

konfiguracija = {
    "path": str(dataset.resolve()),
    "train": "images/train",
    "val": "images/val",
    "names": dict(enumerate(klase)),
}

# Zapisujemo data.yaml
with open(dataset / "data.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(konfiguracija, f, sort_keys=False, allow_unicode=True)

print("\nSadržaj data.yaml:")
print((dataset / "data.yaml").read_text(encoding="utf-8"))

# brza vizualna provjera 1 slike
import os
import sys

_tcl_dir = Path(sys.base_prefix) / "tcl"
if (_tcl_dir / "tcl8.6").exists():
    os.environ.setdefault("TCL_LIBRARY", str(_tcl_dir / "tcl8.6"))
    os.environ.setdefault("TK_LIBRARY", str(_tcl_dir / "tk8.6"))
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from PIL import Image

# Uzimamo prvu fotografiju za treniranje (vizualna provjera okvira).
slika_path = train_slike[0]
putanja = dataset / "images/train" / slika_path.name
slika = Image.open(putanja)
oznaka_path = dataset / "labels/train" / (slika_path.stem + ".txt")

fig, ax = plt.subplots(figsize=(10, 7))
ax.imshow(slika)

sirina, visina = slika.size

for red in oznaka_path.read_text(encoding="utf-8").splitlines():
    if not red.strip():
        continue
    klasa, x, y, w, h = map(float, red.split())

    # YOLO normalizirane koordinate (0..1) pretvaramo u piksele.
    lijevo = (x - w / 2) * sirina
    gore = (y - h / 2) * visina

    # Crtamo pravokutnik oko tablice.
    okvir = patches.Rectangle(
        (lijevo, gore),
        w * sirina,
        h * visina,
        fill=False,
        edgecolor="lime",
        linewidth=2
    )
    ax.add_patch(okvir)

    # Ispisujemo naziv klase.
    ax.text(
        lijevo, gore,
        klase[int(klasa)],
        fontsize=12,
        bbox={"facecolor": "white", "alpha": 0.8}
    )

ax.axis("off")
plt.show()