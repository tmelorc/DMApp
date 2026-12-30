"""Aba de gerenciamento de docentes (listagem, busca, filtros e edição)."""

from PyQt6.QtCore import Qt, QEvent
from PyQt6.QtGui import QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


from core.models import Docente
from core.service import DMService, normalizar_texto
from ui.widgets.resumo_docentes import ResumoDocentes


class DocenteDialog(QDialog):
    """Formulário de inclusão e edição. Não altera o docente recebido."""

    def __init__(self, docente: Docente | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar docente" if docente else "Novo docente")
        self.setMinimumWidth(650)
        self.setMinimumHeight(400)
        form = QFormLayout(self)

        self.ed_nome = QLineEdit(docente.nome if docente else "")
        self.ed_email = QLineEdit(docente.email if docente else "")
        self.ed_depto = QLineEdit(
            docente.departamento if docente else "Matemática")
        self.ed_area = QLineEdit(docente.area if docente else "")
        self.chk_ativo = QCheckBox("Ativo")
        self.chk_ativo.setChecked(docente.ativo if docente else True)
        self.sp_min = self._criar_spin(
            docente.carga_minima_creditos if docente else None)
        self.sp_max = self._criar_spin(
            docente.carga_maxima_creditos if docente else None)
        self.ed_obs = QPlainTextEdit(docente.observacoes if docente else "")
        self.ed_atr = QPlainTextEdit()
        if docente:
            atribuicoes = ["Disciplina - Curso - Créditos - Semestre\n"]
            atribuicoes += [
                " - ".join([disc.nome, disc.curso,
                            str(disc.creditos), str(disc.semestre)])
                for disc_id in docente.disciplinas_atribuidas
                if (disc := parent.service.get_disciplina(disc_id)) is not None
            ]
            txt = "\n".join(atribuicoes)
            self.ed_atr.setPlainText(txt)
            self.ed_atr.setReadOnly(True)

        form.addRow("Nome*", self.ed_nome)
        form.addRow("E-mail*", self.ed_email)
        form.addRow("Departamento", self.ed_depto)
        form.addRow("Área", self.ed_area)
        form.addRow("", self.chk_ativo)
        form.addRow("Carga mínima (créditos)", self.sp_min)
        form.addRow("Carga máxima (créditos)", self.sp_max)
        form.addRow("Atribuições", self.ed_atr)
        form.addRow("Observações", self.ed_obs)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        form.addRow(botoes)

    @staticmethod
    def _criar_spin(valor: float | None) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(0, 99)
        spin.setDecimals(1)
        spin.setSpecialValueText("Não definida")  # exibido quando é 0
        spin.setValue(valor or 0)
        return spin

    def dados(self) -> dict:
        return {
            "nome": self.ed_nome.text().strip(),
            "email": self.ed_email.text().strip(),
            "departamento": self.ed_depto.text().strip(),
            "area": self.ed_area.text().strip(),
            "ativo": self.chk_ativo.isChecked(),
            "carga_minima_creditos": self.sp_min.value() or None,
            "carga_maxima_creditos": self.sp_max.value() or None,
            "observacoes": self.ed_obs.toPlainText().strip(),
        }

    def accept(self) -> None:
        d = self.dados()
        minimo = d["carga_minima_creditos"]
        maximo = d["carga_maxima_creditos"]
        if not d["nome"] or not d["email"]:
            erro = "Preencha o nome e o e-mail."
        elif minimo and maximo and minimo > maximo:
            erro = "A carga mínima não pode ser maior que a máxima."
        else:
            super().accept()
            return
        QMessageBox.warning(self, "Dados inválidos", erro)


class ItemOrdenavel(QTableWidgetItem):
    """Ordena textos ignorando acentos e maiúsculas."""

    def __lt__(self, outro) -> bool:
        a = self.data(Qt.ItemDataRole.DisplayRole)
        b = outro.data(Qt.ItemDataRole.DisplayRole)
        if isinstance(a, str) and isinstance(b, str):
            return normalizar_texto(a) < normalizar_texto(b)
        return super().__lt__(outro)  # números


class DocentesTab(QWidget):
    COLUNAS = [
        "Nome", "E-mail", "Área", "Departamento",
        "Ativo", "Créd. 1º", "Créd. 2º", "Total",
    ]

    def __init__(self, service: DMService, parent=None):
        super().__init__(parent)
        self.service = service
        self._criar_interface()
        self.atualizar()

    def eventFilter(self, obj, event) -> bool:
        if obj is self.txt_busca and event.type() == QEvent.Type.FocusIn:
            self.limpar_selecao()
        elif (obj is self.tabela.viewport()
              and event.type() == QEvent.Type.MouseButtonPress
              and not self.tabela.indexAt(event.position().toPoint()).isValid()):
            self.limpar_selecao()
        return super().eventFilter(obj, event)

    def limpar_selecao(self) -> None:
        self.tabela.clearSelection()
        self.tabela.setCurrentCell(-1, -1)  # nenhuma célula atual
    # ---------- interface ----------

    def _criar_interface(self) -> None:
        layout = QHBoxLayout(self)
        layout.addWidget(self._criar_painel())
        layout.addWidget(self._criar_tabela(), 1)

        self.txt_busca.installEventFilter(self)
        self.tabela.viewport().installEventFilter(self)

        atalho_esc = QShortcut(QKeySequence("Escape"), self)
        atalho_esc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        atalho_esc.activated.connect(self.limpar_selecao)

    def _criar_painel(self) -> QWidget:
        painel = QWidget()
        painel.setFixedWidth(350)
        layout = QVBoxLayout(painel)
        self.painel = painel

        # layout.addWidget(QLabel("Busca (F2)"))
        self.txt_busca = QLineEdit()
        self.txt_busca.setPlaceholderText("Buscar nome ou e-mail... (F2)")
        self.txt_busca.setClearButtonEnabled(True)
        self.txt_busca.textChanged.connect(self.aplicar_filtros)
        layout.addWidget(self.txt_busca)

        layout.addWidget(QLabel("Áreas"))
        self.cb_area = QComboBox()
        self.cb_area.currentIndexChanged.connect(self.aplicar_filtros)
        layout.addWidget(self.cb_area)

        self.chk_ativos = QCheckBox("Somente ativos")
        self.chk_ativos.toggled.connect(self.aplicar_filtros)
        layout.addWidget(self.chk_ativos)

        layout.addSpacing(16)
        for texto, acao in (
            ("Novo docente...", self.novo_docente),
            ("Editar...", self.editar_docente),
            ("Ativar / desativar", self.alternar_ativo),
            ("Remover", self.remover_docente),
        ):
            botao = QPushButton(texto)
            botao.clicked.connect(lambda _, f=acao: f())
            layout.addWidget(botao)

        self.btn_baixar = QPushButton("Baixar docentes.json do servidor")
        self.btn_baixar.clicked.connect(lambda _: self.baixar_original())
        layout.addWidget(self.btn_baixar)

        layout.addStretch(1)
        self.resumo_painel = ResumoDocentes(self.service.theme)
        layout.addWidget(self.resumo_painel, 3)

        return painel

    def _criar_tabela(self) -> QTableWidget:
        self.tabela = QTableWidget(0, len(self.COLUNAS))
        self.tabela.setHorizontalHeaderLabels(self.COLUNAS)
        self.tabela.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.cellDoubleClicked.connect(
            lambda *_: self.editar_docente())
        self.tabela.verticalHeader().setVisible(False)
        cabecalho = self.tabela.horizontalHeader()
        cabecalho.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents)
        cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        cabecalho.setSortIndicator(0, Qt.SortOrder.AscendingOrder)

        fonte = self.tabela.font()
        fonte.setPointSize(12)
        self.tabela.setFont(fonte)
        self.tabela.horizontalHeader().setFont(fonte)
        self.tabela.verticalHeader().setDefaultSectionSize(32)

        return self.tabela

    # ---------- ações ----------
    def _selecionado(self) -> Docente | None:
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas or self.tabela.isRowHidden(linhas[0].row()):
            QMessageBox.information(
                self, "Docentes", "Selecione um docente na lista.")
            return None
        item = self.tabela.item(linhas[0].row(), 0)
        return self.service.get_docente(item.data(Qt.ItemDataRole.UserRole))

    def novo_docente(self) -> None:
        dlg = DocenteDialog(parent=self)
        if dlg.exec():
            self._aplicar(lambda: self.service.adicionar_docente(dlg.dados()))

    def editar_docente(self) -> None:
        doc = self._selecionado()
        if doc is None:
            return
        dlg = DocenteDialog(doc, self)
        if dlg.exec():
            self._aplicar(
                lambda: self.service.atualizar_docente(doc.id, dlg.dados()))

    def alternar_ativo(self) -> None:
        doc = self._selecionado()
        if doc is not None:
            self._aplicar(lambda: self.service.atualizar_docente(
                doc.id, {"ativo": not doc.ativo}))

    def remover_docente(self) -> None:
        doc = self._selecionado()
        if doc is None:
            return
        resp = QMessageBox.question(
            self, "Remover docente",
            f"Remover {doc.nome}?\n\nOutras distribuições salvas podem "
            "usar este docente. Na dúvida, prefira desativar.")
        if resp == QMessageBox.StandardButton.Yes:
            self._aplicar(lambda: self.service.remover_docente(doc.id))

    def baixar_original(self) -> None:
        resp = QMessageBox.question(
            self, "Baixar do servidor",
            "O docentes.json local e as alterações não salvas de docentes "
            "serão substituídos. Uma cópia .bak do arquivo será mantida."
            "\n\nContinuar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if resp != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.restaurar_docentes()
        except Exception as exc:
            QMessageBox.critical(
                self, "Erro ao baixar",
                f"Não foi possível baixar o arquivo:\n{exc}")
            return
        self.window().atualizar_tudo()
        QMessageBox.information(self, "Servidor", "Docentes restaurados.")

    def _aplicar(self, operacao) -> None:
        try:
            operacao()
        except ValueError as exc:
            QMessageBox.warning(self, "Docentes", str(exc))
            return
        self.window().atualizar_tudo()  # atualiza também as outras abas

    # ---------- dados ----------
    def atualizar(self) -> None:
        """Recarrega a lista a partir de service.docentes."""
        self._atualizar_areas()

        tema = self.service.theme
        cor_padrao = tema.get("areas_docentes", "padrao", "#222222")

        # Ordenação desligada durante o preenchimento, para não misturar linhas
        self.tabela.setSortingEnabled(False)
        self.tabela.setRowCount(len(self.service.docentes))

        for linha, doc in enumerate(self.service.docentes):
            creditos = doc.creditos_atribuidos
            valores = [
                doc.nome,
                doc.email,
                doc.area,
                doc.departamento,
                "Sim" if doc.ativo else "Não",
                creditos.get("semestre_1", 0),
                creditos.get("semestre_2", 0),
                creditos.get("total", 0),
            ]
            for coluna, valor in enumerate(valores):
                item = ItemOrdenavel()
                item.setData(Qt.ItemDataRole.DisplayRole, valor)

                if coluna in (0, 2, 7):  # nome: guarda o id e aplica a cor da área
                    item.setData(Qt.ItemDataRole.UserRole, doc.id)
                    cor = tema.get("areas_docentes", doc.area, cor_padrao)
                    item.setForeground(QColor(cor))

                    fonte = item.font()
                    fonte.setBold(True)
                    item.setFont(fonte)

                self.tabela.setItem(linha, coluna, item)

            # guarda o id para os próximos passos (edição e remoção)
            self.tabela.item(linha, 0).setData(
                Qt.ItemDataRole.UserRole, doc.id)

        self.tabela.setSortingEnabled(True)
        self.aplicar_filtros()

    def _atualizar_areas(self) -> None:
        anterior = self.cb_area.currentData()
        self.cb_area.blockSignals(True)
        self.cb_area.clear()
        self.cb_area.addItem("Todas", None)
        for area in sorted({d.area for d in self.service.docentes if d.area}):
            self.cb_area.addItem(area, area)
        indice = self.cb_area.findData(anterior)
        self.cb_area.setCurrentIndex(max(indice, 0))
        self.cb_area.blockSignals(False)

    def aplicar_filtros(self) -> None:
        termo = normalizar_texto(self.txt_busca.text())
        area = self.cb_area.currentData()
        somente_ativos = self.chk_ativos.isChecked()

        for linha in range(self.tabela.rowCount()):
            doc_id = self.tabela.item(linha, 0).data(Qt.ItemDataRole.UserRole)
            doc = self.service.get_docente(doc_id)
            visivel = (
                doc is not None
                and termo in normalizar_texto(f"{doc.nome} {doc.email}")
                and (area is None or doc.area == area)
                and (doc.ativo or not somente_ativos)
            )
            self.tabela.setRowHidden(linha, not visivel)

        visiveis = [
            self.service.get_docente(
                self.tabela.item(i, 0).data(Qt.ItemDataRole.UserRole))
            for i in range(self.tabela.rowCount())
            if not self.tabela.isRowHidden(i)
        ]
        self.resumo_painel.atualizar([d for d in visiveis if d is not None])

        self._avisar_janela()

    def resumo(self) -> str:
        total = self.tabela.rowCount()
        visiveis = sum(
            not self.tabela.isRowHidden(i) for i in range(total))
        ativos = sum(d.ativo for d in self.service.docentes)
        return f" {visiveis} de {total} docentes | {ativos} ativos"

    def _avisar_janela(self) -> None:
        janela = self.window()
        # Durante a construção a janela ainda não tem a barra de status pronta
        if hasattr(janela, "lbl_dirty"):
            janela.atualizar_status()
