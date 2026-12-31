import json
import unicodedata
from pathlib import Path


def _normalizar(texto: str) -> str:
    texto = (texto or "").strip().lower()
    return (
        unicodedata.normalize("NFKD", texto)
        .encode("ascii", "ignore")
        .decode("ascii")
    )


CORES_PADRAO = {
    "interface": {
        "header_fundo": "#3F557A",
        "header_borda": "#374A6A",
        "header_texto": "#FFFFFF",
        "borda_grade": "#B8B8B8",
        "linha_hora": "#c7c7c7",
        "texto_hora": "#555555",
        "guias": "#F2F2F2",
    },
    "cursos": {
        "ambiental": "#80FF80",      # green!50
        "biologia": "#FFFF80",       # yellow!50
        "computacao": "#FFA64D",     # orange!70
        "ecologia": "#CCFFCC",       # green!20
        "fisica": "#FF6666",         # red!60
        "geologia": "#DFC0A0",       # brown!50
        "matematica": "#9999FF",     # blue!40
        "pedagogia": "#FF99FF",      # magenta!40
        "pgmat": "#B4B400",          # RGB(180, 180, 0)
        "ppgem": "#E650E6",          # RGB(230, 80, 230)
        "profmat": "#CCFFFF",        # cyan!20
        "padrao": "#E5E7EB",
    },
    "areas_docentes": {
        "M": "#0F4C81",
        "EM": "#F45B13",
        "S": "#44B947",
        "padrao": "#555555",
    },
    "anos": {
        "1": "#6EE7B7",  # Verde
        "2": "#FCD34D",  # Amarelo
        "3": "#93C5FD",  # Azul
        "4": "#FDA4AF",  # Coral
    },
    "modalidades": {
        "C": "#4A90E2",
        "B": "#50E3C2",
        "L": "#F5A623",
    },
}

ALIAS_CURSOS = {
    "ambiental": "ambiental",
    # cobre "Ciências Biológicas (integral/noturno)"
    "biolog": "biologia",
    # cobre "Ciências da Computação (integral/noturno)"
    "computa": "computacao",
    "ecolog": "ecologia",
    "fisica": "fisica",
    "geolog": "geologia",
    "matemat": "matematica",
    "pedagog": "pedagogia",
    "pgmat": "pgmat",
    "ppgem": "ppgem",
    "profmat": "profmat",
}


class ThemeManager:
    def __init__(self, caminho_json: str | Path = "cores.json"):
        self.caminho = Path(caminho_json)
        self.cores = self.carregar()

    def carregar(self) -> dict:
        """Carrega as cores padrão. Caso existam cores no json do tema, atualiza o dict de cores do tema"""
        dados = {cat: dict(vals) for cat, vals in CORES_PADRAO.items()}
        if self.caminho.exists():
            with open(self.caminho, "r", encoding="utf-8") as f:
                salvo = json.load(f)
            for cat, vals in salvo.items():
                dados.setdefault(cat, {}).update(vals)
        return dados

    def salvar(self) -> None:
        """Salva as cores do tema no json do tema"""
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump(self.cores, f, indent=2, ensure_ascii=False)

    def get(self, categoria: str, chave: str | int, fallback: str = "#CCCCCC") -> str:
        return self.cores.get(categoria, {}).get(str(chave), fallback)

    def set(self, categoria: str, chave: str | int, cor_hex: str) -> None:
        self.cores.setdefault(categoria, {})[str(chave)] = cor_hex

    def get_cor_ano(self, ano: int | str) -> str:
        return self.get("anos", ano, "#E5E7EB")

    def get_cor_curso(self, nome_curso: str) -> str:
        cursos = self.cores.get("cursos", {})
        fallback = cursos.get("padrao", "#E5E7EB")
        norm = _normalizar(nome_curso)

        if norm in cursos:
            return cursos[norm]

        for trecho, chave in ALIAS_CURSOS.items():
            if trecho in norm or norm in trecho:
                return cursos.get(chave, fallback)

        return fallback
