"""Générateur de la musique de l'app Respire.

Pour chaque style x rythme x ambiance, on produit un fichier MP3 « planche » qui contient 5 morceaux
de un cycle chacun : les 4 accords de la progression + la fin (retour à la tonique). L'app enchaîne
ces morceaux pour durer 3, 5 ou 10 minutes. Chaque morceau est rendu seul, avec une courte
pré-entrée (PRE) et une queue de résonance (TAIL) : en les additionnant avec un décalage d'un cycle,
on obtient exactement le même son que si toute la pièce avait été rendue d'un seul bloc.

Produit aussi un MIDI de 5 minutes par pièce (pour modifier le son dans un logiciel) et catalogue.js.

Usage :  python3 generer_musique.py <dossier_racine_du_depot> [--rapide]
Dépendances : numpy, scipy, midiutil, ffmpeg.
"""
import json
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
from midiutil import MIDIFile
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
PRE = 1.5      # pré-entrée avant le début du cycle (fondu d'entrée de la nappe)
TAIL = 8.0     # résonance après la fin du cycle
GAP = 0.5      # silence entre deux morceaux dans la planche
RYTHMES = [(6, 6), (5, 5), (4, 6)]
AMBIANCES = ['majeur', 'mineur']
DUREES = [3, 5, 10]

STYLES = [
    dict(id='ruisseau', nom='Ruisseau', instrument='Piano',
         desc="Des arpèges de piano qui montent puis redescendent, comme l'eau qui coule."),
    dict(id='veillee', nom='Veillée', instrument='Guitare',
         desc="Des arpèges de guitare acoustique, chaleureux, comme près du feu."),
    dict(id='sentier', nom='Sentier', instrument='Piano',
         desc="Des accords posés au début de chaque souffle et une mélodie lente, pas à pas."),
    dict(id='eclosion', nom='Éclosion', instrument='Nappe douce',
         desc="Les notes d'un accord s'ajoutent une à une à l'inspiration, puis se retirent à l'expiration."),
    dict(id='brume', nom='Brume', instrument='Nappe douce',
         desc="Une nappe qui glisse doucement vers le haut, puis vers le bas."),
    dict(id='souffle', nom='Souffle', instrument='Nappe et cloches',
         desc="Presque rien : une nappe qui respire et quelques notes éparses."),
]
STYLE_IDS = [s['id'] for s in STYLES]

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
        gamme=(0, 2, 4, 5, 7, 9, 11), tonique='C'),
    'mineur': dict(
        accords=['Cm', 'Ab', 'Eb', 'Bb'],
        defs={
            'Cm': dict(racine=48, iv=[0, 3, 7], depart=60),
            'Ab': dict(racine=44, iv=[0, 4, 7], depart=56),
            'Eb': dict(racine=51, iv=[0, 4, 7], depart=63),
            'Bb': dict(racine=46, iv=[0, 4, 7], depart=58),
        },
        gamme=(0, 2, 3, 5, 7, 8, 10), tonique='Cm'),
}

# volume moyen visé (RMS) selon le style
CIBLE_RMS = dict(ruisseau=0.10, veillee=0.10, sentier=0.11, eclosion=0.09, brume=0.08, souffle=0.075)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def niveau_arr(x, insp, exp):
    return np.where(x < insp, 0.5 * (1 - np.cos(np.pi * x / insp)),
                    0.5 * (1 + np.cos(np.pi * (x - insp) / exp)))


# ---------------------------------------------------------------- instruments
def piano(rng, midi, vel, length):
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


