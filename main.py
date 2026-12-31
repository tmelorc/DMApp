#! /bin/python3
import ctypes
import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from core.repository import DataRepository
from core.service import DMService
from ui.main_window import MainWindow

from core.theme import ThemeManager


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    repo = DataRepository(
        grade_path=base_dir / "data" / "grade-2027-matematica.json",
        distro_path=base_dir / "data" / "distro-2027-matematica.json",
        docentes_path=base_dir / "data" / "docentes.json",
    )
    service = DMService(DataRepository())  # repo vazio para o teste
    service.carregar_tudo()

    app = QApplication(sys.argv)
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("dmapp")
    app.setWindowIcon(QIcon(str(base_dir / "assets" / "icone.svg")))
    app.setDesktopFileName("dmapp")  # liga a janela ao atalho abaixo

    window = MainWindow(service)
    window.showMaximized()
    sys.exit(app.exec())

    # tema = ThemeManager()
    # print('hello')
    # print(tema.cores['cursos'])
    # print(tema.get_cor_curso('Física'))
    # print(tema.get_cor_curso('fis'))
    # sys.exit()


if __name__ == "__main__":
    main()

""" 
para gerar o ícone para Windows
magick -background none -density 384 icone.svg -define icon:auto-resize=256,128,64,48,32,16 icone.ico

# Windows
pyinstaller --name DMApp --windowed --icon assets/icone.ico --add-data "assets;assets" --add-data "cores.json;." main.py

# Linux (troque ";" por ":")
pyinstaller --name DMApp --windowed --add-data "assets:assets" --add-data "cores.json:." main.py

# recursos que só são lidos (ícone, cores)
RECURSOS = Path(__file__).resolve().parent

# dados que o usuário grava
BASE = (Path(sys.executable).parent if getattr(sys, "frozen", False)
        else RECURSOS)
DATA_DIR = BASE / "data"

"""
