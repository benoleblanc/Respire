"""Générateur de la musique de l'app Respire.

Pour chaque style x rythme x ambiance, on produit un fichier MP3 « planche » qui contient 5 morceaux
de un cycle chacun : les 4 accords de la progression + la fin (retour à la tonique). L'app enchaîne
ces morceaux pour durer 3, 5 ou 10 minutes. Chaque morceau est rendu seul, avec une courte
pré-entrée (PRE) et une queue de résonance (TAIL) : en les additionnant avec un décalage d'un cycle,
on obtient exactement le même son que si toute la pièce avait été rendue d'un seul bloc.

Produit aussi un MIDI de 5 minutes par pièce (pour modifier le son dans un logiciel) et catalogue.js.

Usage :  python generer_musique.py <dossier_racine_du_depot> [--styles resonance,sentier] [--un]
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
RYTHMES = [(5, 5), (6, 6), (4, 6)]   # l'ordre est celui de l'accueil, après le soupir cyclique (qui vient en premier)
# Soupir cyclique (inspiré de Balban et al., 2023) : une inspiration, puis « encore » (une seconde petite
# inspiration pour remplir un peu plus les poumons), puis une longue expiration. Les durées en secondes ne
# sont pas dans l'étude : ce sont celles de Respire (expiration = deux fois les deux inspirations réunies).
SOUPIR = (3, 1, 8)   # (inspiration, « encore », expiration) : un cycle de 12 s
AMBIANCES = ['majeur']   # seule l'ambiance majeure est conservée (les fichiers gardent « _majeur » dans leur nom)
DUREES = [3, 5, 10]

# L'ordre de cette liste est celui de l'accueil (l'ordre de préférence de Benoit).
STYLES = [
    dict(id='resonance', nom='Résonance', instrument='Cloches douces',
         desc="Une note claire à chaque inspiration, une note plus grave à chaque expiration, qui s'éteignent lentement."),
    dict(id='voix', nom='Voix', instrument='Voix', fondu=False,   # fondu=False : pas de fondu d'entrée ni de sortie dans l'app
         desc="Une voix douce qui dit « Inspire » au début de chaque inspiration et « Expire » au début de chaque expiration."),
    dict(id='sentier', nom='Sentier', instrument='Piano',
         desc="Des accords posés au début de chaque souffle et une mélodie lente, pas à pas."),
    dict(id='eclosion', nom='Éclosion', instrument='Sons tenus',
         desc="Les notes d'un accord s'ajoutent une à une à l'inspiration, puis se retirent à l'expiration."),
]
STYLE_IDS = [s['id'] for s in STYLES]
# Numéro fixe par style pour le hasard (graine) : retirer ou ajouter un style ne change pas le son des autres.
# (Styles retirés : ruisseau=0, veillee=1, brume=4, souffle=5. Ne pas réutiliser ces numéros.)
NUM_STYLE = dict(sentier=2, eclosion=3, resonance=6, voix=7)   # (resonance s'appelait « gongs »)

# Do majeur : C - G - Am - F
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
}

# volume moyen visé (RMS) selon le style
CIBLE_RMS = dict(sentier=0.11, eclosion=0.09, resonance=0.08, voix=0.03)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def niveau_arr(x, insp, exp, insp2=0.0):
    """Niveau de respiration (0 = bas, 1 = haut). Avec insp2 > 0 (soupir cyclique), la montée se fait en
    deux temps : la grande inspiration (jusqu'à 82 %), puis la petite (jusqu'à 100 %)."""
    if not insp2:
        return np.where(x < insp, 0.5 * (1 - np.cos(np.pi * x / insp)),
                        0.5 * (1 + np.cos(np.pi * (x - insp) / exp)))
    a = 0.82
    grande = a * 0.5 * (1 - np.cos(np.pi * np.clip(x / insp, 0, 1)))
    petite = a + (1 - a) * 0.5 * (1 - np.cos(np.pi * np.clip((x - insp) / insp2, 0, 1)))
    descente = 0.5 * (1 + np.cos(np.pi * (x - insp - insp2) / exp))
    return np.where(x < insp, grande, np.where(x < insp + insp2, petite, descente))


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


def gong(rng, midi, vel, length):
    """Gong doux, accordé : plusieurs sons partiels qui ne sont pas des multiples exacts de la note
    (c'est ce qui donne le timbre métallique), qui s'éteignent à des vitesses différentes.
    Le coup de maillet est amorti (attaque d'environ 30 ms) pour rester doux."""
    f0 = mtof(midi)
    t = np.arange(int(SR * length)) / SR
    # (rapport avec la note, force, durée d'extinction en secondes)
    partiels = [(1.0, 1.00, 4.6), (1.504, 0.62, 3.6), (2.0, 0.50, 3.0), (2.51, 0.34, 2.1),
                (3.02, 0.20, 1.5), (4.07, 0.11, 1.0)]
    out = np.zeros_like(t)
    for rapport, a, tau in partiels:
        fn = f0 * rapport
        if fn > 6000:
            continue
        dec = np.exp(-t / tau)
        # deux sons très légèrement désaccordés : ils « battent » lentement, comme le frémissement d'un gong
        for det in (-0.45, 0.45):
            out += 0.5 * a * dec * np.sin(2 * np.pi * (fn + det * rapport) * t + rng.uniform(0, 6.28))
    # le coup de maillet : un petit « boum » grave et très bref
    boum = rng.standard_normal(len(t)) * np.exp(-t / 0.05)
    out += 0.10 * sosfilt(butter(2, 700, 'low', fs=SR, output='sos'), boum)
    out *= np.minimum(1, t / 0.03) ** 1.5 * np.minimum(1, np.maximum(0, length - t) / 0.8)
    return out / 3.2 * vel


# Voix : des enregistrements (sources_voix/inspire.mp3, expire.mp3 et, pour le soupir cyclique, encore.mp3),
# pas de synthèse, pas de réverbération. Pour chacun on garde le délai avant que la parole commence, afin que
# le DÉBUT DU MOT (et non le début du fichier) tombe exactement sur le temps fort.
VOIX = {}   # nom -> (signal, délai en secondes avant le début de la parole)


def charger_voix(racine):
    if VOIX:
        return
    force = {}
    for nom in ('inspire', 'expire', 'encore'):
        chemin = os.path.join(racine, 'sources_voix', nom + '.mp3')
        if nom == 'encore' and not os.path.exists(chemin):
            continue   # sans encore.mp3, seule la voix du soupir cyclique est impossible
        brut = subprocess.run(['ffmpeg', '-v', 'error', '-i', chemin, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                              capture_output=True, check=True).stdout
        x = np.frombuffer(brut, '<f4').astype(float)
        hop = int(0.01 * SR)
        n = len(x) // hop
        env = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
        parole = np.where(env > 0.1 * env.max())[0]   # parole = tout ce qui dépasse 10 % du maximum
        VOIX[nom] = (x, int(parole[0]) * 0.01)
        force[nom] = float(np.sqrt((x[parole[0] * hop:(parole[-1] + 1) * hop] ** 2).mean()))
    if 'encore' in VOIX:   # « encore » est ramené au volume de « inspire » : le repère ne doit pas dominer
        VOIX['encore'] = (VOIX['encore'][0] * force['inspire'] / force['encore'], VOIX['encore'][1])


def voix(rng, midi, vel, length):
    """midi = 0 : « Inspire », 1 : « Expire », 2 : « Encore » (la hauteur n'a pas de sens ici)."""
    return VOIX[('inspire', 'expire', 'encore')[midi]][0] * vel


SYNTH = dict(piano=lambda r, m, v, l, rel: piano(r, m, v, l),
             voix=lambda r, m, v, l, rel: voix(r, m, v, l),
             tone=lambda r, m, v, l, rel: ton(r, m, v, l, rel),
             gong=lambda r, m, v, l, rel: gong(r, m, v, l))


# ---------------------------------------------------------------- écriture musicale
# Règle de base : les TEMPS FORTS sont le début de l'inspiration et le début de l'expiration.
# Un accord franc y est frappé (plus haut et plus clair à l'inspiration, plus grave à l'expiration),
# il résonne pendant sa phase puis s'éteint juste avant le temps fort suivant. Tout le reste
# (arpèges, mélodie, nappe) reste nettement plus doux que ces accords.
V_INSP = 0.70   # force de l'accord au début de l'inspiration
V_EXP = 0.78    # début de l'expiration : plus grave, donc frappé plus fort pour s'entendre aussi bien
V_GONG_INSP = 0.70   # gong aigu de l'inspiration
V_GONG_EXP = 0.85    # gong grave de l'expiration (plus fort : le grave s'entend moins)
V_ENCORE = 0.70      # soupir cyclique : notes de piano qui marquent « encore » (Sentier, Éclosion)
V_GONG_ENCORE = 0.60 # soupir cyclique : petit gong aigu qui marque « encore » (Résonance)


def temps_forts(ev, d, insp, exp, final, instr, v_insp, v_exp, insp2=0.0):
    r, iv = d['racine'], d['iv']
    haut = [r, r + 12, r + 12 + iv[1], r + 12 + iv[2], r + 24]
    grave = r - 12 if r - 12 >= 32 else r
    bas = sorted({grave, r, r + iv[1], r + iv[2]})
    for k, m in enumerate(haut):
        ev.append(dict(i=instr, m=m, t=0.0, len=insp + insp2 + 0.5, v=v_insp, pan=0.0))
    for k, m in enumerate(bas):
        longueur = 9.0 if final else exp + 0.5
        ev.append(dict(i=instr, m=m, t=float(insp + insp2), len=longueur, v=v_exp, pan=0.0))


def construire(style, d, gamme_pcs, insp, exp, final, insp2=0.0):
    """Événements d'un cycle : (liste d'événements, spécification de la nappe).
    insp2 > 0 : soupir cyclique. Un troisième repère marque alors « encore » (la seconde petite inspiration),
    entre le début de l'inspiration (t = 0) et le début de l'expiration (t = insp + insp2)."""
    r, iv = d['racine'], d['iv']
    t_exp = insp + insp2   # début de l'expiration
    ev = []
    pad_notes = [r + 12, r + 12 + iv[2], r + 24 + iv[1]]
    pad = dict(kind='pad', notes=pad_notes, gain=0.012, floor=0.08)

    if style == 'sentier':
        temps_forts(ev, d, insp, exp, final, 'piano', V_INSP, V_EXP, insp2)
        gamme = [m for m in range(36, 90) if m % 12 in gamme_pcs]
        i0 = gamme.index(d['depart'])
        seq = [gamme[i0 + k] for k in range(4)]
        for k in range(1, 4):      # mélodie qui monte, par degrés
            ev.append(dict(i='piano', m=seq[k], t=k * insp / 4.0, len=3.5, v=0.26 + 0.02 * k, pan=-0.2 + 0.1 * k))
        for k in range(1, 4):      # mélodie qui redescend, par degrés
            ev.append(dict(i='piano', m=seq[3 - k], t=t_exp + k * exp / 4.0, len=3.5, v=0.30 - 0.03 * k, pan=0.2 - 0.1 * k))
        if insp2:                  # « encore » : les notes hautes de l'accord, frappées de nouveau, brièvement
            for k, m in enumerate((r + 12 + iv[2], r + 24, r + 24 + iv[2])):
                ev.append(dict(i='piano', m=m, t=float(insp), len=insp2 + 0.3, v=V_ENCORE, pan=0.1 - 0.1 * k))
        pad['gain'] = 0.012

    elif style == 'eclosion':
        temps_forts(ev, d, insp, exp, final, 'piano', 0.62, 0.95 if insp2 else 0.82, insp2)   # soupir : expiration plus franche
        voix = [r, r + 12, r + 12 + iv[1], r + 12 + iv[2], r + 24]
        for k, m in enumerate(voix):
            if insp2:   # les quatre premières notes entrent pendant l'inspiration, la dernière à « encore »
                entree = k * insp / 4.0 if k < 4 else float(insp)
            else:
                entree = k * insp / 5.0
            sortie = t_exp + (4 - k) * exp / 5.0
            rel = 3.0 if (final and k == 0) else 1.2
            ev.append(dict(i='tone', m=m, t=entree, len=(sortie - entree) + rel, rel=rel, v=0.22 + 0.015 * k, pan=-0.25 + 0.12 * k))
        if insp2:                  # « encore » : quelques notes de piano pour qu'on l'entende nettement
            for k, m in enumerate((r + 12 + iv[2], r + 24, r + 24 + iv[2])):
                ev.append(dict(i='piano', m=m, t=float(insp), len=insp2 + 0.3, v=V_ENCORE, pan=0.1 - 0.1 * k))
        pad['gain'] = 0.008; pad['floor'] = 0.05

    elif style == 'resonance':
        # Notes de gong doux, accordées sur l'accord du moment : une note plus aiguë à chaque début
        # d'inspiration, une note plus grave (une octave plus bas) à chaque début d'expiration.
        # Soupir cyclique : une petite note encore plus aiguë et plus douce marque « encore ».
        ev.append(dict(i='gong', m=r + 12, t=0.0, len=insp + insp2 + 7.0, v=V_GONG_INSP, pan=-0.12))
        if insp2:
            ev.append(dict(i='gong', m=r + 19, t=float(insp), len=insp2 + 3.0, v=V_GONG_ENCORE, pan=0.0))
        ev.append(dict(i='gong', m=r, t=float(t_exp), len=(12.0 if final else exp + 7.0),
                       v=V_GONG_EXP + (0.10 if insp2 else 0.0), pan=0.12))   # soupir : expiration plus franche
        pad['gain'] = 0.0   # pas de fond sonore : seulement les gongs

    elif style == 'voix':
        # La voix seule, sans fond sonore. Les clips sont posés un peu avant le temps fort (de la durée
        # du silence au début de l'enregistrement) pour que le mot commence pile sur le temps fort.
        ev.append(dict(i='voix', m=0, t=-VOIX['inspire'][1], len=2.0, v=1.0, pan=0.0))
        if insp2:
            ev.append(dict(i='voix', m=2, t=insp - VOIX['encore'][1], len=2.0, v=1.0, pan=0.0))
        ev.append(dict(i='voix', m=1, t=t_exp - VOIX['expire'][1], len=2.0, v=1.0, pan=0.0))
        pad['gain'] = 0.0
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


def signal_nappe(rng, pad, cyc, insp, exp, n, insp2=0.0):
    ext = PRE
    t = np.arange(int(SR * (cyc + 2 * ext))) / SR
    tl = t - ext
    x = np.clip(tl, 0, cyc)
    lv = niveau_arr(x, insp, exp, insp2)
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


def rendre_morceau(style, d, gamme_pcs, insp, exp, final, seed, insp2=0.0):
    cyc = insp + insp2 + exp
    n = int(round((PRE + cyc + TAIL) * SR))
    L = np.zeros(n)
    R = np.zeros(n)
    rng = np.random.default_rng(seed)
    ev, pad = construire(style, d, gamme_pcs, insp, exp, final, insp2)

    def poser(sig, t, pan):
        i = int(round((PRE + t) * SR))
        seg = sig[: n - i]
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        L[i:i + len(seg)] += seg * gl
        R[i:i + len(seg)] += seg * gr

    for e in ev:
        longueur = min(e['len'], cyc + TAIL - 1.0 - e['t'])
        poser(SYNTH[e['i']](rng, e['m'], e['v'], longueur, e.get('rel', 1.4)), e['t'], e['pan'])
    nappe = signal_nappe(rng, pad, cyc, insp, exp, n, insp2)
    L[: len(nappe)] += nappe
    R[: len(nappe)] += nappe
    if style != 'voix':   # réverbération pour les musiques ; la voix reste sèche (sans réverbération)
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
    style, insp, exp, amb, racine, rapide = args[:6]
    insp2 = args[6] if len(args) > 6 else 0.0   # > 0 : soupir cyclique
    if style == 'voix':
        charger_voix(racine)
        if insp2 and 'encore' not in VOIX:
            raise SystemExit("Il manque sources_voix/encore.mp3 pour la voix du soupir cyclique.")
    H = HARMONIE[amb]
    cyc = insp + insp2 + exp
    sid = NUM_STYLE[style]
    base_seed = 100 * sid + 10 * insp + exp + int(insp2 * 1000)
    ordre = list(H['accords']) + [H['tonique']]
    morceaux = []
    for k, nom in enumerate(ordre):
        final = k == 4
        morceaux.append(rendre_morceau(style, H['defs'][nom], H['gamme'], insp, exp, final, base_seed * 10 + k, insp2))
    gain, rms, crete = normaliser(morceaux, cyc, CIBLE_RMS[style])
    n = len(morceaux[0][0])
    ecart = np.zeros(int(GAP * SR))
    L = np.concatenate([np.concatenate([m[0] * gain, ecart]) for m in morceaux])
    R = np.concatenate([np.concatenate([m[1] * gain, ecart]) for m in morceaux])
    nom = f'{style}_soupir_{amb}' if insp2 else f'{style}_{insp}-{exp}_{amb}'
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
    if style != 'voix':   # pas de MIDI pour la voix : ce sont des enregistrements, pas des notes
        ecrire_midi(style, insp, exp, amb, os.path.join(racine, 'midi', nom + '.mid'), insp2)
    return nom, round(rms, 3), round(crete, 2), round(gain, 2)


def ecrire_midi(style, insp, exp, amb, chemin, insp2=0.0):
    H = HARMONIE[amb]
    cyc = insp + insp2 + exp
    ncyc = int(round(300 / cyc))
    prog = progression(H['accords'], H['tonique'], ncyc)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    m = MIDIFile(2, deinterleave=False)
    m.addTempo(0, 0, 60); m.addTempo(1, 0, 60)   # 60 BPM : 1 temps = 1 seconde
    prog0 = {'eclosion': 89, 'resonance': 14}.get(style, 0)   # 14 = cloches tubulaires (pas de gong en MIDI standard)
    m.addProgramChange(0, 0, 0, prog0)
    m.addProgramChange(1, 1, 0, 89)
    for ci, nom in enumerate(prog):
        ev, pad = construire(style, H['defs'][nom], H['gamme'], insp, exp, ci == ncyc - 1, insp2)
        for e in ev:
            m.addNote(0, 0, e['m'], ci * cyc + e['t'], min(e['len'], 6.5), int(e['v'] * 127))
        if pad['gain'] > 0:
            for k, p in enumerate(pad['notes'][:2]):
                m.addNote(1, 1, p, ci * cyc, cyc, 40 - 4 * k)
    with open(chemin, 'wb') as f:
        m.writeFile(f)


def ecrire_catalogue(racine):
    cat = dict(
        pre=PRE, tail=TAIL, gap=GAP, durees=DUREES,
        rythmes=[dict(id='soupir', nom='Soupir cyclique', insp=SOUPIR[0], insp2=SOUPIR[1], exp=SOUPIR[2])]
                + [dict(id=f'{a}-{b}', insp=a, exp=b) for a, b in RYTHMES],
        styles=[dict(id=s['id'], nom=s['nom'], instrument=s['instrument'], desc=s['desc'], fondu=s.get('fondu', True))
                for s in STYLES])
    with open(os.path.join(racine, 'catalogue.js'), 'w', encoding='utf-8') as f:
        f.write('// Généré par outils/generer_musique.py : ne pas modifier à la main.\n')
        f.write('window.CATALOGUE = ' + json.dumps(cat, ensure_ascii=False, indent=2) + ';\n')


def main():
    racine = sys.argv[1]
    os.makedirs(racine, exist_ok=True)
    ecrire_catalogue(racine)
    travaux = [(s, a, b, amb, racine, False) for s in STYLE_IDS for a, b in RYTHMES for amb in AMBIANCES]
    travaux += [(s, SOUPIR[0], SOUPIR[2], amb, racine, False, SOUPIR[1]) for s in STYLE_IDS for amb in AMBIANCES]
    if '--styles' in sys.argv:   # ex. : --styles resonance  (ne régénère que ces styles, les autres fichiers restent intacts)
        voulus = sys.argv[sys.argv.index('--styles') + 1].split(',')
        travaux = [t for t in travaux if t[0] in voulus]
    if '--un' in sys.argv:
        travaux = travaux[:1]
    with mp.Pool(min(os.cpu_count() or 1, 4)) as pool:
        for res in pool.imap_unordered(produire, travaux):
            print('ok', *res, flush=True)


if __name__ == '__main__':
    main()