def guitare(rng, midi, vel, length):
    f0 = mtof(midi)
    t = np.arange(int(SR * length)) / SR
    tau = max(1.4, 4.2 - (midi - 40) * 0.05)
    out = np.zeros_like(t)
    for n in range(1, 14):
        fn = n * f0 * np.sqrt(1 + 0.00008 * n * n)
        if fn > 7000:
            break
        pincement = abs(np.sin(n * np.pi * 0.17)) + 0.15
        a = pincement / n ** 1.1
        dec = np.exp(-t / (tau / (1 + 0.55 * (n - 1))))
        out += a * dec * np.sin(2 * np.pi * fn * t + rng.uniform(0, 6.28))
    out *= np.minimum(1, t / 0.004) * np.minimum(1, (length - t) / 0.7)
    click = rng.standard_normal(len(t)) * np.exp(-t / 0.012) * 0.05 * vel
    out += sosfilt(butter(2, 1800, 'low', fs=SR, output='sos'), click)
    corps = sosfilt(butter(2, [90, 140], 'band', fs=SR, output='sos'), out)
    out = out + 0.5 * corps
    return out / 6.0 * vel


def ton(rng, midi, vel, length, rel):
    """Son tenu et doux (attaque lente, relâchement progressif) pour Éclosion."""
    f0 = mtof(midi)
    t = np.arange(int(SR * length)) / SR
    out = np.zeros_like(t)
    for h, a in ((1, 1.0), (2, 0.32), (3, 0.12), (4, 0.05)):
        for det in (-0.35, 0.35):
            out += a * np.sin(2 * np.pi * (f0 * h + det) * t + rng.uniform(0, 6.28))
    att = np.minimum(1, t / 0.55) ** 1.5
    r = np.clip((length - t) / rel, 0, 1)
    return out * att * np.sin(r * np.pi / 2) ** 2 * vel * 0.17


SYNTH = dict(piano=lambda r, m, v, l, rel: piano(r, m, v, l),
             guitar=lambda r, m, v, l, rel: guitare(r, m, v, l),
             tone=lambda r, m, v, l, rel: ton(r, m, v, l, rel))


# ---------------------------------------------------------------- écriture musicale
# Règle de base : les TEMPS FORTS sont le début de l'inspiration et le début de l'expiration.
# Un accord franc y est frappé (plus haut et plus clair à l'inspiration, plus grave à l'expiration),
# il résonne pendant sa phase puis s'éteint juste avant le temps fort suivant. Tout le reste
# (arpèges, mélodie, nappe) reste nettement plus doux que ces accords.
V_INSP = 0.70   # force de l'accord au début de l'inspiration
V_EXP = 0.78    # début de l'expiration : plus grave, donc frappé plus fort pour s'entendre aussi bien


def notes_arpege(d):
    r, iv = d['racine'], d['iv']
    return [r, r + 7, r + 12, r + 12 + iv[1], r + 12 + iv[2], r + 24]


def temps_forts(ev, d, insp, exp, final, instr, v_insp, v_exp, leger=False):
    r, iv = d['racine'], d['iv']
    if leger:   # accords plus clairsemés (nappes, cloches)
        haut = [r + 12, r + 12 + iv[2], r + 24]
        bas = [r, r + 12]
    else:
        haut = [r, r + 12, r + 12 + iv[1], r + 12 + iv[2], r + 24]
        grave = r - 12 if r - 12 >= 32 else r
        bas = sorted({grave, r, r + iv[1], r + iv[2]})
    etale = 0.035 if instr == 'guitar' else 0.0   # guitare : accord légèrement gratté
    for k, m in enumerate(haut):
        ev.append(dict(i=instr, m=m, t=k * etale, len=insp + 0.5 - k * etale, v=v_insp, pan=0.0))
    for k, m in enumerate(bas):
        longueur = 9.0 if final else exp + 0.5
        ev.append(dict(i=instr, m=m, t=insp + k * etale, len=longueur - k * etale, v=v_exp, pan=0.0))


