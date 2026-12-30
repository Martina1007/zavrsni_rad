from pathlib import Path
import torch
from ultralytics import YOLO


def main():
    # Provjera je li dostupna NVIDIA grafička kartica (CUDA)
    if torch.cuda.is_available():
        device = 0
        print("Treniram na GPU:", torch.cuda.get_device_name(0))
    else:
        device = "cpu"
        print("GPU nije dostupan, treniram na CPU.")

    # Učitavamo predtrenirani YOLOv5su model (transfer learning)
    model = YOLO("yolov5su.pt")

    # Pokrećemo treniranje na vlastitom datasetu
    model.train(
        data="dataset/data.yaml",
        epochs=60,          # broj prolazaka kroz cijeli trening skup
        imgsz=640,          # veličina na koju YOLO skalira ulazne slike
        batch=8,            # broj slika u jednoj seriji 
        device=device,
        workers=2,          # broj procesa za učitavanje slika
        cos_lr=True,        # glatko smanjivanje stope učenja (bolja preciznost)
        patience=15,        # rano zaustavljanje ako 15 epoha nema napretka
        project="rezultati",
        name="yolov5s",
        exist_ok=False,     # svaki novi trening spremi u novu mapu (moj_model, moj_model2...)
    )

    # Ispis putanje i završnih validacijskih metrika
    mapa_rezultata = Path(model.trainer.save_dir)
    print("\nTreniranje završeno! Rezultati su u:", mapa_rezultata)
    print("Najbolji model (težine):", mapa_rezultata / "weights" / "best.pt")

    metrike = model.val(data="dataset/data.yaml", device=device, batch=8)
    print(f"Precision:  {metrike.box.mp * 100:.2f} %")
    print(f"Recall:     {metrike.box.mr * 100:.2f} %")
    print(f"mAP@50:     {metrike.box.map50 * 100:.2f} %")
    print(f"mAP@50-95:  {metrike.box.map * 100:.2f} %")


# Na Windowsima je ovo obavezno kad se koristi workers > 0
if __name__ == "__main__":
    main()