<p align="center"><img src="docs/img/banner.jpg" alt="M-VAVE-FM1-EOS : le M-VAVE FM-1 en contrôleur MIDI pour ETC Eos" width="100%"></p>

**Français** · [English](README.md)

# M-VAVE-FM1-EOS : le M-VAVE FM-1 en surface de contrôle pour ETC Eos

Le FM-1 devient un clavier de commande pour les consoles Eos (Eos, Ion, Element, Nomad). Ses 27 touches, 14 boutons et 7 encodeurs se règlent depuis une page web, page par page, en français, anglais, espagnol ou allemand. Son écran affiche la ligne de commande de la console, le nom et la valeur des roues, le canal actif et le cue en cours.

```
FM-1 (firmware M-VAVE-FM1-EOS) ──USB-MIDI──▶ PC : mvave_fm1_eos ──OSC/UDP──▶ Eos
        ▲   écran + LED                 │  page web http://localhost:8080   │
        └──────────────── canal 16 ◀────┘◀──────── retours OSC ◀──────────┘
```

| Démarrage | Écran en marche | Page de réglage |
| --- | --- | --- |
| ![](docs/img/demarrage.gif) | ![](docs/img/ecran-clavier.png) | ![](docs/img/page-web.png) |

Le firmware ne connaît pas Eos : il envoie l'état du panneau en MIDI et affiche ce qu'on lui envoie. Tout le reste se fait sur le PC, donc changer une commande ne demande jamais de reflasher.

## Installer sans compiler

1. Dans **[Releases](../../releases)**, téléchargez le firmware dans votre langue et le code source (*Source code, zip*) :

   | Fichier | Langue du FM-1 |
   |---|---|
   | `mvave-fm1-eos-X.Y-fr.fwsc` | Français |
   | `mvave-fm1-eos-X.Y-en.fwsc` | Anglais |

   La langue est celle des écrans de démarrage et d'attente. Dès que le pont tourne, l'écran suit la langue choisie dans la page de réglages (français, anglais, espagnol ou allemand), quel que soit le fichier installé.
2. Dézippez le code source. Créez un dossier `build` à sa racine et mettez-y le firmware (inutile de le renommer). S'il y a plusieurs fichiers `.fwsc`, l'installateur demande lequel.
3. Branchez le FM-1 et lancez **`install_firmware_windows.bat`** (étape 2 ci-dessous).
4. Lancez le pont : **`bridge/start_windows.bat`** (étape 3).

## 1. Compiler le firmware

Le compilateur JieLi et le SDK AC79 tournent sous Linux. Le plus simple est de laisser GitHub compiler :

1. Créez un dépôt GitHub (privé ou public) et envoyez-y ce dossier, y compris `.github/`.
2. Onglet **Actions** › **build** › **Run workflow**. Au bout de 2 à 3 minutes, `mvave-fm1-eos-fr.fwsc` et `mvave-fm1-eos-en.fwsc` se trouvent dans les *Artifacts* du run.
3. Pour une version numérotée, créez une *Release* avec un tag `vX.Y` (par exemple `v0.2`). La compilation y attache `mvave-fm1-eos-X.Y-fr.fwsc`, `mvave-fm1-eos-X.Y-en.fwsc` et `SHA256SUMS`, et le FM-1 affiche `vX.Y FR` ou `vX.Y EN` au démarrage.

### Compiler chez soi

Le compilateur JieLi n'existe que pour Linux 64 bits.

- **Windows** : avec WSL (un Ubuntu intégré à Windows, gratuit).
  1. Une seule fois : ouvrez PowerShell **en administrateur**, tapez `wsl --install -d Ubuntu`, redémarrez, puis ouvrez « Ubuntu » une fois pour choisir un nom et un mot de passe.
  2. Double-cliquez sur **`build_windows.bat`**.

  Au premier lancement, le script installe les outils, puis télécharge le compilateur JieLi et le SDK AC79 (quelques minutes). Ensuite, une compilation prend quelques secondes. Le résultat est `build\mvave-fm1-eos-fr.fwsc` et `build\mvave-fm1-eos-en.fwsc`. `build_windows.bat --lang fr` n'en compile qu'un.