def construire(style, d, gamme_pcs, insp, exp, final):
    """Événements d'un cycle : (liste d'événements, spécification de la nappe)."""
    r, iv = d['racine'], d['iv']
    ev = []
    pad_notes = [r + 12, r + 12 + iv[2], r + 24 + iv[1]]
    pad = dict(kind='pad', notes=pad_notes, gain=0.012, floor=0.08)

    if style in ('ruisseau', 'veillee'):
        instr = 'piano' if style == 'ruisseau' else 'guitar'
        temps_forts(ev, d, insp, exp, final, instr, V_INSP, V_EXP)
        arp = notes_arpege(d)
        # montée douce : 5 notes qui suivent l'accord, de plus en plus hautes
        for k in range(1, 6):
            ev.append(dict(i=instr, m=arp[k], t=k * insp / 6.0, len=3.5, v=0.22 + 0.02 * k, pan=-0.4 + 0.15 * k))
        # descente douce : 5 notes qui suivent l'accord, de plus en plus basses
        for j in range(1, 6):
            ev.append(dict(i=instr, m=arp[5 - j], t=insp + j * exp / 6.0, len=3.5, v=0.30 - 0.03 * j, pan=0.4 - 0.15 * j))
        pad['gain'] = 0.010 if style == 'ruisseau' else 0.008

    elif style == 'sentier':
        temps_forts(ev, d, insp, exp, final, 'piano', V_INSP, V_EXP)
        gamme = [m for m in range(36, 90) if m % 12 in gamme_pcs]
        i0 = gamme.index(d['depart'])
        seq = [gamme[i0 + k] for k in range(4)]
        for k in range(1, 4):      # mélodie qui monte, par degrés
            ev.append(dict(i='piano', m=seq[k], t=k * insp / 4.0, len=3.5, v=0.26 + 0.02 * k, pan=-0.2 + 0.1 * k))
        for k in range(1, 4):      # mélodie qui redescend, par degrés
            ev.append(dict(i='piano', m=seq[3 - k], t=insp + k * exp / 4.0, len=3.5, v=0.30 - 0.03 * k, pan=0.2 - 0.1 * k))
        pad['gain'] = 0.012

    elif style == 'eclosion':
        temps_forts(ev, d, insp, exp, final, 'piano', 0.62, 0.82)
        voix = [r, r + 12, r + 12 + iv[1], r + 12 + iv[2], r + 24]
        for k, m in enumerate(voix):
            entree = k * insp / 5.0
            sortie = insp + (4 - k) * exp / 5.0
            rel = 3.0 if (final and k == 0) else 1.2
            ev.append(dict(i='tone', m=m, t=entree, len=(sortie - entree) + rel, rel=rel, v=0.22 + 0.015 * k, pan=-0.25 + 0.12 * k))
        pad['gain'] = 0.008; pad['floor'] = 0.05

    elif style == 'brume':
        temps_forts(ev, d, insp, exp, final, 'piano', 0.62, 0.86, leger=True)
        pad = dict(kind='glide', notes=pad_notes + [r + 24], gain=0.018, floor=0.10, shift=2.0)

    elif style == 'souffle':
        temps_forts(ev, d, insp, exp, final, 'piano', 0.62, 0.86, leger=True)
        pad = dict(kind='pad', notes=pad_notes + [r + 24 + iv[2]], gain=0.022, floor=0.03)
    return ev, pad


# ---------------------------------------------------------------- rendu audio
def reponse_impulsionnelle(seed):
    r = np.random.default_rng(seed)
    n = int(SR * 3.4)
    t = np.arange(n) / SR
    h = r.standard_normal(n) * np.exp(-t / 0.85)
    h = sosfilt(butter(2, 4500, 'low', fs=SR, output='sos'), h)
    h[: int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))
    return h / np.sqrt(np.sum(h ** 2))


IR_L, IR_R = reponse_impulsionnelle(5), reponse_impulsionnelle(6)


