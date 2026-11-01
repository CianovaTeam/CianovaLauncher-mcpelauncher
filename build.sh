#!/bin/bash

echo "Setting up virtual environment..."
python3 -m venv venv
source venv/bin/activate

echo "Installing dependencies..."
# Runtime deps from requirements.txt (pypresence included) + pyinstaller as
# build tool. Same single-source-of-truth as the CI workflow install step.
pip install -r requirements.txt pyinstaller

echo "Dependencies installed."
echo "Building executable..."
# --collect-all customtkinter es necesario para incluir los temas y archivos json de la librería
# --add-data "icon.png:." incluye el icono dentro del ejecutable (en la raíz)
# --icon "icon.png" establece el icono del ejecutable (para el explorador de archivos)
./venv/bin/pyinstaller --noconfirm --clean CianovaLauncherMCPE.spec

echo "Build complete!"
echo "Executable is located at: dist/CianovaLauncherMCPE"