- **Linux (x86-64)** : `sh build_linux_wsl.sh`. Le script fait la même chose (Debian/Ubuntu, `apt`).
- **macOS** : il faut Docker en marche, puis les commandes ci-dessous.

```sh
pip3 install Pillow mido python-rtmidi
tools/get_toolchain.sh
git clone --depth 1 --branch AC79NN_SDK_V1.2.1_2023-12-13 https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK.git ~/fw-AC79_AIoT_SDK
./build.sh --lang fr                         # -> build/mvave-fm1-eos-fr.fwsc (en, es, de aussi)
tests/run_host.sh tests/scripts/fm1eos.txt   # l'écran simulé sur le PC, sans FM-1 -> build/host/*.png
```

## 2. Installer le firmware sur le FM-1

Sous Windows : **fermez l'appli**, branchez le FM-1 et double-cliquez sur **`install_firmware_windows.bat`**. Le script installe Python et le MIDI s'il le faut, affiche la version actuelle, demande confirmation, installe le firmware, puis vérifie la nouvelle identité (`FM-1_95x`).

En ligne de commande (macOS, Linux) :

```sh
python3 tools/fm1_install.py build/mvave-fm1-eos-fr.fwsc   # demande confirmation, écrit, redémarre
python3 tools/fm1_install.py --info                     # ce qui tourne sur le FM-1 branché
```

Pour revenir au firmware d'origine M-VAVE V15, utilisez le [FM-1 Firmware Hub](https://thefirmwarehub.com) ou le Workbench M-VAVE.

En cas de problème, éteignez le FM-1 puis rallumez-le **en maintenant OCT-** : il démarre en mode récupération USB et accepte un autre firmware. Si M-VAVE-FM1-EOS plante deux fois au démarrage, le FM-1 passe tout seul dans ce mode.

L'installation d'un firmware non officiel se fait à vos risques. Sauvegardez d'abord ce qui compte sur le FM-1 (projets, samples).

## 3. Lancer le pont sur le PC

- **Windows** : double-cliquez sur `bridge/start_windows.bat`.
- **macOS / Linux** : lancez `bridge/start_mac_linux.sh`.

Il faut Python 3.10 à 3.13. Le premier lancement installe `mido` et `python-rtmidi` dans un dossier `.venv` local. La page de réglage s'ouvre ensuite sur http://localhost:8080.

Le pont trouve le FM-1 tout seul (il apparaît sous le nom « Felucca » en USB) et le reprend s'il est débranché puis rebranché. Avec `--no-midi`, il fonctionne sans FM-1 : les boutons « Appui » et « +1 » de la page web envoient alors les commandes à la console.

**Langue** : la case en haut à gauche de la page choisit le français, l'anglais, l'espagnol ou l'allemand.
- Elle traduit toute la page, et le pont transmet la langue au FM-1 pour les textes de son écran.
- Avant que le PC soit là, l'écran d'attente fait défiler les quatre langues.
- La langue est retenue dans `config.json`. Au premier lancement, la page prend celle du navigateur.
- Pour avoir les noms de pages d'usine dans la langue choisie : **Activité et sauvegarde › Réglages d'usine**.

## 4. Régler Eos

Dans **Setup › System › Show Control › OSC** :