def signal_nappe(rng, pad, cyc, insp, exp, n):
    ext = PRE
    t = np.arange(int(SR * (cyc + 2 * ext))) / SR
    tl = t - ext
    x = np.clip(tl, 0, cyc)
    lv = niveau_arr(x, insp, exp)
    respir = pad['floor'] + (1 - pad['floor']) * lv
    bord = np.minimum(1, np.minimum((tl + ext) / ext, (cyc + ext - tl) / ext))
    env = respir * np.sin(bord * np.pi / 2) ** 2
    sig = np.zeros_like(t)
    for m in pad['notes']:
        f = mtof(m)
        for det in (-0.6, 0.0, 0.6):
            if pad['kind'] == 'glide':
                fi = (f + det) * 2 ** (pad['shift'] * lv / 12.0)
                ph = 2 * np.pi * np.cumsum(fi) / SR + rng.uniform(0, 6.28)
                sig += np.sin(ph) + 0.25 * np.sin(2 * ph)
            else:
                p1, p2 = rng.uniform(0, 6.28, 2)
                sig += np.sin(2 * np.pi * (f + det) * t + p1) + 0.25 * np.sin(2 * np.pi * 2 * (f + det) * t + p2)
    return sig * env * pad['gain']


def rendre_morceau(style, d, gamme_pcs, insp, exp, final, seed):
    cyc = insp + exp
    n = int(round((PRE + cyc + TAIL) * SR))
    L = np.zeros(n)
    R = np.zeros(n)
    rng = np.random.default_rng(seed)
    ev, pad = construire(style, d, gamme_pcs, insp, exp, final)

    def poser(sig, t, pan):
        i = int(round((PRE + t) * SR))
        seg = sig[: n - i]
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        L[i:i + len(seg)] += seg * gl
        R[i:i + len(seg)] += seg * gr

    for e in ev:
        longueur = min(e['len'], cyc + TAIL - 1.0 - e['t'])
        poser(SYNTH[e['i']](rng, e['m'], e['v'], longueur, e.get('rel', 1.4)), e['t'], e['pan'])
    nappe = signal_nappe(rng, pad, cyc, insp, exp, n)
    L[: len(nappe)] += nappe
    R[: len(nappe)] += nappe
    L = 0.70 * L + 0.36 * fftconvolve(L, IR_L)[:n]
    R = 0.70 * R + 0.36 * fftconvolve(R, IR_R)[:n]
    # fondu d'entrée très court et fondu de sortie sur la fin de la queue
    f = int(0.03 * SR)
    L[:f] *= np.linspace(0, 1, f); R[:f] *= np.linspace(0, 1, f)
    q = int(1.5 * SR)
    c = np.cos(np.linspace(0, np.pi / 2, q)) ** 2
    L[-q:] *= c; R[-q:] *= c
    return L, R


def progression(accords, tonique, ncyc):
    prog = [accords[i % 4] for i in range(ncyc)]
    prog[-2] = accords[3]
    prog[-1] = tonique
    return prog


def normaliser(morceaux, cyc, cible):
    """Simule l'enchaînement fait par l'app et règle le volume de façon uniforme."""
    seq = [0, 1, 2, 3, 0, 1, 2, 3, 4]
    n = len(morceaux[0][0])
    total = int((len(seq) * cyc + PRE + TAIL + 2) * SR) + n
    mL = np.zeros(total); mR = np.zeros(total)
    for i, s in enumerate(seq):
        o = int(round(i * cyc * SR))
        mL[o:o + n] += morceaux[s][0]
        mR[o:o + n] += morceaux[s][1]
    a, b = int((4 * cyc + PRE) * SR), int((8 * cyc + PRE) * SR)
    rms = float(np.sqrt((mL[a:b] ** 2 + mR[a:b] ** 2).mean() / 2))
    crete = float(max(np.abs(mL).max(), np.abs(mR).max()))
    return min(cible / rms, 0.85 / crete), rms, crete


