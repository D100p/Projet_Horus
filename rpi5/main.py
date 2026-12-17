#!/usr/bin/env python3
"""Horus — Raspberry Pi 5 : surveillance par caméra (YOLO26n ONNX) avec alerte.

La caméra (CSI Picamera2 ou USB) filme en continu. À chaque frame, le même
pipeline que video_demo_mp4.py / mac_demo.py est appliqué : N rotations de 45°,
inférence YOLO, filtre "personnes" (filter.py), fusion (enhance_detection.py).

Quand une NOUVELLE personne apparaît (passage absent -> présent après au moins
--min-absent frames sans détection, ou nombre de personnes qui augmente), et si
le --cooldown est écoulé : une photo annotée est prise, un JSON (GPS + infos) est
écrit, un mail est envoyé et le dossier est uploadé sur le Google Drive (alert.py).

Exemples :
    python main.py                                              # 320, caméra auto, 8 rotations
    python main.py --model models/yolo26n_640.onnx --conf 0.35  # modèle 640 (plus lent)
    python main.py --rotations 1 --cooldown 120                 # rapide, 1 seule orientation
    python main.py --camera csi                                 # force la caméra CSI
"""

import argparse
import json
import signal
import time
from pathlib import Path

import cv2
import numpy as np

from yolo_pi.camera import Camera
from yolo_pi.detector import Detector
from yolo_pi.draw import draw_detections, format_console

import filter
from enhance_detection import global_detection
from alert import alert


def parse_args():
    p = argparse.ArgumentParser(description="Horus RPi5 : photo + mail + Drive quand une nouvelle personne est détectée")
    p.add_argument("--model", default="models/yolo26n_320.onnx",
                   help="fichier .onnx (défaut : models/yolo26n_320.onnx, rapide sur Pi 5)")
    p.add_argument("--imgsz", type=int, default=None, help="taille d'entrée (défaut : lue dans le modèle)")
    p.add_argument("--resize", choices=["letterbox", "stretch"], default="letterbox")
    p.add_argument("--conf", type=float, default=0.35, help="seuil de confiance (défaut : 0.35)")
    p.add_argument("--iou", type=float, default=0.45, help="seuil IoU de la NMS (défaut : 0.45)")
    p.add_argument("--camera", default="auto",
                   help="auto (CSI si présente, sinon caméra 0), csi, index OpenCV, /dev/videoN")
    p.add_argument("--cam-width", type=int, default=1280, help="largeur caméra (photo)")
    p.add_argument("--cam-height", type=int, default=720, help="hauteur caméra (photo)")
    p.add_argument("--threads", type=int, default=4, help="threads d'inférence (défaut : 4, les 4 cœurs du Pi 5)")
    p.add_argument("--rotations", type=int, default=8,
                   help="nb de rotations de 45° comme dans video_demo_mp4.py (défaut : 8 ; 1 = désactivé)")
    p.add_argument("--cooldown", type=float, default=60.0,
                   help="secondes minimum entre deux alertes (défaut : 60)")
    p.add_argument("--min-absent", type=int, default=3,
                   help="frames sans personne avant qu'une nouvelle détection puisse re-déclencher (défaut : 3)")
    p.add_argument("--config", default="config.json", help="fichier de config mail/Drive (défaut : config.json)")
    p.add_argument("--max-frames", type=int, default=0, help="s'arrête après N frames (0 = infini)")
    return p.parse_args()


def rotate_frame(frame: np.ndarray, angle_deg: float) -> np.ndarray:
    """Remplace scipy.ndimage.rotate(frame, angle, reshape=True) de video_demo_mp4.py
    (scipy n'est pas installé sur le Pi) : rotation de `angle_deg` degrés, l'image
    de sortie tient dans le bounding box de l'image tournée, fond gris 114."""
    if angle_deg % 360 == 0:
        return frame
    h, w = frame.shape[:2]
    rad = np.deg2rad(angle_deg)
    cos_a, sin_a = abs(np.cos(rad)), abs(np.sin(rad))
    new_w = int(round(w * cos_a + h * sin_a))
    new_h = int(round(w * sin_a + h * cos_a))
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle_deg, 1.0)
    m[0, 2] += (new_w - w) / 2.0
    m[1, 2] += (new_h - h) / 2.0
    return cv2.warpAffine(frame, m, (new_w, new_h), borderValue=(114, 114, 114))


def detect_persons(detector: Detector, frame: np.ndarray, rotations: int):
    """Pipeline des démos : rotations de 45° -> YOLO -> filtre personnes -> fusion."""
    per_rotation = []
    t = None
    for i in range(rotations):
        rot = rotate_frame(frame, 45 * i)
        dets, t = detector(rot)
        per_rotation.append(filter.filter(dets))
    persons = global_detection(per_rotation)
    return persons, t


def main():
    args = parse_args()
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))

    source = int(args.camera) if args.camera.isdigit() else args.camera
    detector = Detector(args.model, args.imgsz, args.conf, args.iou, args.threads, args.resize)
    cam = Camera(source, args.cam_width, args.cam_height)
    print(f"Modèle {args.model} ({detector.family}, entrée {detector.imgsz}x{detector.imgsz}) | "
          f"caméra {cam.name} {cam.resolution[0]}x{cam.resolution[1]} | conf {args.conf} | "
          f"{args.rotations} rotation(s) de 45°")

    stop = False

    def on_sigint(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGINT, on_sigint)

    frame_id, n, fps = -1, 0, 0.0
    t_prev = time.perf_counter()
    nb_prev, absent, last_alert = 0, 0, 0.0
    try:
        while not stop:
            frame_id, frame = cam.read(frame_id)
            persons, t = detect_persons(detector, frame, args.rotations)
            n += 1

            now = time.perf_counter()
            inst = 1.0 / max(now - t_prev, 1e-6)
            t_prev = now
            fps = inst if n == 1 else 0.9 * fps + 0.1 * inst

            nb = len(persons)
            nouvelle = nb > 0 and (absent >= args.min_absent or nb > nb_prev)
            if nouvelle and (now - last_alert) >= args.cooldown:
                print(f">>> NOUVELLE PERSONNE ({nb} détectée(s)) -> photo + mail + Drive")
                annotated = draw_detections(frame, persons, fps, detector.names)
                alert(annotated, nb, cfg)
                last_alert = now

            if nb > 0:
                absent = 0
            else:
                absent += 1
            nb_prev = nb

            print(f"[{n:6d}] {fps:5.1f} FPS | inf {t.infer_ms:6.1f} ms | {nb} personne(s) "
                  f"| {format_console(persons, detector.names)}", flush=True)

            if args.max_frames and n >= args.max_frames:
                break
    finally:
        cam.release()
    print(f"\nTerminé : {n} frames.")


if __name__ == "__main__":
    main()
