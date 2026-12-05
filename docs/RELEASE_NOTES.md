# Release notes / Notes de version

Copy the block of the release into the GitHub release description.
Copiez le bloc de la version dans la description de la release GitHub.

---

## M-VAVE-FM1-EOS 0.2

**English** · [Français](#français)

Turns the **M-VAVE FM-1** into a control surface for **ETC Eos**-family consoles (Eos, Ion, Element, Nomad). Its 27 keys, 14 buttons, 7 encoders and MASTER knob drive the console over OSC. The FM-1 screen shows the command line, the wheels, the active channel and the running cue live.

### What's new in 0.2
- **Redesigned screen**:
  - page banner in the page colour;
  - wheel tiles coloured by parameter type (intensity, colour, focus, image, form, shutter), with level bars;
  - command line in a box, with a blinking cursor.
- **Animated feedback** on every action: Go in green, Stop/Back and Record in red.
- **Cue fade progress bar**, fed by Eos.
- **Startup animation** with the version number, and an animated waiting screen until the PC shows up. Use your own GIF, PNG or MP4 by dropping it in `assets/splash.*`.
- **Multilingual**:
  - two firmware files: `-en.fwsc` (English) and `-fr.fwsc` (French);
  - the settings page in English, French, Spanish and German (box at the top left);
  - the FM-1 screen follows the chosen language;
  - code and documentation in English, with a French README.
- **PC bridge**:
  - detects the FM-1 firmware and reads its version;
  - shows the MIDI received;
  - links MIDI messages by hand;
  - recognises the 27 keys of an FM-1 still on its stock firmware.
- Windows scripts: `start_windows.bat`, `install_firmware_windows.bat`, `build_windows.bat` (local build with WSL).

### Requirements
- An M-VAVE FM-1.
- A Windows, macOS or Linux PC with Python 3.10 to 3.13, on the same network as the Eos console.
- On Eos: OSC RX and OSC TX on (Setup › System › Show Control › OSC), with the PC's IP as TX address.

### Installation
1. **Firmware**: download **one** of the two files below:
   - `mvave-fm1-eos-0.2-en.fwsc`: English start-up and waiting screens;
   - `mvave-fm1-eos-0.2-fr.fwsc`: French start-up and waiting screens.

   Once the bridge is running, the FM-1 screen follows the language of the settings page, whichever file you installed.
   Put it in the project's `build\` folder (no renaming), close the app, connect the FM-1 and run `install_firmware_windows.bat`.
   On macOS / Linux: `python3 tools/fm1_install.py mvave-fm1-eos-0.2-en.fwsc`.
2. **PC bridge**: download the source code (Source code, zip), then run `bridge/start_windows.bat`
   (or `bridge/start_mac_linux.sh`). The settings page opens at http://localhost:8080.

If anything goes wrong, switch the FM-1 on **while holding OCT-**: it starts in recovery mode and accepts another firmware.
To go back to the stock M-VAVE V15 firmware, use the [FM-1 Firmware Hub](https://thefirmwarehub.com) or the M-VAVE Workbench.

`SHA256SUMS` lets you check that the downloaded files are intact.

### Credits and licence
GPL-3.0. The firmware is built on the [Dinghy](https://github.com/zvenson/dinghy) platform (zvenson), itself based on
[Felucca](https://github.com/hugelton/Felucca) (Hügelton Instruments) and [SLOOP](https://github.com/isod89/sloop-fm1) (isod89).

Independent project, not affiliated with M-VAVE or ETC. M-VAVE, FM-1, ETC and Eos are trademarks of their respective owners.
Installing unofficial firmware is at your own risk.

---

### Français

Transforme le **M-VAVE FM-1** en surface de contrôle pour les consoles **ETC Eos** (Eos, Ion, Element, Nomad). Les 27 touches, les 14 boutons, les 7 encodeurs et le potentiomètre MASTER pilotent la console en OSC. L'écran du FM-1 affiche en direct la ligne de commande, les roues, le canal actif et le cue en cours.

#### Nouveautés de la 0.2
- **Écran repensé** :
  - bandeau de page en couleur ;
  - tuiles de roues colorées selon le type de paramètre (intensité, couleur, focus, image, forme, obturateur), avec des barres de niveau ;
  - ligne de commande dans un cadre, avec un curseur qui clignote.
- **Retours animés** à chaque action : Go en vert, Stop/Back et Record en rouge.
- **Barre de progression** du fondu de cue en cours, alimentée par Eos.
- **Animation de démarrage** avec le numéro de version, et écran d'attente animé tant que le PC n'est pas là. Mettez votre GIF, PNG ou MP4 dans `assets/splash.*`.
- **Multilingue** :
  - deux fichiers de firmware : `-fr.fwsc` (français) et `-en.fwsc` (anglais) ;
  - la page de réglage en anglais, français, espagnol et allemand (case en haut à gauche) ;
  - l'écran du FM-1 suit la langue choisie ;
  - le code et la documentation en anglais, avec un README en français.
- **Pont PC** :
  - détection du firmware du FM-1 et lecture de sa version ;
  - affichage du MIDI reçu ;
  - liaison de messages MIDI à la main ;
  - les 27 touches d'un FM-1 resté en firmware d'origine reconnues directement.
- Scripts Windows : `start_windows.bat`, `install_firmware_windows.bat`, `build_windows.bat` (compilation locale avec WSL).

#### Ce qu'il faut
- Un M-VAVE FM-1.
- Un PC Windows, macOS ou Linux avec Python 3.10 à 3.13, sur le même réseau que la console Eos.
- Sur Eos : OSC RX et OSC TX activés (Setup › System › Show Control › OSC), avec l'IP du PC comme adresse TX.

#### Installation
1. **Le firmware** : téléchargez **un** des deux fichiers ci-dessous :
   - `mvave-fm1-eos-0.2-fr.fwsc` : écrans de démarrage et d'attente en français ;
   - `mvave-fm1-eos-0.2-en.fwsc` : écrans de démarrage et d'attente en anglais.

   Dès que le pont tourne, l'écran du FM-1 suit la langue de la page de réglages, quel que soit le fichier installé.
   Mettez-le dans le dossier `build\` du projet (sans le renommer), fermez l'appli, branchez le FM-1 et lancez `install_firmware_windows.bat`.
   Sous macOS / Linux : `python3 tools/fm1_install.py mvave-fm1-eos-0.2-fr.fwsc`.
2. **Le pont PC** : téléchargez le code source (Source code, zip), puis lancez `bridge/start_windows.bat`
   (ou `bridge/start_mac_linux.sh`). La page de réglage s'ouvre sur http://localhost:8080.

En cas de souci, rallumez le FM-1 **en maintenant OCT-** : il démarre en mode récupération et accepte un autre firmware.
Pour revenir au firmware d'origine M-VAVE V15, passez par le [FM-1 Firmware Hub](https://thefirmwarehub.com) ou le Workbench M-VAVE.

`SHA256SUMS` permet de vérifier que le fichier téléchargé est intact.

#### Crédits et licence
GPL-3.0. Le firmware repose sur la plateforme [Dinghy](https://github.com/zvenson/dinghy) (zvenson), elle-même issue de
[Felucca](https://github.com/hugelton/Felucca) (Hügelton Instruments) et de [SLOOP](https://github.com/isod89/sloop-fm1) (isod89).

Projet indépendant, sans lien avec M-VAVE ni ETC. M-VAVE, FM-1, ETC et Eos sont des marques de leurs propriétaires respectifs.
Installer un firmware non officiel se fait à vos risques.

---

## GitHub "About"

- EN: The M-VAVE FM-1 as a control surface for ETC Eos: firmware, MIDI → OSC bridge and multilingual web settings page.
- FR : Le M-VAVE FM-1 en surface de contrôle pour ETC Eos : firmware, pont MIDI → OSC et page de réglage web multilingue.
- Topics: `etc-eos` `osc` `midi` `m-vave` `fm-1` `lighting-console` `firmware` `stage-lighting`
