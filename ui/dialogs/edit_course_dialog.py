# bug: ao apertar tab, fica circular nos dias da semana, não avança
# Atenção: ao salvar a edição, se mudar o depto, a disc some da distro pois a distro só exibe depto de matemática
from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.models import Atribuicao, Disciplina, Horario
from core.service import DMService

DIAS_SEMANA = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
]


class EditCourseDialog(QDialog):
    def __init__(
        self,
        service: DMService,
        disciplina: Disciplina,
        parent=None,
        origem: str = "distro"
    ):
        super().__init__(parent)
        self.service = service
        self.disciplina = disciplina
        self.origem = origem

        self.setWindowTitle(f"Editar Disciplina — {disciplina.nome}")
        self.resize(620, 680)

        self._montar_ui()
        self._carregar_dados()

    def _montar_ui(self) -> None:
        layout = QVBoxLayout(self)

        # --- Dados básicos da disciplina ---
        grp_dados = QGroupBox("Dados da Disciplina")
        form = QFormLayout(grp_dados)

        self.txt_nome = QLineEdit()
        self.txt_codigo = QLineEdit()
        self.txt_curso = QLineEdit()
        self.txt_depto = QLineEdit()

        self.spin_ano = QSpinBox()
        self.spin_ano.setRange(1, 6)

        self.combo_sem = QComboBox()
        self.combo_sem.addItem("1º Semestre", 1)
        self.combo_sem.addItem("2º Semestre", 2)

        self.combo_mod = QComboBox()
        for sigla, nome in self.service.modalidades.items():
            self.combo_mod.addItem(f"{nome} ({sigla})", sigla)

        self.spin_ch = QSpinBox()
        self.spin_ch.setRange(0, 90)
        self.spin_ch.setSingleStep(15)
        self.spin_ch.setValue(60)

        self.spin_cred = QDoubleSpinBox()
        self.spin_cred.setRange(0, 6)
        self.spin_cred.setSingleStep(0.5)
        self.spin_cred.setDecimals(1)
        self.spin_cred.setValue(4)

        form.addRow("Nome:", self.txt_nome)
        form.addRow("Código:", self.txt_codigo)
        form.addRow("Curso:", self.txt_curso)
        form.addRow("Departamento:", self.txt_depto)
        # self.txt_depto.setEnabled(self.origem == "grade")

        row_ano_sem = QHBoxLayout()
        row_ano_sem.addWidget(self.spin_ano)
        row_ano_sem.addWidget(QLabel("Semestre:"))
        row_ano_sem.addWidget(self.combo_sem)
        form.addRow("Ano:", row_ano_sem)

        form.addRow("Modalidade:", self.combo_mod)

        row_ch_cred = QHBoxLayout()
        row_ch_cred.addWidget(self.spin_ch)
        row_ch_cred.addWidget(QLabel("Créditos:"))
        row_ch_cred.addWidget(self.spin_cred)
        form.addRow("Carga Horária (h):", row_ch_cred)

        layout.addWidget(grp_dados)

        # --- Horários da disciplina ---
        grp_hor = QGroupBox("Horários")
        h_layout = QVBoxLayout(grp_hor)

        add_h_row = QHBoxLayout()
        btn_add_hor = QPushButton("Adicionar horário")
        btn_add_hor.clicked.connect(lambda: self._inserir_linha_horario())
        add_h_row.addStretch(1)
        add_h_row.addWidget(btn_add_hor)
        h_layout.addLayout(add_h_row)

        self.tabela_horarios = QTableWidget(0, 4)
        self.tabela_horarios.setHorizontalHeaderLabels(
            ["Dia", "Início (h)", "Fim (h)", ""]
        )
        self.tabela_horarios.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.tabela_horarios.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tabela_horarios.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tabela_horarios.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        h_layout.addWidget(self.tabela_horarios)

        layout.addWidget(grp_hor, 1)

        # --- Atribuições de docentes ---
        grp_doc = QGroupBox("Docentes Atribuídos")
        d_layout = QVBoxLayout(grp_doc)

        add_row = QHBoxLayout()
        self.combo_add_doc = QComboBox()
        for doc in self.service.docentes:
            self.combo_add_doc.addItem(doc.nome, doc.id)
        btn_add = QPushButton("Adicionar docente")
        btn_add.clicked.connect(self._adicionar_docente)
        btn_dividir = QPushButton("Dividir igualmente")
        btn_dividir.clicked.connect(self._dividir_igualmente)
        add_row.addWidget(self.combo_add_doc, 1)
        add_row.addWidget(btn_add)
        add_row.addWidget(btn_dividir)
        d_layout.addLayout(add_row)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(
            ["Docente", "Créditos", "Carga Horária (h)", ""]
        )
        self.tabela.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.tabela.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tabela.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tabela.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        d_layout.addWidget(self.tabela)

        layout.addWidget(grp_doc, 1)

        # --- Botões Salvar / Cancelar ---
        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        botoes.accepted.connect(self._salvar_e_fechar)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def _carregar_dados(self) -> None:
        d = self.disciplina
        self.txt_nome.setText(d.nome)
        self.txt_codigo.setText(d.codigo)
        self.txt_curso.setText(d.curso)
        self.txt_depto.setText(d.departamento)
        self.spin_ano.setValue(d.ano)
        idx_sem = self.combo_sem.findData(d.semestre)
        if idx_sem >= 0:
            self.combo_sem.setCurrentIndex(idx_sem)
        idx_mod = self.combo_mod.findData(d.modalidade)
        if idx_mod >= 0:
            self.combo_mod.setCurrentIndex(idx_mod)
        self.spin_ch.setValue(d.carga_horaria)
        self.spin_cred.setValue(d.creditos)

        for hor in d.horarios:
            self._inserir_linha_horario(hor.dia, hor.inicio, hor.fim)

        for attr in d.atribuicoes:
            self._inserir_linha_tabela(
                attr.docente_id, attr.creditos, attr.carga_horaria
            )

    def _inserir_linha_horario(
        self, dia: str = "segunda-feira", inicio: int = 8, fim: int = 10
    ) -> None:
        row = self.tabela_horarios.rowCount()
        self.tabela_horarios.insertRow(row)

        combo_dia = QComboBox()
        dias = getattr(self.service, "dias_semana", None) or DIAS_SEMANA
        combo_dia.addItems(dias)
        idx = combo_dia.findText(dia)
        if idx >= 0:
            combo_dia.setCurrentIndex(idx)
        self.tabela_horarios.setCellWidget(row, 0, combo_dia)

        spin_ini = QSpinBox()
        spin_ini.setRange(7, 23)
        spin_ini.setValue(int(inicio))
        self.tabela_horarios.setCellWidget(row, 1, spin_ini)

        spin_fim = QSpinBox()
        spin_fim.setRange(8, 24)
        spin_fim.setValue(int(fim))
        self.tabela_horarios.setCellWidget(row, 2, spin_fim)

        # Garante que o horário de fim seja sempre maior que o de início
        spin_ini.valueChanged.connect(
            lambda v, sf=spin_fim: sf.setMinimum(v + 1)
        )
        spin_fim.setMinimum(spin_ini.value() + 1)

        btn_rem = QPushButton("Remover")
        btn_rem.clicked.connect(lambda: self._remover_linha_horario(btn_rem))
        self.tabela_horarios.setCellWidget(row, 3, btn_rem)

    def _remover_linha_horario(self, btn: QPushButton) -> None:
        for r in range(self.tabela_horarios.rowCount()):
            if self.tabela_horarios.cellWidget(r, 3) is btn:
                self.tabela_horarios.removeRow(r)
                break

    def _inserir_linha_tabela(
        self, doc_id: str, creditos: float, carga_horaria: int
    ) -> None:
        doc = self.service.get_docente(doc_id)
        nome = doc.nome if doc else doc_id

        row = self.tabela.rowCount()
        self.tabela.insertRow(row)

        item_nome = QTableWidgetItem(nome)
        item_nome.setData(Qt.ItemDataRole.UserRole, doc_id)
        item_nome.setFlags(item_nome.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.tabela.setItem(row, 0, item_nome)

        spin_cr = QDoubleSpinBox()
        spin_cr.setRange(0, 6)
        spin_cr.setSingleStep(0.5)
        spin_cr.setDecimals(1)
        spin_cr.setValue(creditos)
        self.tabela.setCellWidget(row, 1, spin_cr)

        spin_ch = QSpinBox()
        spin_ch.setRange(0, 90)
        spin_ch.setSingleStep(15)
        spin_ch.setValue(carga_horaria)
        self.tabela.setCellWidget(row, 2, spin_ch)

        btn_rem = QPushButton("Remover")
        btn_rem.clicked.connect(lambda: self._remover_linha(btn_rem))
        self.tabela.setCellWidget(row, 3, btn_rem)

    def _adicionar_docente(self) -> None:
        doc_id = self.combo_add_doc.currentData()
        if not doc_id:
            return
        # Evita duplicar o mesmo docente na mesma disciplina
        for r in range(self.tabela.rowCount()):
            if self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole) == doc_id:
                return
        self._inserir_linha_tabela(
            doc_id, self.spin_cred.value(), self.spin_ch.value()
        )
        if self.tabela.rowCount() > 1:
            self._dividir_igualmente()

    def _remover_linha(self, btn: QPushButton) -> None:
        for r in range(self.tabela.rowCount()):
            if self.tabela.cellWidget(r, 3) is btn:
                self.tabela.removeRow(r)
                break

    def _dividir_igualmente(self) -> None:
        n = self.tabela.rowCount()
        if n == 0:
            return
        cr_cada = round(self.spin_cred.value() / n, 1)
        ch_cada = self.spin_ch.value() // n
        for r in range(n):
            self.tabela.cellWidget(r, 1).setValue(cr_cada)
            self.tabela.cellWidget(r, 2).setValue(ch_cada)

    def _salvar_e_fechar(self) -> None:
        d = self.disciplina

        # 1. Coleta e prepara os novos valores sem mutar `d` ainda
        novos_horarios: List[Horario] = []
        for r in range(self.tabela_horarios.rowCount()):
            dia = self.tabela_horarios.cellWidget(r, 0).currentText()
            inicio = self.tabela_horarios.cellWidget(r, 1).value()
            fim = self.tabela_horarios.cellWidget(r, 2).value()
            if fim <= inicio:
                QMessageBox.warning(
                    self,
                    "Horário inválido",
                    f"Na linha {r + 1}, o horário de fim deve ser maior que o de início.",
                )
                return
            novos_horarios.append(Horario(dia=dia, inicio=inicio, fim=fim))

        novas_atribuicoes: List[Atribuicao] = []
        for r in range(self.tabela.rowCount()):
            doc_id = self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole)
            cr = self.tabela.cellWidget(r, 1).value()
            ch = self.tabela.cellWidget(r, 2).value()
            novas_atribuicoes.append(
                Atribuicao(docente_id=doc_id, creditos=cr, carga_horaria=ch)
            )

        # 2. Atualiza as atribuições via serviço primeiro (valida ID/origem e marca dirty_*)
        try:
            self.service.definir_atribuicoes(
                d.id, novas_atribuicoes, origem=self.origem
            )
        except ValueError as exc:
            QMessageBox.critical(
                self,
                "Erro ao salvar atribuições",
                f"Não foi possível salvar as alterações:\n{exc}",
            )
            return

        # 3. Só altera os demais campos de `d` depois que o serviço aceitou
        d.nome = self.txt_nome.text().strip() or d.nome
        d.codigo = self.txt_codigo.text().strip()
        d.curso = self.txt_curso.text().strip()
        d.departamento = self.txt_depto.text().strip() or d.departamento
        d.ano = self.spin_ano.value()
        d.semestre = self.combo_sem.currentData()
        d.modalidade = self.combo_mod.currentData()
        d.carga_horaria = self.spin_ch.value()
        d.creditos = self.spin_cred.value()
        d.horarios = novos_horarios

        self.accept()

        # novos_horarios: List[Horario] = []
        # for r in range(self.tabela_horarios.rowCount()):
        #     dia = self.tabela_horarios.cellWidget(r, 0).currentText()
        #     inicio = self.tabela_horarios.cellWidget(r, 1).value()
        #     fim = self.tabela_horarios.cellWidget(r, 2).value()
        #     novos_horarios.append(Horario(dia=dia, inicio=inicio, fim=fim))
        # d.horarios = novos_horarios

        # novas_atribuicoes: List[Atribuicao] = []
        # for r in range(self.tabela.rowCount()):
        #     doc_id = self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole)
        #     cr = self.tabela.cellWidget(r, 1).value()
        #     ch = self.tabela.cellWidget(r, 2).value()
        #     novas_atribuicoes.append(
        #         Atribuicao(docente_id=doc_id, creditos=cr, carga_horaria=ch)
        #     )

        # self.service.definir_atribuicoes(
        # d.id, novas_atribuicoes, origem=self.origem)
        # self.service.dirty_distro = True
