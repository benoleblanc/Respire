# Respire

Application de **cohérence cardiaque** (respiration rythmée) accompagnée de musique.

## L'application

Une application web (HTML, CSS, JavaScript, sans dépendance) à la racine du dépôt :

- `index.html`, `style.css`, `app.js` : l'accueil (rythme, ambiance, image), la séance plein écran et l'écran de fin.
- Trois images au choix selon l'humeur du jour : **colline**, **lac**, **soleil**.
- Séance de 5 minutes, avec pause, arrêt et temps restant. L'écran reste allumé pendant la séance quand le navigateur le permet.
- Les derniers choix de l'utilisateur sont mémorisés sur son appareil.

Pour l'essayer en local : `python3 -m http.server`, puis ouvrir `http://localhost:8000`.

**Synchronisation musique et image :** l'image n'a pas sa propre horloge, elle lit la position de la
musique (`audio.currentTime`) environ 60 fois par seconde et en déduit la phase
(`temps modulo durée du cycle`, inspiration si le reste est inférieur à la durée d'inspiration).
Elle ne peut donc pas dériver par rapport à la musique, qui est composée avec les accords
exactement au début de chaque inspiration et de chaque expiration.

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
