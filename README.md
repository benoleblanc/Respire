# Respire

Application de **cohérence cardiaque** (respiration rythmée) accompagnée de musique.

L'utilisateur choisit un **rythme de respiration** et une **ambiance** ; l'app joue la pièce
musicale préparée qui correspond, pendant que l'animation guide l'inspiration et l'expiration.

## Les pièces musicales (5 minutes chacune)

| Rythme (inspiration-expiration) | Cycle | Majeur | Mineur |
|---|---|---|---|
| 6-6 | 12 s (25 cycles) | `respire_6-6_majeur` | `respire_6-6_mineur` |
| 5-5 | 10 s (30 cycles) | `respire_5-5_majeur` | `respire_5-5_mineur` |
| 4-6 | 10 s (30 cycles) | `respire_4-6_majeur` | `respire_4-6_mineur` |

Chaque pièce existe en **MP3** (pour l'app) et en **MIDI** (pour modifier le son dans un logiciel
comme BandLab ou MuseScore). Le fichier `musique/pieces.json` décrit toutes les pièces
(rythme, durée, nombre de cycles, noms de fichiers) pour que l'app les charge automatiquement.

### Comment la musique guide la respiration

- **Début de l'inspiration** : accord plaqué, clair et plus haut.
- **Pendant l'inspiration** : 4 notes de piano qui montent par degrés, de plus en plus fortes.
- **Début de l'expiration** : accord plaqué, plus grave et plus doux.
- **Pendant l'expiration** : les 4 mêmes notes qui redescendent, de plus en plus douces.
- Une nappe très subtile gonfle et se retire avec la respiration.
- Fondu de fermeture sur les 16 dernières secondes.

Tonalités : **do majeur** (do, sol, la mineur, fa) et **do mineur** (do mineur, la bémol, mi bémol, si bémol).

Le début de chaque cycle tombe exactement sur un multiple de la durée du cycle
(0 s, 12 s, 24 s... pour le 6-6), ce qui permet à l'app de synchroniser l'animation
avec la musique en partant du début du fichier audio.

## Régénérer les pièces

```bash
pip install numpy scipy midiutil
# ffmpeg doit être installé (pour la conversion en MP3)
python3 outils/generer_pieces.py musique          # MP3 + MIDI + pieces.json
python3 outils/generer_pieces.py musique --wav    # garde aussi les WAV (≈ 50 Mo chacun)
```

Les sons sont synthétisés par code (piano et nappe), donc doux et réguliers, mais moins
« vrais » qu'un enregistrement. Les fichiers MIDI permettent de les refaire avec de meilleurs instruments.
