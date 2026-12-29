#! /bin/python3
import sys
from pathlib import Path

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
