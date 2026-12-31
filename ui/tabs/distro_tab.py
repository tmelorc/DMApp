# todo: urgente - adicionar o ano da disc. na caixa pois a cor é para o curso, não para o ano. tirar as cores dos checkboxes dos anos, para evitar confusão
from typing import Dict, List, Set


from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.models import Disciplina, Horario
from core.service import DMService, normalizar_texto
from core.theme import ThemeManager
from ui.dialogs.edit_course_dialog import EditCourseDialog
from ui.dialogs.add_course_dialog import AddCourseDialog
from ui.widgets.schedule_view import ScheduleView


class DistroTab(QWidget):
    dados_alterados = pyqtSignal()

    def __init__(self, service: DMService, parent=None):
        super().__init__(parent)
        self.service = service
        self.semestre_atual: int = 1

        # self.checks_modalidade: Dict[str, QCheckBox] = {}  # retirar depois
        self.checks_cursos: Dict[str, QCheckBox] = {}
        self.checks_ano: Dict[int, QCheckBox] = {}
        self.checks_docentes: Dict[str, QCheckBox] = {}

        self.theme = self.service.theme
        self._montar_ui()
        self.atualizar()

    def _montar_ui(self) -> None:

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        # todo: criar uma classe personalizada do splitter, com o visual como no myGraphDrawer

        # --- Painel Lateral ---
        painel = QWidget()
        # painel.setMinimumWidth(370)
        # painel.setMaximumWidth(400)
        p_layout = QVBoxLayout(painel)
        self.painel = painel

        # Busca
        self.txt_busca = QLineEdit()
        self.txt_busca.setPlaceholderText(
            "Buscar disciplina ou docente... (F2)")
        self.txt_busca.setClearButtonEnabled(True)
        self.txt_busca.textChanged.connect(self.aplicar_filtros)
        p_layout.addWidget(self.txt_busca)

        # Status
        grp_status = QGroupBox("Status")
        st_layout = QVBoxLayout(grp_status)
        self.combo_status = QComboBox()
        self.combo_status.addItem("Todas", "todas")
        self.combo_status.addItem("Sem docente", "sem_docente")
        self.combo_status.addItem("Atribuídas", "atribuida")
        self.combo_status.addItem("Com conflito", "conflito")
        self.combo_status.currentIndexChanged.connect(self.aplicar_filtros)
        st_layout.addWidget(self.combo_status)
        p_layout.addWidget(grp_status)

        # Cursos
        grp_cursos = QGroupBox("Cursos")
        cursos_layout = QVBoxLayout(grp_cursos)

        btn_cursos_row = QHBoxLayout()
        btn_cursos_todos = QPushButton("Todos")
        btn_cursos_limpar = QPushButton("Limpar")
        btn_cursos_todos.clicked.connect(lambda: self._marcar_cursos(True))
        btn_cursos_limpar.clicked.connect(lambda: self._marcar_cursos(False))
        btn_cursos_row.addWidget(btn_cursos_todos)
        btn_cursos_row.addWidget(btn_cursos_limpar)
        cursos_layout.addLayout(btn_cursos_row, 0)

        self.layout_cursos = QVBoxLayout()
        self.layout_cursos.setContentsMargins(4, 4, 4, 4)
        cursos_layout.addLayout(self.layout_cursos)

        p_layout.addWidget(grp_cursos, 0)

        # Ano
        grp_ano = QGroupBox("Ano")
        self.ano_layout = QHBoxLayout(grp_ano)
        p_layout.addWidget(grp_ano)

        # Lista de Docentes
        grp_doc = QGroupBox("Filtrar por docentes")
        doc_layout = QVBoxLayout(grp_doc)

        btn_row = QHBoxLayout()
        btn_todos = QPushButton("Todos")
        btn_limpar = QPushButton("Limpar")
        btn_todos.clicked.connect(lambda: self._marcar_docentes(True))
        btn_limpar.clicked.connect(lambda: self._marcar_docentes(False))
        btn_row.addWidget(btn_todos)
        btn_row.addWidget(btn_limpar)
        doc_layout.addLayout(btn_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.container_docentes = QWidget()
        self.layout_docentes = QVBoxLayout(self.container_docentes)
        self.layout_docentes.setContentsMargins(4, 4, 4, 4)
        self.layout_docentes.setSpacing(2)
        scroll.setWidget(self.container_docentes)
        doc_layout.addWidget(scroll)

        p_layout.addWidget(grp_doc, 1)

        # --- Área Principal ---
        self.schedule_view = ScheduleView(
            self.service, mostrar_docentes=True, colorir_por_ano=False, tipo="distro")
        self.schedule_view.horario_alterado.connect(self._ao_mover_horario)
        self.schedule_view.menu_disciplina_solicitado.connect(
            self._editar_disciplina)
        self.schedule_view.docente_atribuido.connect(
            lambda *_: self.dados_alterados.emit())

        self.schedule_view.disciplina_ctrl_clicada.connect(
            self._editar_disciplina)
        self.schedule_view.vazio_ctrl_clicado.connect(
            self._adicionar_disciplina_no_horario)

        splitter.addWidget(painel)
        splitter.addWidget(self.schedule_view)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([370, 890])

        layout.addWidget(splitter)

    def _limpar_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _reconstruir_checkboxes_cursos(self) -> None:
        tinha_anteriores = bool(self.checks_cursos)
        marcados_antes = {
            curso for curso, cb in self.checks_cursos.items() if cb.isChecked()
        }

        cursos_antes = set(self.checks_cursos.keys())  # salve antes do clear()
        self._limpar_layout(self.layout_cursos)
        self.checks_cursos.clear()

        cursos = sorted({d.curso for d in self.service.disciplinas_distro})
        for curso in cursos:
            cb = QCheckBox(f"{curso}")
            # Se for a primeira carga ou um curso novo, já inicia marcado
            cb.setChecked((not tinha_anteriores) or (
                curso in marcados_antes) or (curso not in cursos_antes))
            cor = self.theme.get_cor_curso(curso)
            cb.setStyleSheet(
                f"QCheckBox {{ color: #222; }} "
                f"QCheckBox::indicator:checked {{ background-color: {cor}; border: 1px solid #444; }}"
            )
            cb.stateChanged.connect(self.aplicar_filtros)
            self.checks_cursos[curso] = cb
            self.layout_cursos.addWidget(cb)

    def _reconstruir_checkboxes_anos(self) -> None:
        tinha_anteriores = bool(self.checks_ano)
        marcados_antes = {
            ano for ano, cb in self.checks_ano.items() if cb.isChecked()
        }
        anos_antes = set(self.checks_ano.keys())  # salve antes do clear()
        self._limpar_layout(self.ano_layout)
        self.checks_ano.clear()

        anos = sorted({d.ano for d in self.service.disciplinas_distro})
        for ano in anos:
            cb = QCheckBox(f"{ano}º")
            cb.setChecked((not tinha_anteriores) or (
                ano in marcados_antes) or (ano not in anos_antes))
            # cor = self.theme.get_cor_ano(ano)
            # cb.setStyleSheet(
            #     f"QCheckBox {{ color: #222; }} "
            #     f"QCheckBox::indicator:checked {{ background-color: {cor}; border: 1px solid #444; }}"
            # )
            cb.stateChanged.connect(self.aplicar_filtros)
            self.checks_ano[ano] = cb
            self.ano_layout.addWidget(cb)

    def _reconstruir_checkboxes_docentes(self) -> None:
        marcados_antes = {
            doc_id for doc_id, cb in self.checks_docentes.items() if cb.isChecked()
        }
        # reaproveitar o limpar layout
        while self.layout_docentes.count():
            item = self.layout_docentes.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.checks_docentes.clear()

        for doc in self.service.docentes:
            cr1 = doc.creditos_atribuidos.get("semestre_1", 0)
            cr2 = doc.creditos_atribuidos.get("semestre_2", 0)
            cr_txt = [f"{int(cr)}" if float(cr).is_integer()
                      else f"{cr:.1f}" for cr in (cr1, cr2)]
            cb = QCheckBox(f"{doc.nome} ({cr_txt[0]} cr / {cr_txt[1]} cr)")

            # Itálico ou Negrito
            fonte = cb.font()
            fonte.setItalic(cr1 == 0 and cr2 == 0)
            fonte.setBold(cr1 > 0 or cr2 > 0)
            cb.setFont(fonte)

            cor = self.theme.get("areas_docentes", getattr(
                doc, "area", ""), "#6B7280")
            cb.setStyleSheet(f"QCheckBox {{ color: {cor}; }}")

            cb.setChecked(doc.id in marcados_antes)
            cb.stateChanged.connect(self.aplicar_filtros)
            self.checks_docentes[doc.id] = cb
            self.layout_docentes.addWidget(cb)
        self.layout_docentes.addStretch()

    def _marcar_docentes(self, marcar: bool) -> None:
        for cb in self.checks_docentes.values():
            cb.blockSignals(True)
            cb.setChecked(marcar)
            cb.blockSignals(False)
        self.aplicar_filtros()

    def _marcar_cursos(self, marcar: bool) -> None:
        for cb in self.checks_cursos.values():
            cb.blockSignals(True)
            cb.setChecked(marcar)
            cb.blockSignals(False)
        self.aplicar_filtros()

    def set_semestre(self, semestre: int) -> None:
        self.semestre_atual = semestre
        self.atualizar()

    def novo(self):
        self._reconstruir_checkboxes_docentes()
        self._reconstruir_checkboxes_anos()
        self._reconstruir_checkboxes_cursos()
        self.aplicar_filtros()

    def atualizar(self) -> None:
        self._reconstruir_checkboxes_docentes()
        self._reconstruir_checkboxes_anos()
        self._reconstruir_checkboxes_cursos()
        self.aplicar_filtros()

    def aplicar_filtros(self) -> None:
        status_filtro = self.combo_status.currentData()
        busca = normalizar_texto(self.txt_busca.text())
        cursos_ativos = {
            s for s, cb in self.checks_cursos.items() if cb.isChecked()}
        anos_ativos = {a for a, cb in self.checks_ano.items()
                       if cb.isChecked()}
        docs_selecionados: Set[str] = {
            d_id for d_id, cb in self.checks_docentes.items() if cb.isChecked()
        }

        conflitantes = self.service.detectar_conflitos_docentes(
            self.semestre_atual)

        filtradas: List[Disciplina] = []
        for d in self.service.disciplinas_distro:
            if d.semestre != self.semestre_atual:
                continue
            # somente disciplinas de responsabilidade do Depto de Matemática
            if normalizar_texto(d.departamento) != "matematica":
                continue
            if d.curso not in cursos_ativos or d.ano not in anos_ativos:
                continue
            if status_filtro == "sem_docente" and d.atribuicoes:
                continue
            if status_filtro == "atribuida" and not d.atribuicoes:
                continue
            if status_filtro == "conflito" and d.id not in conflitantes:
                continue

            if docs_selecionados:
                ids_disc = {a.docente_id for a in d.atribuicoes}
                if not (ids_disc & docs_selecionados):
                    continue

            if busca:
                nomes_doc = " ".join(
                    normalizar_texto(doc.nome)
                    for a in d.atribuicoes
                    if (doc := self.service.get_docente(a.docente_id)) is not None
                )
                alvo = f"{normalizar_texto(d.nome)} {normalizar_texto(d.codigo)} {normalizar_texto(d.departamento)} {nomes_doc}"
                if busca not in alvo:
                    continue

            filtradas.append(d)

        self.schedule_view.renderizar(filtradas, conflitantes)

    def _ao_mover_horario(self, disc_id: str, idx: int, novo_horario: Horario) -> None:
        self.service.atualizar_horario(
            disc_id, idx, novo_horario, origem="distro")
        self.dados_alterados.emit()

    def _editar_disciplina(self, disc: Disciplina, _screen_pos=None) -> None:
        dlg = EditCourseDialog(self.service, disc, self, origem="distro")
        if dlg.exec():
            self.dados_alterados.emit()

    def _adicionar_disciplina_no_horario(self, dia: str, hora: int) -> None:
        dlg = AddCourseDialog(
            self.service,
            parent=self,
            origem="distro",
            semestre_padrao=self.semestre_atual,
            horario_inicial=(dia, hora),
        )
        if dlg.exec():
            self.atualizar()
            self.dados_alterados.emit()