def produire(args):
    style, insp, exp, amb, racine, rapide = args
    H = HARMONIE[amb]
    cyc = insp + exp
    sid = STYLE_IDS.index(style)
    base_seed = 100 * sid + 10 * insp + exp + (0 if amb == 'majeur' else 7)
    ordre = list(H['accords']) + [H['tonique']]
    morceaux = []
    for k, nom in enumerate(ordre):
        final = k == 4
        morceaux.append(rendre_morceau(style, H['defs'][nom], H['gamme'], insp, exp, final, base_seed * 10 + k))
    gain, rms, crete = normaliser(morceaux, cyc, CIBLE_RMS[style])
    n = len(morceaux[0][0])
    ecart = np.zeros(int(GAP * SR))
    L = np.concatenate([np.concatenate([m[0] * gain, ecart]) for m in morceaux])
    R = np.concatenate([np.concatenate([m[1] * gain, ecart]) for m in morceaux])
    nom = f'{style}_{insp}-{exp}_{amb}'
    dossier = os.path.join(racine, 'musique')
    os.makedirs(dossier, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, nom + '.wav')
        st = (np.stack([L, R], 1) * 32767).astype('<i2')
        with wave.open(wav, 'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes(st.tobytes())
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-codec:a', 'libmp3lame',
                        '-b:a', '80k', os.path.join(dossier, nom + '.mp3')], check=True)
    ecrire_midi(style, insp, exp, amb, os.path.join(racine, 'midi', nom + '.mid'))
    return nom, round(rms, 3), round(crete, 2), round(gain, 2)


def ecrire_midi(style, insp, exp, amb, chemin):
    H = HARMONIE[amb]
    cyc = insp + exp
    ncyc = int(round(300 / cyc))
    prog = progression(H['accords'], H['tonique'], ncyc)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    m = MIDIFile(2, deinterleave=False)
    m.addTempo(0, 0, 60); m.addTempo(1, 0, 60)   # 60 BPM : 1 temps = 1 seconde
    prog0 = {'veillee': 24, 'eclosion': 89}.get(style, 0)
    m.addProgramChange(0, 0, 0, prog0)
    m.addProgramChange(1, 1, 0, 89)
    for ci, nom in enumerate(prog):
        ev, pad = construire(style, H['defs'][nom], H['gamme'], insp, exp, ci == ncyc - 1)
        for e in ev:
            m.addNote(0, 0, e['m'], ci * cyc + e['t'], min(e['len'], 6.5), int(e['v'] * 127))
        for k, p in enumerate(pad['notes'][:2]):
            m.addNote(1, 1, p, ci * cyc, cyc, 40 - 4 * k)
    with open(chemin, 'wb') as f:
        m.writeFile(f)


def ecrire_catalogue(racine):
    cat = dict(
        pre=PRE, tail=TAIL, gap=GAP, durees=DUREES,
        rythmes=[dict(id=f'{a}-{b}', insp=a, exp=b) for a, b in RYTHMES],
        ambiances=AMBIANCES,
        styles=[dict(id=s['id'], nom=s['nom'], instrument=s['instrument'], desc=s['desc']) for s in STYLES])
    with open(os.path.join(racine, 'catalogue.js'), 'w', encoding='utf-8') as f:
        f.write('// Généré par outils/generer_musique.py : ne pas modifier à la main.\n')
        f.write('window.CATALOGUE = ' + json.dumps(cat, ensure_ascii=False, indent=2) + ';\n')


def main():
    racine = sys.argv[1]
    os.makedirs(racine, exist_ok=True)
    ecrire_catalogue(racine)
    travaux = [(s, a, b, amb, racine, False) for s in STYLE_IDS for a, b in RYTHMES for amb in AMBIANCES]
    if '--un' in sys.argv:
        travaux = travaux[:1]
    with mp.Pool(min(os.cpu_count() or 1, 4)) as pool:
        for res in pool.imap_unordered(produire, travaux):
            print('ok', *res, flush=True)


if __name__ == '__main__':
    main()
