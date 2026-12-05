#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# M-VAVE-FM1-EOS: builds the FM-1 firmware locally.
#   Linux x86-64, or Windows with WSL (Ubuntu): started by build_windows.bat
#   sh build_linux_wsl.sh [--release X.Y]      -> build/mvave-fm1-eos-fr.fwsc and build/mvave-fm1-eos-en.fwsc
#   sh build_linux_wsl.sh --lang fr            -> only the French one (fr, en, es or de)
#
# First run: installs the tools (apt), downloads the JieLi compiler (~/.jieli) and the JieLi AC79 SDK
# (~/fw-AC79_AIoT_SDK). After that only the build runs (a few seconds).
set -e
cd "$(dirname "$0")"

say() { printf '\n== %s\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1; }

if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then
    echo "This script needs 64-bit Linux (x86-64) or WSL on Windows. On a Mac, use Docker (see README)."
    echo "Ce script demande Linux 64 bits (x86-64) ou WSL sous Windows. Sur Mac, utilisez Docker (voir README)."
    exit 1
fi

# 1. tools
if ! need curl || ! need git || ! need xz || ! need python3 || ! python3 -c 'import PIL' 2>/dev/null; then
    say "Installing tools (curl, git, xz, Python, Pillow): the Linux password may be asked / mot de passe Linux possible"
    sudo apt-get update
    sudo apt-get install -y curl git xz-utils python3 python3-pil
fi

# 2. the JieLi compiler (clang pi32v2)
if [ ! -x "$HOME/.jieli/toolchain/pi32v2/bin/clang" ]; then
    say "Downloading the JieLi compiler (once) / Téléchargement du compilateur JieLi (une fois)"
    sh tools/get_toolchain.sh
fi

# 3. the JieLi AC79 SDK (three files of it go into the package)
SDK="$HOME/fw-AC79_AIoT_SDK"
if [ ! -f "$SDK/cpu/wl82/tools/uboot.boot" ]; then
    say "Downloading the JieLi AC79 SDK from gitee.com (once, a few minutes) / Téléchargement du SDK (une fois)"
    for i in 1 2 3; do
        rm -rf "$SDK"
        if git clone --depth 1 --branch AC79NN_SDK_V1.2.1_2023-12-13 \
                https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK.git "$SDK"; then
            break
        fi
        echo "failed, retrying in 20 s ($i/3) / échec, nouvel essai dans 20 s"
        sleep 20
    done
    [ -f "$SDK/cpu/wl82/tools/uboot.boot" ] || { echo "SDK not found: check the connection to gitee.com / SDK introuvable"; exit 1; }
fi

# 4. the startup animation (assets/splash.gif, .png or .mp4: replace it with your own)
for f in assets/splash.gif assets/splash.png assets/splash.mp4; do
    if [ -f "$f" ]; then
        say "Startup animation / Animation de démarrage: $f"
        python3 tools/make_splash.py "$f"
        break
    fi
done

# 5. the build
say "Build / Compilation"
case " $* " in
    *" --lang "*) sh build.sh "$@" ;;
    *) sh build.sh "$@" --lang fr
       sh build.sh "$@" --lang en ;;
esac

say "Done / Terminé"
ls -l build/*.fwsc
echo
echo "To install it on the FM-1: close the app, then run install_firmware_windows.bat (Windows)"
echo "or: python3 tools/fm1_install.py build/mvave-fm1-eos-en.fwsc (Linux, needs mido + python-rtmidi)"
echo "Pour l'installer : fermez l'appli, puis lancez install_firmware_windows.bat (Windows)"
