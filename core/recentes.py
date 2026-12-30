import json
from pathlib import Path
from PyQt6.QtCore import QSettings


class ArquivosRecentes:
    """Lista dos últimos arquivos abertos, mantida entre execuções."""

    MAXIMO = 6
    CHAVE = "recentes"

    def __init__(self):
        self.settings = QSettings("DMApp", "DMApp")

    def listar(self) -> list[str]:
        return self.settings.value(self.CHAVE, [], type=list)

    def adicionar(self, caminho) -> None:
        novo = str(Path(caminho).resolve())
        lista = [c for c in self.listar() if c != novo]  # sem repetição
        self.settings.setValue(self.CHAVE, [novo, *lista][:self.MAXIMO])

    def limpar(self) -> None:
        self.settings.remove(self.CHAVE)

    def remover(self, caminho: str) -> None:
        lista = [c for c in self.listar() if c != caminho]
        self.settings.setValue(self.CHAVE, lista)


def detectar_tipo(caminho) -> str:
    """Devolve 'grade', 'distro' ou 'docentes'."""
    with open(caminho, encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, dict):
        if "docentes" in raw:
            return "docentes"
        meta = raw.get("meta")
        tipo = meta.get("tipo") if isinstance(meta, dict) else None
        if tipo in ("grade", "distro"):
            return tipo

    raise ValueError("Não é um arquivo de grade, distro ou docentes.")