| Réglage Eos | Valeur |
| --- | --- |
| OSC RX | activé, port **8000** (champ « Port OSC RX d'Eos » de la page) |
| OSC TX | activé, port **8001** (champ « Port d'écoute ») |
| OSC TX IP Address | **l'IP du PC** qui fait tourner le pont |

Dans la page web, indiquez l'IP de la console (par défaut 10.101.100.101, l'adresse d'usine ETC) et l'utilisateur. Avec l'utilisateur **1**, le FM-1 partage la ligne de commande de la console, comme un second clavier. Avec un autre numéro (2 à 99), il a sa propre ligne de commande. Attention : le Go du master playback dépend de l'utilisateur.

Le PC et la console doivent être sur le même réseau, par exemple avec un câble direct et une IP fixe en 10.101.x.x sur le PC. Si les retours n'arrivent pas, vérifiez l'IP TX, et qu'aucun VPN ou pare-feu ne bloque le port UDP d'écoute.

## 5. La page de réglage

- **Pages** : chaque page a son jeu de 27 touches. OCT- et OCT+ changent de page (réglage par défaut).
- **Boutons et encodeurs** : ils sont communs à toutes les pages. Cochez « différent sur cette page » pour en changer un sur une seule page.
- **Apprendre** : cliquez sur ce bouton, touchez une commande du FM-1, et elle se sélectionne dans la page.
- **Types de touche** : touche Eos (`/eos/key/…`, appui et relâchement), ligne de commande (`# = Enter`), macro, cue, sub en bump, OSC libre, changement de page.
- **Types d'encodeur** : roue active Eos (nom et valeur affichés depuis la console), paramètre (`intens`, `pan`…), paire de touches (Next/Last…), décalage des roues par 4, page, OSC libre.
- **MASTER** : rien par défaut. Il peut piloter un fader Eos ou une adresse OSC entre deux valeurs.
- **Thèmes** : Nuit, Plan de feu, Gaffer, Riso, 8 bits.

Les réglages sont dans `bridge/config.json`, qu'on peut exporter, importer ou remettre à zéro depuis la page.

### Réglages d'usine

| | |
| --- | --- |
| Page 1 « Clavier » | Touches blanches : 1 à 9, 0, `.`, Thru, At, Full, Out, Enter. Touches noires : Chan, Group, +, −, Clear, Cue, Sub, Record, Update, Last, Next |
| Page 2 « Macros » | Macros 1 à 27 |
| Page 3 « Cues » | Liste 1, cues 1 à 27 |
| Page 4 « Subs » | Subs 1 à 27 en bump |
| Boutons | OCT- / OCT+ : page précédente / suivante · PLAY : Go · REC : Stop/Back · HOME : Live · GLO : Blind · SAVE : Record · EDIT : Update · FX : Highlight · SEL : Select Last · ENV : Sneak · LFO : Home · ARP : Last · SEQ : Next |
| Encodeurs | KNOB1-4 : roues actives 1-4 · SELECT : canal suivant / précédent · ALGORITHM : roues 5-8, 9-12… · PRESETS : intensité |

## L'écran du FM-1

- **Au démarrage** : une fente de lumière s'ouvre sur le logo, puis la version s'affiche (1,6 s). Une touche passe l'animation.
- **Sans PC** : un écran d'attente animé, une lyre qui balaie la scène.
- **En marche** :
  - le bandeau de la page, à sa couleur, avec un voyant vert ou rouge pour la console ;
  - 4 tuiles de roues colorées selon le type de paramètre envoyé par Eos (ambre pour l'intensité, rose pour la couleur, bleu pour le focus, lilas pour l'image, vert pour la forme, cyan pour l'obturateur), avec une barre de niveau pour l'intensité et les couleurs 0-100 ;
  - la ligne de commande dans un cadre, avec un curseur qui clignote ;
  - la dernière action, qui s'allume à sa couleur puis s'éteint en douceur (Go en vert, Stop/Back et Record en rouge) ;
  - en bas, la barre de progression du fondu de cue en cours.

### Votre propre animation de démarrage

Remplacez `assets/splash.gif` par votre animation : un GIF animé, une image (`assets/splash.png`) ou une courte vidéo (`assets/splash.mp4`, sur GitHub ou avec ffmpeg installé). La compilation, sur GitHub ou avec `build_windows.bat`, la convertit toute seule avec `tools/make_splash.py`.

- L'image est recadrée au carré, au centre, en 240 x 240.
- La taille est limitée à 400 Ko de flash. Pour une vraie vidéo, utilisez `--scale 2` (stockée en 120 x 120, quatre fois moins de place) et `--dither`.
- Pour vérifier avant de compiler : `python3 tools/make_splash.py MON.gif --preview apercu.gif`.
- `python3 tools/make_splash.py --none` supprime l'animation.
- `tools/gen_default_splash.py` redessine celle d'origine à partir de `assets/logo-mvave.png` et `assets/logo-eos.png`.

Les logos M-VAVE et Eos de l'animation sont des marques de leurs propriétaires. Si vous redistribuez le firmware, remplacez-les par votre propre animation.

## Dépannage : le FM-1 est reconnu mais rien ne bouge

`bridge/test_midi_windows.bat`, lancé avec l'appli fermée, affiche tout le MIDI que le FM-1 envoie, indépendamment de l'appli.

Regardez la pastille du FM-1 en haut de la page :

- **« FM-1 · firmware M-VAVE-FM1-EOS »** (vert) : tout est normal.
- **« FM-1 · FM-1_015 (d'origine) »** (orange) : le FM-1 tourne encore avec son firmware de synthé. La version lue est aussi dans le cadre « FM-1 (MIDI) », avec le bouton Relire. Le pont l'ouvre quand même, puisque son nom USB contient « FM-1 », mais ses messages ne sont pas ceux du protocole.

Avec le firmware d'origine, **les 27 touches marchent directement** : elles envoient les notes F3 (53) à G5 (79), que l'appli reconnaît. Il faut l'octave et la transposition à 0 (appuyez sur OCT- et OCT+ ensemble). Les potards et les boutons n'envoient rien. Pour aller plus loin, deux possibilités :

1. Installer `mvave-fm1-eos-fr.fwsc` ou `-en.fwsc` (étapes 1 et 2). C'est la seule façon d'avoir l'écran et les LED.
2. Lier ses messages à la main : cliquez sur une commande du dessin, puis sur **Lier un message MIDI**, et bougez la commande sur le FM-1.

   Le cadre **MIDI reçu du FM-1** montre tout ce qu'il envoie. Pour un encodeur, choisissez le mode qui correspond à ce qu'il envoie : absolu (0-127), relatif (64 ± n) ou relatif (1 / 127). Les liaisons sont enregistrées dans `config.json` (`midi_map`) et marchent avec n'importe quel contrôleur MIDI.

Tant que le firmware M-VAVE-FM1-EOS n'est pas reconnu, le pont n'envoie au FM-1 ni écran ni LED. Le synthé ne joue donc jamais de notes parasites.

## Protocole (pour aller plus loin)

**FM-1 → PC (canal 1)**

- Touches : Note On/Off `36 + k`, de F3 (k = 0) à G5 (k = 26).
- Boutons : CC `20 + id`, 127 à l'appui, 0 au relâchement.
- Encodeurs : CC `40 + id`, relatif (64 ± crans).
- MASTER : CC 7, de 0 à 127.
- Message de démarrage : CC 127 sur le canal 16.

**PC → FM-1 (canal 16)**

- Texte d'une zone de l'écran :
  1. CC 1 = numéro de zone ;
  2. CC 2 = couleur (0 à 15) ;
  3. Poly Aftertouch `position, caractère ASCII` pour chaque caractère ;
  4. CC 3 = longueur, ce qui affiche le texte.
- CC 4 efface l'écran, CC 5 demande le message de démarrage, CC 6 signale que le PC est là (sans nouvelles pendant 4 s, l'écran l'indique en rouge).
- Barres : CC 10 à 13 pour les barres des roues 1 à 4, CC 14 pour le fondu de cue. Valeur de 0 à 100, ou 127 pour masquer la barre.
- Langue : CC 15, de 0 à 3 (français, anglais, espagnol, allemand), pour les textes propres au firmware. L'anglais par défaut.
- LED : Note On `n, v`, où `n` va de 0 à 26 pour les touches et de 64 à 77 pour les boutons. `v` vaut 0 (éteinte), 1 à 63 (faible) ou 64 et plus (allumée).

Les 15 zones de texte et leurs panneaux sont décrits en tête de [firmware/src/fm1eos.c](firmware/src/fm1eos.c). N'importe quel logiciel qui parle MIDI (Companion, Max, TouchDesigner…) peut donc piloter l'écran du FM-1 sans passer par le pont.

## Licence et crédits

GPL-3.0-only. Le firmware repose sur la plateforme de [Dinghy](https://github.com/zvenson/dinghy) (zvenson), qui reprend celle de [Felucca](https://github.com/hugelton/Felucca) (Leo Kuroshita, Hügelton Instruments) et de [SLOOP](https://github.com/isod89/sloop-fm1) (isod89). Détails dans [LICENSING.md](LICENSING.md). Les documents de la plateforme sont dans [docs/](docs/API.md).

Projet indépendant, sans lien avec M-VAVE ni ETC. M-VAVE, FM-1, ETC et Eos sont des marques de leurs propriétaires respectifs.

Identité du paquet : `FM-1_95x`.
