# bug: se o curso não é do clássico, não aparece na lista para editar
import copy
import unicodedata
from pathlib import Path
from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut, QBrush, QColor
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.service import DMService
from core.models import Disciplina, Horario
from ui.dialogs.edit_course_dialog import EditCourseDialog
from ui.dialogs.add_course_dialog import AddCourseDialog


DIAS_SEMANA = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
]


def _normalizar(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).casefold()


class DisciplinasEditorDialog(QDialog):
    def __init__(
        self,
        service: DMService,
        # disciplinas: List[Disciplina],
        # parent=None,
        origem: str = "distro",
        titulo: str = "Editor de Disciplinas — DMApp",
    ):
        super().__init__()
        self.setWindowTitle(titulo)
        self.resize(980, 620)

        self.service = service
        self.origem = origem
        self.disciplinas = self.service.disciplinas_distro if self.origem == "distro" else self.service.disciplinas_grade
        self.alterado = False

        # Trabalha em uma cópia para que "Cancelar" descarte tudo
        self._disciplinas = [copy.deepcopy(d)
                             for d in service.disciplinas_grade]
        self._idx_atual: int = -1
        self._carregando_form = False

        # Caminho salvo (usado por "Salvar como...")
        self.caminho_salvo: Path | None = None

        self._montar_ui()
        self._popular_tabela()
        # if self._disciplinas:
        #     self.lista.setCurrentRow(0)

    def _montar_ui(self) -> None:
        # Atalhos
        atalho_busca = QShortcut(QKeySequence("F2"), self)
        atalho_busca.activated.connect(self._focar_busca)

        layout = QVBoxLayout(self)

        # Busca rápida
        self.txt_busca = QLineEdit()
        self.txt_busca.setPlaceholderText(
            "Filtrar por código, nome, curso ou depto, docente... (F2)")
        self.txt_busca.setClearButtonEnabled(True)
        self.txt_busca.textChanged.connect(self._popular_tabela)
        layout.addWidget(self.txt_busca)

        # Tabela com todas as disciplinas da origem
        self.tabela = QTableWidget(0, 7)

        self.tabela.setHorizontalHeaderLabels(
            ["Código", "Nome", "Curso", "Ano", "Sem.", "Depto", "Docente"]
        )
        header = self.tabela.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        # evita que a última coluna estique sozinha
        header.setStretchLastSection(False)

        # Larguras iniciais sugeridas (o usuário pode ajustar qualquer uma)
        larguras_iniciais = [90, 340, 180, 60, 60, 120, 200]
        for col, largura in enumerate(larguras_iniciais):
            self.tabela.setColumnWidth(col, largura)

        self.tabela.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        for col in (0, 2, 3, 4, 5, 6):
            self.tabela.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self.tabela.itemDoubleClicked.connect(
            lambda *_: self._editar_selecionada())

        layout.addWidget(self.tabela, 1)

        # Botões de ação
        btn_row = QHBoxLayout()
        btn_editar = QPushButton("Editar selecionada...")
        btn_editar.clicked.connect(self._editar_selecionada)
        btn_row.addWidget(btn_editar)

        btn_adicionar = QPushButton("Adicionar disciplina")
        btn_adicionar.clicked.connect(self._adicionar_disciplina)
        btn_row.addWidget(btn_adicionar)
        # btn_row.addStretch()

        btn_remover = QPushButton("Remover selecionada")
        btn_remover.clicked.connect(self._remover_disciplina)
        btn_row.addWidget(btn_remover)
        btn_row.addStretch()

        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.accept)
        botoes.clicked.connect(lambda _: self.accept())
        btn_row.addWidget(botoes)

        layout.addLayout(btn_row)

    def old_montar_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- Painel esquerdo: busca + lista ---
        painel_esq = QWidget()
        lay_esq = QVBoxLayout(painel_esq)
        lay_esq.setContentsMargins(0, 0, 0, 0)

        self.txt_busca = QLineEdit()
        self.txt_busca.setPlaceholderText("Filtrar disciplina...")
        self.txt_busca.setClearButtonEnabled(True)
        self.txt_busca.textChanged.connect(self._popular_lista)
        lay_esq.addWidget(self.txt_busca)

        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(self._ao_selecionar_item)
        lay_esq.addWidget(self.lista, 1)

        lay_acoes_lista = QHBoxLayout()
        self.btn_nova = QPushButton("Adicionar")
        self.btn_nova.clicked.connect(self._adicionar_disciplina)
        self.btn_remover = QPushButton("Remover")
        self.btn_remover.clicked.connect(self._remover_disciplina)
        lay_acoes_lista.addWidget(self.btn_nova)
        lay_acoes_lista.addWidget(self.btn_remover)
        lay_esq.addLayout(lay_acoes_lista)

        # --- Painel direito: formulário + horários ---
        painel_dir = QWidget()
        lay_dir = QVBoxLayout(painel_dir)
        form = QFormLayout()

        self.ed_id = QLineEdit()
        self.ed_codigo = QLineEdit()
        self.ed_turma = QLineEdit()
        self.ed_nome = QLineEdit()
        self.ed_curso = QLineEdit()
        self.ed_departamento = QLineEdit()

        self.sp_ano = QSpinBox()
        self.sp_ano.setRange(0, 10)
        self.sp_semestre = QSpinBox()
        self.sp_semestre.setRange(1, 2)

        self.cb_modalidade = QComboBox()
        self.cb_modalidade.addItems(["C", "B", "L"])

        self.sp_ch = QSpinBox()
        self.sp_ch.setRange(0, 500)
        self.sp_ch.setSingleStep(15)

        self.sp_creditos = QDoubleSpinBox()
        self.sp_creditos.setRange(0.0, 30.0)
        self.sp_creditos.setSingleStep(0.5)

        self.cb_status = QComboBox()
        self.cb_status.addItems(["pendente", "atribuida"])

        form.addRow("ID:", self.ed_id)
        form.addRow("Código:", self.ed_codigo)
        form.addRow("Turma:", self.ed_turma)
        form.addRow("Nome:", self.ed_nome)
        form.addRow("Curso:", self.ed_curso)
        form.addRow("Departamento:", self.ed_departamento)
        form.addRow("Ano:", self.sp_ano)
        form.addRow("Semestre:", self.sp_semestre)
        form.addRow("Modalidade:", self.cb_modalidade)
        form.addRow("Carga horária:", self.sp_ch)
        form.addRow("Créditos:", self.sp_creditos)
        form.addRow("Status:", self.cb_status)
        lay_dir.addLayout(form)

        # Mini-tabela de horários
        self.tbl_horarios = QTableWidget(0, 3)
        self.tbl_horarios.setHorizontalHeaderLabels(["Dia", "Início", "Fim"])
        self.tbl_horarios.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        lay_dir.addWidget(self.tbl_horarios, 1)

        lay_hor_btns = QHBoxLayout()
        btn_add_hor = QPushButton("+ Horário")
        btn_add_hor.clicked.connect(self._adicionar_horario)
        btn_rem_hor = QPushButton("- Horário")
        btn_rem_hor.clicked.connect(self._remover_horario)
        lay_hor_btns.addWidget(btn_add_hor)
        lay_hor_btns.addWidget(btn_rem_hor)
        lay_hor_btns.addStretch()
        lay_dir.addLayout(lay_hor_btns)

        splitter.addWidget(painel_esq)
        splitter.addWidget(painel_dir)
        splitter.setSizes([280, 700])
        layout_principal.addWidget(splitter, 1)

        # --- Rodapé ---
        lay_rodape = QHBoxLayout()
        lay_rodape.addStretch()

        btn_salvar_como = QPushButton("Salvar como...")
        btn_salvar_como.clicked.connect(self._salvar_como)
        btn_salvar = QPushButton("OK")
        btn_salvar.setDefault(True)
        btn_salvar.clicked.connect(self._salvar)
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)

        lay_rodape.addWidget(btn_salvar_como)
        lay_rodape.addWidget(btn_salvar)
        lay_rodape.addWidget(btn_cancelar)
        layout_principal.addLayout(lay_rodape)

    def _popular_tabela(self) -> None:
        self.tabela.setSortingEnabled(False)

        busca = _normalizar(self.txt_busca.text())
        self.tabela.setRowCount(0)

        for d in sorted(
                self.disciplinas,
                key=lambda d: (_normalizar(d.curso),
                               _normalizar(d.nome)),
        ):
            nomes_docentes = [
                doc.nome if (doc := self.service.get_docente(
                    a.docente_id)) else a.docente_id
                for a in d.atribuicoes
            ]
            docentes_txt = ", ".join(nomes_docentes) if nomes_docentes else "—"

            if busca:
                alvo = _normalizar(
                    f"{d.codigo} {d.nome} {d.curso} {d.departamento}"
                )
                if busca not in alvo:
                    continue

            row = self.tabela.rowCount()
            self.tabela.insertRow(row)

            valores = [
                d.codigo,
                d.nome,
                d.curso,
                f"{d.ano}º",
                f"{d.semestre}º",
                d.departamento,
                docentes_txt
            ]

            texto = QBrush(QColor("#111111"))
            if self.origem == "grade":
                cor = QBrush(
                    QColor(self.service.theme.get_cor_ano(d.ano)).lighter(130))
                texto = QBrush(
                    QColor(self.service.theme.get_cor_ano(d.ano)).darker(180))
            if self.origem == "distro":
                cor = QBrush(
                    QColor(self.service.theme.get_cor_curso(d.curso)).lighter(130))
                texto = QBrush(
                    QColor(self.service.theme.get_cor_curso(d.curso)).darker(180))

            for col, val in enumerate(valores):
                item = QTableWidgetItem(str(val))
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, d)
                self.tabela.setItem(row, col, item)
                if item is not None:
                    item.setBackground(cor)
                    item.setForeground(texto)

        self.tabela.setSortingEnabled(True)

    def _popular_lista(self) -> None:
        filtro = self.txt_busca.text().strip().lower()
        idx_antes = self._idx_atual
        self.lista.blockSignals(True)
        self.lista.clear()

        disciplinas_ordenadas = sorted(
            enumerate(self._disciplinas),
            key=lambda par: _normalizar(par[1].nome),
        )

        row_para_selecionar = -1
        for i, d in disciplinas_ordenadas:
            rotulo = f"{d.nome} ({d.ano}º/{d.semestre}º)"
            if filtro and filtro not in rotulo.lower() and filtro not in d.id.lower():
                continue
            item = QListWidgetItem(rotulo)
            item.setData(Qt.ItemDataRole.UserRole, i)
            self.lista.addItem(item)
            if i == idx_antes:
                row_para_selecionar = self.lista.count() - 1

        if row_para_selecionar >= 0:
            self.lista.setCurrentRow(row_para_selecionar)
        self.lista.blockSignals(False)

    def _salvar_form_na_atual(self) -> None:
        if self._carregando_form or not (0 <= self._idx_atual < len(self._disciplinas)):
            return
        d = self._disciplinas[self._idx_atual]
        d.id = self.ed_id.text().strip()
        d.codigo = self.ed_codigo.text().strip()
        d.turma = self.ed_turma.text().strip()
        d.nome = self.ed_nome.text().strip()
        d.curso = self.ed_curso.text().strip()
        d.departamento = self.ed_departamento.text().strip()
        d.ano = self.sp_ano.value()
        d.semestre = self.sp_semestre.value()
        d.modalidade = self.cb_modalidade.currentText()
        d.carga_horaria = self.sp_ch.value()
        d.creditos = self.sp_creditos.value()
        d.status = self.cb_status.currentText()

        novos_horarios = []
        for row in range(self.tbl_horarios.rowCount()):
            cb_dia = self.tbl_horarios.cellWidget(row, 0)
            # dia_item = self.tbl_horarios.item(row, 0)
            sp_inicio = self.tbl_horarios.cellWidget(row, 1)
            sp_fim = self.tbl_horarios.cellWidget(row, 2)
            if not cb_dia or not sp_inicio or not sp_fim:
                continue
            try:
                novos_horarios.append(
                    Horario(
                        dia=cb_dia.currentText(),
                        inicio=sp_inicio.value(),
                        fim=sp_fim.value(),
                    )
                )
            except ValueError:
                pass
        d.horarios = novos_horarios

    def _ao_selecionar_item(self, row: int) -> None:
        self._salvar_form_na_atual()
        item = self.lista.item(row)
        if item is None:
            self._idx_atual = -1
            return

        self._idx_atual = item.data(Qt.ItemDataRole.UserRole)
        d = self._disciplinas[self._idx_atual]

        self._carregando_form = True
        self.ed_id.setText(d.id)
        self.ed_codigo.setText(d.codigo)
        self.ed_turma.setText(d.turma)
        self.ed_nome.setText(d.nome)
        self.ed_curso.setText(d.curso)
        self.ed_departamento.setText(d.departamento)
        self.sp_ano.setValue(d.ano)
        self.sp_semestre.setValue(d.semestre)
        self.cb_modalidade.setCurrentText(d.modalidade)
        self.sp_ch.setValue(d.carga_horaria)
        self.sp_creditos.setValue(d.creditos)
        self.cb_status.setCurrentText(d.status)

        self.tbl_horarios.setRowCount(len(d.horarios))
        for i, h in enumerate(d.horarios):
            self._inserir_linha_horario(i, str(h.dia), h.inicio, h.fim)
            # self.tbl_horarios.setItem(i, 0, QTableWidgetItem(str(h.dia)))
            # self.tbl_horarios.setItem(i, 1, QTableWidgetItem(str(h.inicio)))
            # self.tbl_horarios.setItem(i, 2, QTableWidgetItem(str(h.fim)))
        self._carregando_form = False

    def _adicionar_horario(self) -> None:
        row = self.tbl_horarios.rowCount()
        self.tbl_horarios.insertRow(row)
        self._inserir_linha_horario(row)

    def _remover_horario(self) -> None:
        row = self.tbl_horarios.currentRow()
        if row >= 0:
            self.tbl_horarios.removeRow(row)

    def _adicionar_disciplina(self) -> None:
        dlg = AddCourseDialog(self.service, self, origem=self.origem)
        if dlg.exec():
            self.alterado = True
            self._popular_tabela()

    def _remover_disciplina(self) -> None:
        row = self.tabela.currentRow()
        if row < 0:
            QMessageBox.information(
                self,
                "Nenhuma seleção",
                "Selecione uma disciplina na tabela para remover.",
            )
            return

        item = self.tabela.item(row, 0)
        disc: Disciplina = item.data(Qt.ItemDataRole.UserRole)

        resposta = QMessageBox.question(
            self,
            "Remover disciplina",
            f"Tem certeza que deseja remover '{disc.nome} - {disc.curso}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return

        self.service.remover_disciplina(disc.id, origem=self.origem)
        self.alterado = True
        self._popular_tabela()

    def old_adicionar_disciplina(self) -> None:
        self._salvar_form_na_atual()

        ids_existentes = {d.id for d in self._disciplinas}
        n = len(self._disciplinas) + 1
        novo_id = f"nova_disciplina_{n}"
        while novo_id in ids_existentes:
            n += 1
            novo_id = f"nova_disciplina_{n}"

        nova = Disciplina(
            id=novo_id,
            codigo="",
            turma="A",
            nome="Nova Disciplina",
            curso="",
            departamento="",
            ano=1,
            semestre=1,
            modalidade="C",
            carga_horaria=60,
            creditos=4.0,
            atribuicoes=[],
            status="pendente",
            horarios=[],
        )
        self._disciplinas.append(nova)

        novo_idx = len(self._disciplinas) - 1
        self.txt_busca.blockSignals(True)
        self.txt_busca.clear()
        self.txt_busca.blockSignals(False)

        self._idx_atual = -1
        self._popular_lista()
        # Encontra e seleciona exatamente a linha da nova disciplina
        for row in range(self.lista.count()):
            if self.lista.item(row).data(Qt.ItemDataRole.UserRole) == novo_idx:
                self.lista.setCurrentRow(row)
                self._ao_selecionar_item(row)
                break

        self.ed_nome.setFocus()
        self.ed_nome.selectAll()

        # self._ao_selecionar_item(self.lista.currentRow())
        # self.ed_nome.setFocus()
        # self.ed_nome.selectAll()

    def old_remover_disciplina(self) -> None:
        if not (0 <= self._idx_atual < len(self._disciplinas)):
            return
        d = self._disciplinas[self._idx_atual]
        resp = QMessageBox.question(
            self,
            "Remover disciplina",
            f"Remover '{d.nome}' da grade?",
        )
        if resp != QMessageBox.StandardButton.Yes:
            return
        self._disciplinas.pop(self._idx_atual)
        self._idx_atual = -1
        self._popular_lista()
        if self.lista.count() > 0:
            self.lista.setCurrentRow(0)

    def _salvar(self) -> None:
        self._salvar_form_na_atual()
        self.service.disciplinas_grade = self._disciplinas
        self.service.dirty_grade = True
        self.accept()

    def _salvar_como(self) -> None:
        self._salvar_form_na_atual()
        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Grade como...",
            str(self.service.repo.grade_path),
            "Arquivos JSON (*.json)",
        )
        if not caminho:
            return

        if not caminho.lower().endswith(".json"):
            caminho += ".json"

        destino = Path(caminho)
        try:
            self.service.repo.salvar_disciplinas(
                self._disciplinas, path=destino, tipo="grade")
            self.service.disciplinas_grade = self._disciplinas
            self.service.repo.grade_path = destino
            self.service.dirty_grade = False
            self.caminho_salvo = destino
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao salvar arquivo",
                f"Não foi possível salvar o arquivo:\n{exc}",
            )
            return

        self.accept()

    def _inserir_linha_horario(
        self, row: int, dia: str = "segunda-feira", inicio: int = 8, fim: int = 10
    ) -> None:
        cb_dia = QComboBox()
        cb_dia.addItems(DIAS_SEMANA)
        if dia in DIAS_SEMANA:
            cb_dia.setCurrentText(dia)

        sp_inicio = QSpinBox()
        sp_inicio.setRange(7, 22)
        sp_inicio.setSuffix("h")
        sp_inicio.setValue(int(inicio))

        sp_fim = QSpinBox()
        sp_fim.setRange(8, 23)
        sp_fim.setSuffix("h")
        sp_fim.setValue(int(fim))

        # Garante que fim > inicio automaticamente
        def _ajustar_limites() -> None:
            if sp_fim.value() <= sp_inicio.value():
                sp_fim.setValue(min(23, sp_inicio.value() + 1))

        sp_inicio.valueChanged.connect(_ajustar_limites)
        sp_fim.valueChanged.connect(_ajustar_limites)

        self.tbl_horarios.setCellWidget(row, 0, cb_dia)
        self.tbl_horarios.setCellWidget(row, 1, sp_inicio)
        self.tbl_horarios.setCellWidget(row, 2, sp_fim)

    def _editar_selecionada(self) -> None:
        row = self.tabela.currentRow()
        if row < 0:
            return
        disc: Disciplina = self.tabela.item(
            row, 0).data(Qt.ItemDataRole.UserRole)
        dlg = EditCourseDialog(self.service, disc, self, origem=self.origem)
        if dlg.exec():
            self.alterado = True
            self._popular_tabela()

    def _focar_busca(self) -> None:
        self.txt_busca.setFocus()
        self.txt_busca.selectAll()
