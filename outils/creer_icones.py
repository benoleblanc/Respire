"""Dessine les icônes de l'application Respire (PWA) : un point doré sur la vague de l'image « Colline ».

Usage :  python creer_icones.py <dossier_racine_du_depot>
Écrit icons/icon-192.png, icons/icon-512.png et icons/apple-touch-icon.png (180 x 180).
Le dessin reste dans la zone centrale de l'image (80 %), pour que les icônes « maskables » d'Android
puissent être découpées en rond ou en carré arrondi sans rien couper. Dépendance : numpy.
"""
import os
import struct
import sys
import zlib

import numpy as np

HAUT = np.array([18, 42, 61], float)      # fond, haut (#122a3d)
BAS = np.array([29, 59, 74], float)       # fond, bas  (#1d3b4a)
VAGUE = np.array([200, 236, 230], float)  # trait de la vague
OR = np.array([242, 200, 121], float)     # point doré (#f2c879)


def dessiner(taille, sur=4):
    """Image taille x taille (RGB, uint8), dessinée en sur-échantillonnage pour des bords lisses."""
    n = taille * sur
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n          # coordonnées entre 0 et 1
    img = HAUT + (BAS - HAUT) * y[..., None]        # dégradé vertical

    # la vague : plate, puis une bosse qui monte et redescend (même courbe que l'inspiration et l'expiration)
    x0, x1, bas, haut = 0.20, 0.80, 0.64, 0.40
    u = np.clip((x - x0) / (x1 - x0), 0, 1)
    f = bas - (bas - haut) * 0.5 * (1 - np.cos(2 * np.pi * u))
    pente = np.gradient(f, axis=1) * n
    dist = np.abs(y - f) * np.cos(np.arctan(pente))   # distance au trait
    epaisseur = 0.017
    alpha = np.clip((epaisseur - dist) * n + 0.5, 0, 1) * np.clip((x - 0.17) / 0.05, 0, 1) * np.clip((0.83 - x) / 0.05, 0, 1)
    img = img * (1 - alpha[..., None] * 0.85) + VAGUE * alpha[..., None] * 0.85

    # le point doré, au sommet, avec un halo doux
    cx, cy, r = 0.5, haut, 0.062
    d = np.hypot(x - cx, y - cy)
    halo = np.clip(1 - d / (r * 3.6), 0, 1) ** 2 * 0.55
    img = img * (1 - halo[..., None]) + OR * halo[..., None]
    disque = np.clip((r - d) * n + 0.5, 0, 1)
    img = img * (1 - disque[..., None]) + OR * disque[..., None]

    img = img.reshape(taille, sur, taille, sur, 3).mean((1, 3))   # retour à la taille finale
    return np.clip(img + 0.5, 0, 255).astype(np.uint8)


def ecrire_png(chemin, img):
    h, l, _ = img.shape
    brut = b''.join(b'\x00' + img[i].tobytes() for i in range(h))

    def bloc(type_, data):
        return struct.pack('>I', len(data)) + type_ + data + struct.pack('>I', zlib.crc32(type_ + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n' + bloc(b'IHDR', struct.pack('>IIBBBBB', l, h, 8, 2, 0, 0, 0))
           + bloc(b'IDAT', zlib.compress(brut, 9)) + bloc(b'IEND', b''))
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, 'wb') as f:
        f.write(png)


if __name__ == '__main__':
    racine = sys.argv[1]
    for nom, taille in (('icon-192.png', 192), ('icon-512.png', 512), ('apple-touch-icon.png', 180)):
        ecrire_png(os.path.join(racine, 'icons', nom), dessiner(taille))
        print('ok', nom)
