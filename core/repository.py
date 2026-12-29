import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional

from core.models import Disciplina, Docente


class DataRepository:
    def __init__(self,
                 grade_path: str | Path = Path("data/grade-teste.json"),
                 distro_path: str | Path = Path("data/distro-teste.json"),
                 docentes_path: str | Path = Path("data/docentes.json")
                 #   grade_path: str | Path = "data/grade-2027-matematica.json",
                 #  distro_path: str | Path = "data/distro-2027-matematica.json",
                 ):
        self.distro_path = Path(distro_path)
        self.grade_path = Path(grade_path)
        self.docentes_path = Path(docentes_path)
        self.distro_meta: Dict = {}
        self.grade_meta: Dict = {}
        self.docentes_meta: Dict = {}

    def carregar_disciplinas(
        self,
        path: Optional[str | Path] = None,
        tipo_esperado: Optional[str] = None,
    ) -> List[Disciplina]:
        """Carrega disciplinas de um JSON de grade ou distro, validando meta.tipo."""

        if tipo_esperado is not None and tipo_esperado not in ("distro", "grade"):
            raise ValueError(
                f"O tipo esperado ({tipo_esperado}) deve ser 'distro' ou 'grade'."
            )

        if path is not None:
            alvo = Path(path)
        elif tipo_esperado == 'distro':
            alvo = self.distro_path
        else:
            alvo = self.grade_path

        with open(alvo, "r", encoding="utf-8") as f:
            raw = json.load(f)

        meta = raw.get('meta') or {}
        tipo_arquivo = meta.get('tipo')

        if tipo_esperado is not None and tipo_arquivo != tipo_esperado:
            raise ValueError(
                f"Arquivo inválido: esperado tipo '{tipo_esperado}', "
                f"mas o JSON é do tipo '{tipo_arquivo}'."
            )

        if tipo_arquivo == "grade":
            self.grade_meta = dict(meta)
        if tipo_arquivo == "distro":
            self.distro_meta = dict(meta)

        return [Disciplina.from_dict(d) for d in raw.get("disciplinas", [])]

    def carregar_docentes(
        self,
        path: Optional[str | Path] = None
    ) -> List[Docente]:
        """Retorna uma lista de Docentes, a partir dos docentes do JSON."""

        alvo = Path(path) if path is not None else self.docentes_path

        with alvo.open("r", encoding="utf-8") as f:
            raw = json.load(f)

        meta = raw.get("meta") or {}
        self.docentes_meta = dict(meta)

        return [Docente.from_dict(d) for d in raw.get("docentes", [])]

    def carregar_tudo(self) -> Tuple[List[Disciplina], List[Docente]]:
        return self.carregar_disciplinas(), self.carregar_docentes()

    def salvar_disciplinas(
        self,
        disciplinas: List[Disciplina],
        path: str | Path,
        meta: dict | None = None,
        tipo: str = "grade",
    ) -> None:
        if tipo not in ("distro", "grade"):
            raise ValueError(f"O tipo ({tipo}) deve ser 'distro' ou 'grade'.")

        destino = Path(path)
        destino.parent.mkdir(parents=True, exist_ok=True)

        metadados = dict(
            meta
            if meta is not None
            else (self.distro_meta if tipo == "distro" else self.grade_meta)
        )
        metadados["tipo"] = tipo

        payload = {
            "meta": metadados,
            "disciplinas": [d.to_dict() for d in disciplinas],
        }

        tmp = destino.with_name(f"{destino.name}.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        tmp.replace(destino)

    def salvar_docentes(
            self,
            docentes: List[Docente],
            path: str | Path
    ) -> None:
        """Salva a lista de docentes em um arquivo JSON de forma atômica.

        Garante que o diretório de destino exista, grava os dados em um arquivo
        temporário e substitui o arquivo final apenas após a conclusão da escrita,
        evitando corrupção do JSON em caso de falha.

        Args:
            docentes: Lista de instâncias de `Docente` a serem serializadas.
            path: Caminho do arquivo JSON de destino.
        """

        destino = Path(path or self.docentes_path)
        destino.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "meta": dict(self.docentes_meta or {}),
            "docentes": [d.to_dict() for d in docentes],
        }

        tmp = destino.with_name(f"{destino.name}.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        if destino.exists():
            destino.with_suffix(".json.bak").write_bytes(destino.read_bytes())
        tmp.replace(destino)

    def salvar_tudo(
        self,
        disciplinas_grade: List[Disciplina],
        disciplinas_distro: List[Disciplina],
        docentes: List[Docente],
    ) -> None:
        self.salvar_disciplinas(
            disciplinas_grade, path=self.grade_path, tipo="grade"
        )
        self.salvar_disciplinas(
            disciplinas_distro, path=self.distro_path, tipo="distro"
        )
        self.salvar_docentes(docentes, path=self.docentes_path)
