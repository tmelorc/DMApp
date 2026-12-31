import json
import re
import unicodedata
import warnings

from typing import Dict, List, Set, Optional
from pathlib import Path
from copy import deepcopy

from core.models import Atribuicao, Disciplina, Docente, Horario, Documento
from core.repository import DataRepository
from core.theme import ThemeManager

CAMPOS_SINCRONIZADOS = (
    "codigo", "turma", "nome", "curso", "departamento", "ano", "semestre",
    "modalidade", "carga_horaria", "creditos", "horarios",
)


def normalizar_texto(texto: str) -> str:
    """Remove acentos e converte para minúsculas para busca flexível."""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    return sem_acento.lower().strip()


class DMService:
    def __init__(self, repo: DataRepository):
        self.repo = repo
        self.theme = ThemeManager()
        self.disciplinas_grade: List[Disciplina] = []
        self.disciplinas_distro: List[Disciplina] = []
        self.docentes: List[Docente] = []
        self.dirty_grade: bool = False
        self.dirty_distro: bool = False
        self.dirty_docentes: bool = False

        # self.caminho_distro: Path | None = None
        # self.caminho_grade: Path | None = None

        self.docs = {
            "grade": Documento("grade", repo.grade_path),
            "distro": Documento("distro", repo.distro_path),
        }

    def carregar_grade(self, path: str | Path) -> None:
        """Carrega uma nova grade e atualiza o caminho ativo somente se for válida."""
        alvo = Path(path)
        self.disciplinas_grade = self.repo.carregar_disciplinas(
            path=alvo, tipo_esperado="grade"
        )
        self.repo.grade_path = alvo
        self.dirty_grade = False
        self.fotografar_grade()

    def carregar_distro(self, path: str | Path) -> None:
        """Carrega uma nova distro, recalcula as cargas horárias e atualiza o caminho ativo somente se for válida."""
        alvo = Path(path)
        self.disciplinas_distro = self.repo.carregar_disciplinas(
            path=alvo, tipo_esperado="distro"
        )
        self.repo.distro_path = alvo
        self.recalcular_cargas()
        self.dirty_distro = False
        # self.caminho_distro = alvo

    def carregar_tudo(self) -> None:
        """Carrega grade, distribuição e docentes dos arquivos configurados.

        Carrega todos os arquivos antes de atualizar o estado em memória para evitar
        dados parcialmente atualizados em caso de erro de leitura ou validação. Em
        seguida, recalcula as cargas dos docentes e limpa os indicadores de
        alterações pendentes (`dirty_grade` e `dirty_distro`).

        Raises:
            FileNotFoundError: Se algum dos arquivos configurados no repositório não existir.
            ValueError: Se algum JSON não corresponder ao tipo esperado na validação.
        """
        disciplinas_grade = self.repo.carregar_disciplinas(
            path=self.repo.grade_path, tipo_esperado="grade"
        )
        disciplinas_distro = self.repo.carregar_disciplinas(
            path=self.repo.distro_path, tipo_esperado="distro"
        )
        docentes = self.repo.carregar_docentes()

        # Altera atributos somente depois de sucesso no carregamento das 3 listas acima
        self.disciplinas_grade = disciplinas_grade
        self.disciplinas_distro = disciplinas_distro
        self.docentes = docentes
        self.recalcular_cargas()
        self.dirty_distro = False
        self.dirty_grade = False
        self.dirty_docentes = False
        self.fotografar_grade()

    def salvar_grade(self) -> None:
        """Salva as disciplinas da grade no caminho configurado no repositório.

        Persiste `self.disciplinas_grade` em `self.repo.grade_path` com o tipo
        `"grade"` e, em caso de sucesso, limpa o indicador de alterações pendentes
        (`dirty_grade`).
        """
        self.repo.salvar_disciplinas(
            disciplinas=self.disciplinas_grade,
            path=self.repo.grade_path,
            tipo="grade",
        )
        self.dirty_grade = False

    def salvar_distro(self) -> None:
        """Recalcula as cargas dos docentes e salva a distribuição e os docentes.

        Garante que os totais atribuídos em `self.docentes` estejam sincronizados
        com `self.disciplinas_distro` antes de persistir ambos os arquivos nos
        caminhos configurados no repositório. Ao final, limpa o indicador
        `dirty_distro`.
        """
        self.recalcular_cargas()
        self.repo.salvar_disciplinas(
            disciplinas=self.disciplinas_distro,
            path=self.repo.distro_path,
            tipo="distro",
        )
        self.repo.salvar_docentes(
            docentes=self.docentes,
            path=self.repo.docentes_path,
        )
        self.dirty_distro = False
        self.dirty_docentes = False

    def salvar_tudo(self) -> None:
        """Salva apenas os conjuntos de dados com alterações pendentes.

        Chama `salvar_grade()` se `dirty_grade` for verdadeiro e `salvar_distro()`
        se `dirty_distro` for verdadeiro, evitando gravações desnecessárias em disco.
        """
        if self.dirty_grade:
            self.salvar_grade()
        if self.dirty_distro:
            self.salvar_distro()

    def adicionar_disciplina(self, disciplina: Disciplina, origem: str = "distro") -> None:
        if origem == "distro":
            lista = self.disciplinas_distro
        elif origem == "grade":
            lista = self.disciplinas_grade
        else:
            raise ValueError(f"Origem inválida: {origem!r}")

        if any(d.id == disciplina.id for d in lista):
            raise ValueError(
                f"Já existe uma disciplina com id '{disciplina.id}' em {origem}.")

        lista.append(disciplina)

        if origem == "distro":
            # self.salvar_distro()
            self.recalcular_cargas()
            self.dirty_distro = True
        else:
            # self.salvar_grade()
            self.dirty_grade = True

    def remover_disciplina(self, disc_id: str, origem: str = "distro") -> None:
        if origem == "distro":
            lista = self.disciplinas_distro
        elif origem == "grade":
            lista = self.disciplinas_grade
        else:
            raise ValueError(f"Origem inválida: {origem!r}")

        lista[:] = [d for d in lista if d.id != disc_id]
        if origem == "distro":
            self.disciplinas_distro = lista
            self.dirty_distro = True
        else:
            self.disciplinas_grade = lista
            self.dirty_grade = True

    def novo(self, tipo: str) -> None:
        self.docs[tipo] = Documento(tipo)
        if tipo == "distro":
            self.recalcular_cargas()

    def novo_servico(self, tipo: str) -> None:
        if tipo == "distro":
            # .clear() mantém a referência para quem já usa a lista
            self.disciplinas_distro.clear()
            self.repo.distro_path = None
            self.dirty_distro = False
            self.recalcular_cargas()
        elif tipo == "grade":
            self.disciplinas_grade.clear()
            self.repo.grade_path = None
            self.dirty_grade = False
        else:
            raise ValueError(f"Tipo inválido: {tipo!r}")

        self.fotografar_grade()

    def adicionar_docente(self, dados: dict) -> Docente:
        self._validar_email(dados["email"])
        base = re.sub(r"[^a-z0-9]+", "_",
                      normalizar_texto(dados["nome"])).strip("_") or "docente"
        novo_id, n = base, 2
        while self.get_docente(novo_id):
            novo_id, n = f"{base}_{n}", n + 1
        doc = Docente(id=novo_id, **dados)
        self.docentes.append(doc)
        self.dirty_docentes = True
        return doc

    def atualizar_docente(self, doc_id: str, dados: dict) -> None:
        doc = self.get_docente(doc_id)
        if doc is None:
            raise ValueError(f"Docente '{doc_id}' não encontrado.")
        if "email" in dados:
            self._validar_email(dados["email"], ignorar=doc_id)
        for campo, valor in dados.items():
            setattr(doc, campo, valor)
        self.dirty_docentes = True

    def remover_docente(self, doc_id: str) -> None:
        if any(a.docente_id == doc_id
               for d in self.disciplinas_distro for a in d.atribuicoes):
            raise ValueError(
                "Este docente tem disciplinas na distribuição aberta. "
                "Remova as atribuições ou apenas desative-o.")
        self.docentes[:] = [d for d in self.docentes if d.id != doc_id]
        self.dirty_docentes = True

    def _validar_email(self, email: str, ignorar: str | None = None) -> None:
        if any(d.email.lower() == email.lower() and d.id != ignorar
               for d in self.docentes):
            raise ValueError(f"Já existe um docente com o e-mail {email}.")

    def salvar_docentes(self) -> None:
        self.repo.salvar_docentes(
            docentes=self.docentes, path=self.repo.docentes_path)
        self.dirty_docentes = False

    @property
    def dirty(self) -> bool:
        return self.dirty_grade or self.dirty_distro or self.dirty_docentes

    @property
    def modalidades(self) -> Dict[str, str]:
        """Retorna o mapa de siglas para nomes de modalidades da grade.

        Caso o metadado `'modalidades'` não esteja presente em `repo.grade_meta`,
        retorna o mapeamento padrão (`C`, `B`, `L`).
        """
        return dict(
            self.repo.grade_meta.get(
                "modalidades",
                {
                    "C": "Comum",
                    "B": "Bacharelado",
                    "L": "Licenciatura",
                },
            )
        )

    @property
    def dias_semana(self) -> List[str]:
        """Retorna a lista de dias da semana configurados para a grade.

        Caso o metadado `'dias_semana'` não esteja presente em `repo.grade_meta`,
        retorna a lista padrão de segunda-feira a sexta-feira.
        """
        return list(
            self.repo.grade_meta.get(
                "dias_semana",
                [
                    "segunda-feira",
                    "terça-feira",
                    "quarta-feira",
                    "quinta-feira",
                    "sexta-feira",
                    "sábado",
                ],
            )
        )

    def get_disciplina(self, disc_id: str, origem: str = "distro") -> Disciplina | None:
        """Busca uma disciplina pelo ID na distribuição (padrão) ou na grade."""
        lista = self.disciplinas_grade if origem == "grade" else self.disciplinas_distro
        return next((d for d in lista if d.id == disc_id), None)

    def get_docente(self, doc_id: str) -> Docente | None:
        return next((d for d in self.docentes if d.id == doc_id), None)

    def get_nome_arquivo(self, tipo: str) -> str:
        caminho = self.repo.distro_path if tipo == "distro" else self.repo.grade_path
        return Path(caminho).name if caminho else "(sem_nome)"

    def atualizar_horario(
        self, disc_id: str, indice_horario: int, novo_horario: Horario, origem: str = "grade"
    ) -> None:
        """Atualiza um horário específico de uma disciplina.

        Localiza a disciplina pelo `disc_id` na lista indicada por `origem` e
        substitui a entrada na posição `indice_horario` de `disciplina.horarios` por
        `novo_horario`, marcando o conjunto correspondente como modificado (`dirty`).

        Args:
            disc_id: Identificador único da disciplina.
            indice_horario: Posição (base 0) do horário a ser substituído em
                `disciplina.horarios`.
            novo_horario: Novo objeto de horário que ocupará a posição informada.
            origem: Conjunto de dados onde buscar a disciplina (`"grade"` ou
                `"distro"`). Padrão é `"grade"`.

        Raises:
            ValueError: Se a disciplina não for encontrada na origem informada.
            IndexError: Se `indice_horario` estiver fora dos limites de `disciplina.horarios`.
        """
        lista = self.disciplinas_grade if origem == "grade" else self.disciplinas_distro
        disc = next((d for d in lista if d.id == disc_id), None)

        if not disc:
            raise ValueError(
                f"Disciplina '{disc_id}' não encontrada em '{origem}'.")

        if not (0 <= indice_horario < len(disc.horarios)):
            raise IndexError(
                f"Índice de horário {indice_horario} fora dos limites "
                f"para a disciplina '{disc_id}' (total: {len(disc.horarios)})."
            )

        if disc.horarios[indice_horario] == novo_horario:
            return

        disc.horarios[indice_horario] = novo_horario

        if origem == "grade":
            self.dirty_grade = True
        elif origem == "distro":
            self.dirty_distro = True

    def definir_atribuicoes(
        self,
        disc_id: str,
        atribuicoes: List[Atribuicao],
        origem: str = "distro"
    ) -> None:
        """Atualiza as atribuições de docentes de uma disciplina.

        Substitui `disc.atribuicoes`, atualiza `disc.status` para `"atribuida"`
        (se houver atribuições) ou `"pendente"` (caso contrário) e marca o conjunto
        correspondente como modificado. Se a alteração for na distribuição, recalcula
        as cargas dos docentes.

        Args:
            disc_id: Identificador único da disciplina.
            atribuicoes: Lista de objetos `Atribuicao` com docente e carga horária.
            origem: Conjunto de dados onde buscar a disciplina (`"distro"` ou
                `"grade"`). Padrão é `"distro"`.

        Raises:
            ValueError: Se `disc_id` não for encontrado na `origem` informada.
        """
        disc = self.get_disciplina(disc_id, origem=origem)
        if disc is None:
            raise ValueError(
                f"Disciplina '{disc_id}' não encontrada na {origem}.")

        disc.atribuicoes = list(atribuicoes)
        disc.status = "atribuida" if atribuicoes else "pendente"
        if origem == "distro":
            self.recalcular_cargas()
            self.dirty_distro = True
        elif origem == "grade":
            self.dirty_grade = True

    def recalcular_cargas(self) -> None:
        """Recalcula créditos, carga horária e disciplinas atribuídas por docente.

        Zera os contadores e a lista de disciplinas de todos os docentes em
        `self.docentes` e percorre `self.disciplinas_distro` somando as atribuições
        por semestre (`semestre_1` e `semestre_2`) e no `total`. Atribuições cujo
        `docente_id` não exista em `self.docentes` ou disciplinas com semestre
        inválido (diferente de 1 ou 2) são ignoradas.
        """
        por_id = {d.id: d for d in self.docentes}
        for doc in por_id.values():
            doc.creditos_atribuidos = {
                "semestre_1": 0,
                "semestre_2": 0,
                "total": 0,
            }
            doc.carga_horaria_atribuida = {
                "semestre_1": 0,
                "semestre_2": 0,
                "total": 0,
            }
            doc.disciplinas_atribuidas = []

        for disc in self.disciplinas_distro:
            if disc.semestre == 1:
                chave = "semestre_1"
            elif disc.semestre == 2:
                chave = "semestre_2"
            else:
                warnings.warn(
                    f"Disciplina '{disc.id}' com semestre inválido ({disc.semestre!r}); "
                    "esperado 1 ou 2. Ignorando no cálculo de cargas.",
                    UserWarning,
                    stacklevel=2,
                )
                continue

            for attr in disc.atribuicoes:
                doc = por_id.get(attr.docente_id)
                if not doc:
                    continue
                doc.creditos_atribuidos[chave] += attr.creditos
                doc.creditos_atribuidos["total"] += attr.creditos
                doc.carga_horaria_atribuida[chave] += attr.carga_horaria
                doc.carga_horaria_atribuida["total"] += attr.carga_horaria
                if disc.id not in doc.disciplinas_atribuidas:
                    doc.disciplinas_atribuidas.append(disc.id)

    def detectar_conflitos_docentes(self, semestre: int) -> Set[str]:
        """Retorna IDs de disciplinas com conflito de docente no semestre informado.

        Considera dois tipos de conflito em `disciplinas_distro` para o `semestre`:
        1. Soma de créditos atribuídos superior aos créditos totais da disciplina
        (quando houver 2 ou mais docentes atribuídos).
        2. Choque de horário entre duas disciplinas que compartilham ao menos um
        docente.

        Args:
            semestre: Número do semestre a analisar (`1` ou `2`).

        Returns:
            Conjunto com os IDs das disciplinas que possuem algum conflito.
        """
        conflitantes: Set[str] = set()
        discs_sem = [
            d for d in self.disciplinas_distro if d.semestre == semestre]

        # 1. Conflito de créditos: 2+ docentes somando mais que os créditos da disciplina
        for d in discs_sem:
            if len(d.atribuicoes) >= 2:
                soma_creditos = sum(float(a.creditos) for a in d.atribuicoes)
                total_disc = float(getattr(d, "creditos", 0))
                if total_disc > 0 and soma_creditos > total_disc + 1e-6:
                    conflitantes.add(d.id)

        # 2. Conflito de horário para um mesmo docente
        for i, d1 in enumerate(discs_sem):
            ids1 = {a.docente_id for a in d1.atribuicoes}
            if not ids1 or not d1.horarios:
                continue

            for d2 in discs_sem[i + 1:]:
                ids2 = {a.docente_id for a in d2.atribuicoes}
                if not (ids1 & ids2) or not d2.horarios:
                    continue

                if any(h1.conflita_com(h2) for h1 in d1.horarios for h2 in d2.horarios):
                    conflitantes.add(d1.id)
                    conflitantes.add(d2.id)

        return conflitantes

    def atribuir_docente(
        self,
        disc: Disciplina,
        docente_id: str,
        acumular: bool = False,
        origem: str = "distro",
    ) -> None:
        """Atribui um docente a uma disciplina (sobrescrevendo ou acumulando).

        Delega a atualização para `definir_atribuicoes`, garantindo a atualização
        de status, recálculo de cargas (na distribuição) e marcação de `dirty`.

        Args:
            disc: Objeto `Disciplina` que receberá a atribuição.
            docente_id: Identificador do docente a ser atribuído.
            acumular: Se `True`, mantém as atribuições existentes e adiciona o
                docente caso ainda não esteja na lista. Se `False` (padrão),
                substitui as atribuições existentes.
            origem: Conjunto de dados da disciplina (`"distro"` ou `"grade"`).

        Raises:
            ValueError: Se `docente_id` não existir em `self.docentes` ou se a
                disciplina não for encontrada na `origem` informada.
        """
        if self.get_docente(docente_id) is None:
            raise ValueError(f"Docente '{docente_id}' não encontrado.")

        if acumular:
            novas = list(disc.atribuicoes)
            if not any(a.docente_id == docente_id for a in novas):
                novas.append(Atribuicao(
                    docente_id=docente_id,
                    creditos=disc.creditos,
                    carga_horaria=disc.carga_horaria))
        else:
            novas = [Atribuicao(
                docente_id=docente_id,
                creditos=disc.creditos,
                carga_horaria=disc.carga_horaria)]

        self.definir_atribuicoes(disc.id, novas, origem=origem)

    def recarregar_docentes(self) -> None:
        self.docentes = self.repo.carregar_docentes()
        self.recalcular_cargas()
        self.dirty_docentes = False

    def carregar_docentes(self, path: str | Path) -> None:
        alvo = Path(path)
        raw = json.loads(alvo.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or "docentes" not in raw:
            raise ValueError("Este não é um arquivo de docentes.")

        anterior = self.repo.docentes_path
        self.repo.docentes_path = alvo
        try:
            self.docentes = self.repo.carregar_docentes()
        except Exception:
            self.repo.docentes_path = anterior
            raise
        self.recalcular_cargas()
        self.dirty_docentes = False

    def fotografar_grade(self) -> None:
        self._foto_grade = {
            d.id: {c: deepcopy(getattr(d, c)) for c in CAMPOS_SINCRONIZADOS}
            for d in self.disciplinas_grade
        }

    def sincronizar_grade_distro(self, ativo: bool) -> int:
        """Leva para a Distro o que mudou na Grade. Devolve quantas mudaram."""
        anterior = getattr(self, "_foto_grade", {})
        self.fotografar_grade()
        if not ativo:
            return 0

        distro = {d.id: d for d in self.disciplinas_distro}
        total = 0
        for disc_id, atual in self._foto_grade.items():
            antes = anterior.get(disc_id)
            destino = distro.get(disc_id)
            if antes is None or destino is None or antes == atual:
                continue
            for campo, valor in atual.items():
                if valor != antes[campo]:
                    setattr(destino, campo, deepcopy(valor))
            total += 1

        if total:
            self.dirty_distro = True
        return total

    def esta_na_distro(self, disc_id: str) -> bool:
        return any(d.id == disc_id for d in self.disciplinas_distro)

    def inserir_na_distro(self, disc: Disciplina) -> None:
        if self.esta_na_distro(disc.id):
            raise ValueError("A disciplina já está na Distro.")

        copia = deepcopy(disc)  # objeto independente do da Grade
        copia.atribuicoes = []
        copia.status = "pendente"

        self.disciplinas_distro.append(copia)
        self.dirty_distro = True
