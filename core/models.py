from dataclasses import dataclass, field
from typing import Dict, List, Optional
from pathlib import Path


@dataclass
class Horario:
    dia: str          # ex: "segunda-feira"
    inicio: int       # ex: 8
    fim: int          # ex: 10

    @classmethod
    def from_dict(cls, data: dict) -> "Horario":
        return cls(
            dia=data["dia"],
            inicio=int(data["inicio"]),
            fim=int(data["fim"]),
        )

    def to_dict(self) -> dict:
        return {"dia": self.dia, "inicio": self.inicio, "fim": self.fim}

    def conflita_com(self, outro: "Horario") -> bool:
        if self.dia != outro.dia:
            return False
        return max(self.inicio, outro.inicio) < min(self.fim, outro.fim)


@dataclass
class Atribuicao:
    docente_id: str
    creditos: float
    carga_horaria: int

    @classmethod
    def from_dict(cls, data: dict) -> "Atribuicao":
        return cls(
            docente_id=data["docente_id"],
            creditos=float(data["creditos"]),
            carga_horaria=int(data["carga_horaria"]),
        )

    def to_dict(self) -> dict:
        return {
            "docente_id": self.docente_id,
            "creditos": self.creditos,
            "carga_horaria": self.carga_horaria,
        }


@dataclass
class Disciplina:
    id: str
    codigo: str
    turma: str
    nome: str
    curso: str
    departamento: str
    ano: int
    semestre: int
    modalidade: str
    carga_horaria: int
    creditos: float
    atribuicoes: List[Atribuicao] = field(default_factory=list)
    horarios: List[Horario] = field(default_factory=list)
    status: str = "pendente"

    @classmethod
    def from_dict(cls, data: dict) -> "Disciplina":
        return cls(
            id=data["id"],
            codigo=data.get("codigo", ""),
            turma=data.get("turma", ""),
            nome=data["nome"],
            curso=data.get("curso", ""),
            departamento=data["departamento"],
            ano=int(data["ano"]),
            semestre=int(data["semestre"]),
            modalidade=data.get("modalidade", ""),
            carga_horaria=int(data["carga_horaria"]),
            creditos=float(data["creditos"]),
            atribuicoes=[Atribuicao.from_dict(a)
                         for a in data.get("atribuicoes", [])],
            horarios=[Horario.from_dict(h) for h in data.get("horarios", [])],
            status=data.get("status", "pendente"),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "codigo": self.codigo,
            "turma": self.turma,
            "nome": self.nome,
            "curso": self.curso,
            "departamento": self.departamento,
            "ano": self.ano,
            "semestre": self.semestre,
            "modalidade": self.modalidade,
            "carga_horaria": self.carga_horaria,
            "creditos": self.creditos,
            "atribuicoes": [a.to_dict() for a in self.atribuicoes],
            "horarios": [h.to_dict() for h in self.horarios],
            "status": self.status,
        }


@dataclass
class Docente:
    id: str
    nome: str
    email: str
    departamento: str
    area: str = ""
    ativo: bool = True
    carga_minima_creditos: Optional[float] = None
    carga_maxima_creditos: Optional[float] = None
    creditos_atribuidos: Dict[str, float] = field(
        default_factory=lambda: {"semestre_1": 0, "semestre_2": 0, "total": 0}
    )
    carga_horaria_atribuida: Dict[str, int] = field(
        default_factory=lambda: {"semestre_1": 0, "semestre_2": 0, "total": 0}
    )
    disciplinas_atribuidas: List[str] = field(default_factory=list)
    preferencias: Dict = field(
        default_factory=lambda: {
            "dias_indisponiveis": [],
            "horarios_indisponiveis": [],
            "areas_interesse": [],
        }
    )
    afastamento: Dict = field(
        default_factory=lambda: {
            "em_afastamento": False,
            "tipo": None,
            "periodo": None,
        }
    )
    observacoes: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "Docente":
        return cls(
            id=data["id"],
            nome=data["nome"],
            email=data["email"],
            departamento=data.get("departamento", "Matemática"),
            area=data.get("area", ""),
            ativo=bool(data.get("ativo", True)),
            carga_minima_creditos=data.get("carga_minima_creditos"),
            carga_maxima_creditos=data.get("carga_maxima_creditos"),
            creditos_atribuidos=dict(
                data.get("creditos_atribuidos", {
                         "semestre_1": 0, "semestre_2": 0, "total": 0})
            ),
            carga_horaria_atribuida=dict(
                data.get("carga_horaria_atribuida", {
                         "semestre_1": 0, "semestre_2": 0, "total": 0})
            ),
            disciplinas_atribuidas=list(
                data.get("disciplinas_atribuidas", [])),
            preferencias=dict(data.get("preferencias", {})),
            afastamento=dict(data.get("afastamento", {})),
            observacoes=data.get("observacoes", ""),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nome": self.nome,
            "email": self.email,
            "departamento": self.departamento,
            "area": self.area,
            "ativo": self.ativo,
            "carga_minima_creditos": self.carga_minima_creditos,
            "carga_maxima_creditos": self.carga_maxima_creditos,
            "creditos_atribuidos": self.creditos_atribuidos,
            "carga_horaria_atribuida": self.carga_horaria_atribuida,
            "disciplinas_atribuidas": self.disciplinas_atribuidas,
            "preferencias": self.preferencias,
            "afastamento": self.afastamento,
            "observacoes": self.observacoes,
        }


@dataclass
class Documento:
    tipo: str                      # "grade" ou "distro"
    caminho: Path | None = None    # None = sem nome
    disciplinas: list[Disciplina] = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    dirty: bool = False

    @property
    def nome(self) -> str:
        return self.caminho.name if self.caminho else "(sem nome)"
