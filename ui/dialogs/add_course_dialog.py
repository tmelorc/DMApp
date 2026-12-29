from typing import List, Optional, Tuple
import uuid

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
    QSpacerItem,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.models import Atribuicao, Disciplina, Horario
from core.service import DMService, normalizar_texto

DIAS_SEMANA = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
]


class AddCourseDialog(QDialog):
    def __init__(
        self,
        service: DMService,
        parent=None,
        origem: str = "distro",
        semestre_padrao: int = 1,
        horario_inicial: Tuple[str, int] | None = None
    ):
        super().__init__(parent)
        self.service = service
        self.origem = origem
        self.semestre_padrao = semestre_padrao
        self.disciplina_criada: Optional[Disciplina] = None

        rotulo = "Distro" if origem == "distro" else "Grade"
        self.setWindowTitle(f"Nova Disciplina ({rotulo})")
        self.resize(620, 680)

        self._montar_ui()
        if horario_inicial is not None:
            dia, hora = horario_inicial
            self._inserir_linha_horario(
                dia=dia, inicio=hora, fim=min(hora + 2, 24))

    def _montar_ui(self) -> None:

        layout = QVBoxLayout(self)

        # --- Dados básicos ---
        grp_dados = QGroupBox("Dados da Disciplina")
        form = QFormLayout(grp_dados)

        self.txt_nome = QLineEdit()
        self.txt_codigo = QLineEdit()
        self.txt_turma = QLineEdit()

        lista_base = (
            self.service.disciplinas_distro
            if self.origem == "distro"
            else self.service.disciplinas_grade
        )

        # Combo editável para evitar erros de digitação em curso e departamento
        self.combo_curso = QComboBox()
        self.combo_curso.setEditable(True)
        cursos_existentes = sorted({d.curso for d in lista_base if d.curso})
        self.combo_curso.addItems(cursos_existentes)

        self.combo_depto = QComboBox()
        self.combo_depto.setEditable(True)
        deptos_existentes = sorted(
            {d.departamento for d in lista_base if d.departamento}
        )
        if self.origem == "distro" and "Matemática" not in deptos_existentes:
            deptos_existentes.insert(0, "Matemática")
        self.combo_depto.addItems(deptos_existentes)

        self.spin_ano = QSpinBox()
        self.spin_ano.setRange(1, 7)
        self.spin_ano.setValue(1)

        self.combo_sem = QComboBox()
        self.combo_sem.addItem("1º Semestre", 1)
        self.combo_sem.addItem("2º Semestre", 2)
        idx_sem = self.combo_sem.findData(self.semestre_padrao)
        if idx_sem >= 0:
            self.combo_sem.setCurrentIndex(idx_sem)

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

        form.addRow("Nome*:", self.txt_nome)
        form.addRow("Código:", self.txt_codigo)
        form.addRow("Turma:", self.txt_turma)
        form.addRow("Curso*:", self.combo_curso)
        form.addRow("Departamento*:", self.combo_depto)

        row_ano_sem = QHBoxLayout()
        row_ano_sem.addWidget(self.spin_ano)
        row_ano_sem.addStretch(1)
        row_ano_sem.addWidget(QLabel("Semestre:"))
        row_ano_sem.addWidget(self.combo_sem)
        form.addRow("Ano:", row_ano_sem)

        form.addRow("Modalidade:", self.combo_mod)

        row_ch_cred = QHBoxLayout()
        row_ch_cred.addWidget(self.spin_ch)
        row_ch_cred.addStretch(1)
        row_ch_cred.addWidget(QLabel("Créditos:"))
        row_ch_cred.addWidget(self.spin_cred)
        form.addRow("Carga Horária (h):", row_ch_cred)

        layout.addWidget(grp_dados)

        # --- Horários ---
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
        for col in (1, 2, 3):
            self.tabela_horarios.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        h_layout.addWidget(self.tabela_horarios)
        layout.addWidget(grp_hor, 1)

        # --- Docentes Atribuídos (opcional) ---
        grp_doc = QGroupBox("Docentes Atribuídos (opcional)")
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
        for col in (1, 2, 3):
            self.tabela.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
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

        spin_ini.valueChanged.connect(
            lambda v, sf=spin_fim: sf.setMinimum(v + 1))
        spin_fim.setMinimum(spin_ini.value() + 1)

        btn_rem = QPushButton("Remover")
        btn_rem.clicked.connect(lambda: self._remover_linha_horario(btn_rem))
        self.tabela_horarios.setCellWidget(row, 3, btn_rem)

    def _remover_linha_horario(self, btn: QPushButton) -> None:
        for r in range(self.tabela_horarios.rowCount()):
            if self.tabela_horarios.cellWidget(r, 3) is btn:
                self.tabela_horarios.removeRow(r)
                break

    def _adicionar_docente(self) -> None:
        doc_id = self.combo_add_doc.currentData()
        if not doc_id:
            return
        for r in range(self.tabela.rowCount()):
            if self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole) == doc_id:
                return

        doc = self.service.get_docente(doc_id)
        nome = doc.nome if doc else doc_id

        row = self.tabela.rowCount()
        self.tabela.insertRow(row)

        item_nome = QTableWidgetItem(nome)
        item_nome.setData(Qt.ItemDataRole.UserRole, doc_id)
        item_nome.setFlags(item_nome.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.tabela.setItem(row, 0, item_nome)

        spin_ch = QSpinBox()
        spin_ch.setRange(0, 90)
        spin_ch.setSingleStep(15)
        spin_ch.setValue(self.spin_ch.value())
        self.tabela.setCellWidget(row, 2, spin_ch)

        spin_cr = QDoubleSpinBox()
        spin_cr.setRange(0, 6)
        spin_cr.setSingleStep(0.5)
        spin_cr.setDecimals(1)
        spin_cr.setValue(self.spin_cred.value())
        self.tabela.setCellWidget(row, 1, spin_cr)

        btn_rem = QPushButton("Remover")
        btn_rem.clicked.connect(lambda: self._remover_linha_docente(btn_rem))
        self.tabela.setCellWidget(row, 3, btn_rem)

        if self.tabela.rowCount() > 1:
            self._dividir_igualmente()

    def _remover_linha_docente(self, btn: QPushButton) -> None:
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

    def _gerar_id(self, codigo: str, nome: str, turma: str) -> str:
        base = normalizar_texto(codigo or nome).replace(" ", "_")
        if turma:
            base = f"{base}_{normalizar_texto(turma).replace(' ', '_')}"
        base = f"{base}_{self.spin_ano.value()}a_{self.combo_sem.currentData()}s"

        lista = (
            self.service.disciplinas_distro
            if self.origem == "distro"
            else self.service.disciplinas_grade
        )
        ids_existentes = {d.id for d in lista}
        if base not in ids_existentes:
            return base
        return f"{base}_{uuid.uuid4().hex[:6]}"

    def _salvar_e_fechar(self) -> None:
        nome = self.txt_nome.text().strip()
        codigo = self.txt_codigo.text().strip()
        turma = self.txt_turma.text().strip()
        curso = self.combo_curso.currentText().strip()
        depto = self.combo_depto.currentText().strip()

        if not nome:
            QMessageBox.warning(self, "Campo obrigatório",
                                "Informe o nome da disciplina.")
            self.txt_nome.setFocus()
            return
        if not curso:
            QMessageBox.warning(self, "Campo obrigatório",
                                "Informe o curso da disciplina.")
            self.combo_curso.setFocus()
            return
        if not depto:
            QMessageBox.warning(
                self, "Campo obrigatório", "Informe o departamento da disciplina."
            )
            self.combo_depto.setFocus()
            return

        horarios: List[Horario] = []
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
            horarios.append(Horario(dia=dia, inicio=inicio, fim=fim))

        atribuicoes: List[Atribuicao] = []
        for r in range(self.tabela.rowCount()):
            doc_id = self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole)
            cr = self.tabela.cellWidget(r, 1).value()
            ch = self.tabela.cellWidget(r, 2).value()
            atribuicoes.append(
                Atribuicao(docente_id=doc_id, creditos=cr, carga_horaria=ch)
            )

        nova_disc = Disciplina(
            id=self._gerar_id(codigo, nome, turma),
            nome=nome,
            codigo=codigo,
            turma=turma,
            departamento=depto,
            curso=curso,
            ano=self.spin_ano.value(),
            semestre=self.combo_sem.currentData(),
            modalidade=self.combo_mod.currentData(),
            carga_horaria=self.spin_ch.value(),
            creditos=self.spin_cred.value(),
            horarios=horarios,
            atribuicoes=atribuicoes,
        )

        try:
            self.service.adicionar_disciplina(nova_disc, origem=self.origem)
        except ValueError as exc:
            QMessageBox.critical(
                self,
                "Erro ao adicionar disciplina",
                f"Não foi possível salvar a disciplina:\n{exc}",
            )
            return

        self.disciplina_criada = nova_disc
        self.accept()
