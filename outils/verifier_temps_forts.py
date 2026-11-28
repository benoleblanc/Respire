"""Mesure où tombent les attaques (temps forts) de chaque pièce, en simulant l'enchaînement de l'app.

Pour chaque pièce : force de l'attaque au début de l'inspiration (t = 0) et au début de l'expiration
(t = durée d'inspiration), comparée à la plus forte attaque ailleurs dans le cycle.
Usage : python3 verifier_temps_forts.py <dossier_racine> [style ...]
"""
import subprocess, sys
import numpy as np

SR, PRE, TAIL, GAP = 44100, 1.5, 8.0, 0.5
HOP = int(0.02 * SR)


def decoder(chemin):
    brut = subprocess.run(['ffmpeg', '-v', 'error', '-i', chemin, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                          capture_output=True).stdout
    return np.frombuffer(brut, '<f4').reshape(-1, 2)


def decouper(rythme):
    """(inspiration, « encore », expiration) en secondes. « encore » vaut 0 pour 6-6, 5-5 et 4-6."""
    if rythme == 'soupir':
        return 3, 1, 8
    a, b = map(int, rythme.split('-'))
    return a, 0, b


def simuler(racine, style, rythme, amb, n=12):
    a, i2, b = decouper(rythme)
    cyc = a + i2 + b
    x = decoder(f'{racine}/musique/{style}_{rythme}_{amb}.mp3')
    reg = int(round((PRE + cyc + TAIL) * SR))
    stride = reg + int(GAP * SR)
    tot = int((n * cyc + PRE + TAIL + 2) * SR)
    m = np.zeros((tot, 2))
    for i in range(n):
        seg = 4 if i == n - 1 else (3 if i == n - 2 else i % 4)
        o = int(round(i * cyc * SR))
        s = x[seg * stride: seg * stride + reg]
        m[o:o + len(s)] += s[:tot - o]
    return m.mean(1), a, i2, cyc


def attaques(racine, style, rythme, amb):
    mono, a, i2, cyc = simuler(racine, style, rythme, amb)
    nh = len(mono) // HOP
    env = np.sqrt((mono[:nh * HOP].reshape(nh, HOP) ** 2).mean(1))
    flux = np.maximum(0, np.diff(env, prepend=env[0]))
    # cycles 3 à 8 (régime établi), position dans le cycle
    pos = np.zeros(int(cyc / 0.02))
    for c in range(3, 9):
        d = (c * cyc + PRE) / 0.02   # l'indice 0 de la simulation correspond au temps -PRE
        seg = flux[int(round(d)):int(round(d)) + len(pos)]
        pos[:len(seg)] += seg
    pos /= 6
    def force(t):
        i = int(round(t / 0.02))
        return float(pos[max(0, i - 5): i + 8].max())
    mx = float(pos.max())
    return dict(debut_insp=force(0) / mx, debut_exp=force(a + i2) / mx,
                debut_encore=(force(a) / mx if i2 else None),
                pic_t=round(float(np.argmax(pos)) * 0.02, 2), a=a, cyc=cyc)


if __name__ == '__main__':
    racine = sys.argv[1]
    styles = sys.argv[2:] or ['sentier', 'eclosion', 'resonance', 'voix']
    for st in styles:
        for r in ('6-6', '4-6', 'soupir'):
            for amb in ('majeur',):
                d = attaques(racine, st, r, amb)
                encore = f"  « encore »: {d['debut_encore']:.2f}" if d['debut_encore'] is not None else ''
                print(f"{st:9s} {r:6s} | attaque début inspiration: {d['debut_insp']:.2f}{encore}  début expiration: {d['debut_exp']:.2f}"
                      f"  (1,00 = la plus forte attaque du cycle, à t={d['pic_t']} s)")
