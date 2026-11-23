"""Générateur des pièces musicales de l'app Respire.

Chaque pièce guide une respiration rythmée (cohérence cardiaque) :
  - un accord plaqué (clair, plus haut) au début de l'inspiration,
  - 4 notes de piano qui montent par degrés, de plus en plus fortes,
  - un accord plaqué (plus grave, plus doux) au début de l'expiration,
  - 4 notes qui redescendent, de plus en plus douces,
  - une nappe très subtile qui gonfle et se retire avec la respiration.

Usage :
    python3 generer_pieces.py <dossier_sortie> [--wav]

Produit, pour chaque rythme x ambiance : un MP3, un MIDI et le fichier pieces.json.
Dépendances : numpy, scipy, midiutil, ffmpeg (pour le MP3).
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np
from midiutil import MIDIFile
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
DUREE = 300.0                       # 5 minutes
RYTHMES = [(6, 6), (5, 5), (4, 6)]  # (inspiration, expiration) en secondes
AMBIANCES = ['majeur', 'mineur']

# Do majeur : C - G - Am - F   |   Do mineur : Cm - Ab - Eb - Bb
HARMONIE = {
    'majeur': dict(
        accords=['C', 'G', 'Am', 'F'],
        defs={
            'C':  dict(racine=48, iv=[0, 4, 7], depart=60),
            'G':  dict(racine=43, iv=[0, 4, 7], depart=55),
            'Am': dict(racine=45, iv=[0, 3, 7], depart=57),
            'F':  dict(racine=41, iv=[0, 4, 7], depart=60),
        },
        gamme=(0, 2, 4, 5, 7, 9, 11),
        tonique='C',
    ),
    'mineur': dict(
        accords=['Cm', 'Ab', 'Eb', 'Bb'],
        defs={
            'Cm': dict(racine=48, iv=[0, 3, 7], depart=60),
            'Ab': dict(racine=44, iv=[0, 4, 7], depart=56),
            'Eb': dict(racine=51, iv=[0, 4, 7], depart=63),
            'Bb': dict(racine=46, iv=[0, 4, 7], depart=58),
        },
        gamme=(0, 2, 3, 5, 7, 8, 10),
        tonique='Cm',
    ),
}


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def piano(rng, midi, vel, length=7.0):
    f0 = mtof(midi)
    t = np.arange(int(SR * length)) / SR
    tau = max(1.8, 5.0 - (midi - 40) * 0.05)
    out = np.zeros_like(t)
    nh = 9 if vel > 0.5 else 7
    for n in range(1, nh + 1):
        fn = n * f0 * np.sqrt(1 + 0.00015 * n * n)
        if fn > 9000:
            break
        a = (1.0 / n ** 1.4) * (1 if n < 4 else (0.55 + 0.4 * vel))
        dec = np.exp(-t / (tau / (1 + 0.4 * (n - 1))))
        for det in (-0.25, 0.25):
            out += a * dec * np.sin(2 * np.pi * (fn + det * n * 0.35) * t + rng.uniform(0, 6.28))
    out *= np.minimum(1, t / 0.014) * np.minimum(1, (length - t) / 0.8)
    ham = rng.standard_normal(len(t)) * np.exp(-t / 0.02) * 0.015 * vel
    out += sosfilt(butter(2, 2200, 'low', fs=SR, output='sos'), ham)
    return out / 9.0 * vel


def reponse_impulsionnelle(seed):
    r = np.random.default_rng(seed)
    n = int(SR * 3.4)
    t = np.arange(n) / SR
    h = r.standard_normal(n) * np.exp(-t / 0.85)
    h = sosfilt(butter(2, 4500, 'low', fs=SR, output='sos'), h)
    h[: int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))
    return h / np.sqrt(np.sum(h ** 2))


def progression(accords, tonique, ncyc):
    """Boucle d'accords; l'avant-dernier est le 4e accord, le dernier la tonique (résolution)."""
    prog = [accords[i % 4] for i in range(ncyc)]
    prog[-2] = accords[3]
    prog[-1] = tonique
    return prog


def composer(insp, exp, ambiance, dossier, nom, wav=False):
    H = HARMONIE[ambiance]
    cycle = float(insp + exp)
    ncyc = int(round(DUREE / cycle))
    N = int(SR * DUREE)
    rng = np.random.default_rng(1000 + insp * 10 + exp + (0 if ambiance == 'majeur' else 500))
    prog = progression(H['accords'], H['tonique'], ncyc)
    pas_i, pas_e = insp / 4.0, exp / 4.0
    gamme = [m for m in range(36, 90) if m % 12 in H['gamme']]

    L = np.zeros(N + SR * 8)
    R = np.zeros(N + SR * 8)
    midi = MIDIFile(2, deinterleave=False)
    midi.addTempo(0, 0, 60)   # 60 BPM : 1 temps = 1 seconde
    midi.addTempo(1, 0, 60)
    midi.addProgramChange(0, 0, 0, 0)    # piano
    midi.addProgramChange(1, 1, 0, 89)   # nappe "warm"

    def ajouter(sig, debut, pan):
        i = int(debut * SR)
        if i >= len(L):
            return
        seg = sig[: len(L) - i]
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        L[i:i + len(seg)] += seg * gl
        R[i:i + len(seg)] += seg * gr

    for ci, nom_acc in enumerate(prog):
        d = H['defs'][nom_acc]
        r0, iv = d['racine'], d['iv']
        base = ci * cycle
        dernier = ci == ncyc - 1
        i0 = gamme.index(d['depart'])
        seq = [gamme[i0 + k] for k in range(4)]

        # accord plaqué : début de l'inspiration (position ouverte, plus clair)
        for m in [r0, r0 + 12, r0 + 12 + iv[1], r0 + 12 + iv[2], r0 + 24]:
            ajouter(piano(rng, m, 0.46, 7.0), base, 0.0)
            midi.addNote(0, 0, m, base, 5.5, 58)
        # accord plaqué : début de l'expiration (plus grave, plus doux)
        grave = r0 - 12 if r0 - 12 >= 32 else r0
        exh = sorted({grave, r0, r0 + iv[1], r0 + iv[2]})
        for m in exh:
            ajouter(piano(rng, m, 0.34, 9.0 if dernier else 7.0), base + insp, 0.0)
            midi.addNote(0, 0, m, base + insp, 6.5 if dernier else 5.5, 44)

        # inspiration : 4 notes qui montent, de plus en plus fortes
        for k, m in enumerate(seq):
            v = 0.30 + 0.13 * k
            tt = base + pas_i * k
            ajouter(piano(rng, m, v, 6.0), tt, -0.2 + 0.1 * k)
            midi.addNote(0, 0, m, tt, min(2.5, pas_i * 1.6), int(v * 127))
        # expiration : on repart du sommet et on redescend, de plus en plus doux
        for k, m in enumerate(reversed(seq)):
            v = 0.58 - 0.11 * k
            tt = base + insp + pas_e * k
            fin = dernier and k == 3
            ajouter(piano(rng, m, v, 9.0 if fin else 6.0), tt, 0.2 - 0.1 * k)
            midi.addNote(0, 0, m, tt, 5.0 if fin else min(2.5, pas_e * 1.6), int(v * 127))

    # nappe très subtile qui respire avec l'utilisateur
    EXT = 1.5
    t_seg = np.arange(int(SR * (cycle + 2 * EXT))) / SR
    for ci, nom_acc in enumerate(prog):
        d = H['defs'][nom_acc]
        r0, iv = d['racine'], d['iv']
        notes = [r0 + 12, r0 + 12 + iv[2], r0 + 24 + iv[1]]
        tl = t_seg - EXT
        # monte pendant l'inspiration, redescend pendant l'expiration
        x = np.clip(tl, 0, cycle)
        phase = np.where(x < insp, 0.5 * (1 - np.cos(np.pi * x / insp)),
                         0.5 * (1 + np.cos(np.pi * (x - insp) / exp)))
        respir = 0.05 + 0.95 * phase ** 1.0
        bord = np.minimum(1, np.minimum((tl + EXT) / EXT, (cycle + EXT - tl) / EXT))
        env = respir * np.sin(bord * np.pi / 2) ** 2
        sig = np.zeros_like(t_seg)
        for m in notes:
            f = mtof(m)
            for det in (-0.6, 0.0, 0.6):
                sig += np.sin(2 * np.pi * (f + det) * t_seg + rng.uniform(0, 6.28)) \
                    + 0.25 * np.sin(2 * np.pi * 2 * (f + det) * t_seg)
        sig *= env * 0.016
        if ci == 0:
            ajouter(sig[int(EXT * SR):], 0, 0.0)
        else:
            ajouter(sig, ci * cycle - EXT, 0.0)
        midi.addNote(1, 1, notes[0], ci * cycle, cycle, 40)
        midi.addNote(1, 1, notes[1], ci * cycle, cycle, 36)

    # réverbération douce
    L = 0.70 * L + 0.36 * fftconvolve(L, reponse_impulsionnelle(5))[: len(L)]
    R = 0.70 * R + 0.36 * fftconvolve(R, reponse_impulsionnelle(6))[: len(R)]
    L, R = L[:N], R[:N]

    # fondu d'entrée court, fondu de fermeture sur les 16 dernières secondes
    t = np.arange(N) / SR
    FO = 16.0
    g = np.minimum(1, t / 1.5) ** 2 * np.where(
        t > DUREE - FO, np.cos(np.clip((t - (DUREE - FO)) / FO, 0, 1) * np.pi / 2) ** 2, 1.0)
    L *= g
    R *= g
    k = 0.7 / max(np.abs(L).max(), np.abs(R).max())
    L *= k
    R *= k

    chemin_wav = os.path.join(dossier, nom + '.wav')
    st = (np.stack([L, R], 1) * 32767).astype('<i2')
    with wave.open(chemin_wav, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', chemin_wav,
                    '-codec:a', 'libmp3lame', '-q:a', '3',
                    os.path.join(dossier, nom + '.mp3')], check=True)
    if not wav:
        os.remove(chemin_wav)
    with open(os.path.join(dossier, nom + '.mid'), 'wb') as f:
        midi.writeFile(f)
    return ncyc


def main():
    sortie = sys.argv[1]
    wav = '--wav' in sys.argv
    os.makedirs(sortie, exist_ok=True)
    manifeste = []
    for insp, exp in RYTHMES:
        for amb in AMBIANCES:
            nom = f'respire_{insp}-{exp}_{amb}'
            ncyc = composer(insp, exp, amb, sortie, nom, wav)
            manifeste.append(dict(
                id=nom, rythme=f'{insp}-{exp}', inspiration_s=insp, expiration_s=exp,
                ambiance=amb, duree_s=int(DUREE), cycles=ncyc,
                audio=nom + '.mp3', midi=nom + '.mid'))
            print('ok', nom, ncyc, 'cycles', flush=True)
    with open(os.path.join(sortie, 'pieces.json'), 'w', encoding='utf-8') as f:
        json.dump(manifeste, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
