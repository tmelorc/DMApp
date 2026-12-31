# todo: ao editar coisas na distro, as edições mudam na grade. mas isso pode ser perigoso, pois vai alterar o json oficial da grade do curso. talvez usar dois arquivos separados.
# todo: arrumar o path para data/grade-teste.json pois ao chamar de outras pastas no temrinal, o app não acha o path
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from pathlib import Path
from core.server_sync import baixar_arquivos_padrao
from core.service import DMService
from core.recentes import ArquivosRecentes, detectar_tipo
from ui.dialogs.json_editor_duplo import JsonDuploDialog
from ui.dialogs.edit_json import JsonEditorDialog
from ui.tabs.docentes_tab import DocentesTab
from ui.tabs.distro_tab import DistroTab
from ui.tabs.grade_tab import GradeTab
from ui.dialogs.disciplinas_editor_dialog import DisciplinasEditorDialog
from ui.dialogs.add_course_dialog import AddCourseDialog
# from core.theme import ThemeManager

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class MainWindow(QMainWindow):
    def __init__(self, service: DMService):
        super().__init__()
        self.resize(1280, 760)
        self._atualizar_titulo()

        self.service = service
        self.semestre_atual: int = 1
        self.recentes = ArquivosRecentes()

        self._criar_acoes()
        self._criar_menus()
        self._criar_toolbar()
        self._criar_area_central()
        self._criar_statusbar()

        self.tabs.currentChanged.connect(self.atualizar_status)
        self.tabs.currentChanged.connect(
            lambda _: self.tab_docentes.atualizar()
            if self.tabs.currentWidget() is self.tab_docentes else None)
        self.tabs.currentChanged.connect(self._sincronizar_botao_painel)

        self.atualizar_status()

    def _criar_acoes(self) -> None:

        self.acao_novo = QAction("&Novo", self)
        self.acao_novo.setShortcut("Ctrl+N")
        self.acao_novo.triggered.connect(
            lambda: self._novo_arquivo(tipo="distro"))

        self.acao_abrir_grade = QAction("Abrir &Grade...", self)
        # self.acao_abrir_grade.setShortcut("Ctrl+Shift+G")
        self.acao_abrir_grade.triggered.connect(
            lambda: self._abrir_arquivo(tipo="grade"))

        self.acao_abrir_distro = QAction("Abrir &Distro...", self)
        # self.acao_abrir_distro.setShortcut("Ctrl+Shift+D")
        self.acao_abrir_distro.triggered.connect(
            lambda: self._abrir_arquivo(tipo="distro"))

        self.acao_abrir_docente = QAction("Abrir Do&centes...", self)
        self.acao_abrir_docente.triggered.connect(
            lambda _: self._abrir_arquivo("docentes"))

        self.acao_salvar = QAction("&Salvar", self)
        self.acao_salvar.setShortcut(QKeySequence.StandardKey.Save)
        self.acao_salvar.triggered.connect(self.salvar_dados)

        self.acao_salvar_como = QAction("Salvar Como...", self)
        self.acao_salvar_como.setShortcut("Ctrl+Shift+S")
        self.acao_salvar_como.triggered.connect(self.salvar_dados_como)

        self.acao_recarregar = QAction("Recarregar", self)
        # self.acao_salvar.setShortcut("Ctrl+R")
        self.acao_recarregar.triggered.connect(self.recarregar_dados)

        self.acao_servidor = QAction("Carregar do Servidor...", self)
        # self.acao_servidor.setShortcut("Ctrl+Alt+J")
        self.acao_servidor.triggered.connect(self.baixar_do_servidor)

        self.acao_sair = QAction("Sair", self)
        self.acao_sair.setShortcut(QKeySequence.StandardKey.Quit)
        self.acao_sair.triggered.connect(self.close)

        self.acao_editar_disciplinas = QAction("&Disciplinas", self)
        self.acao_editar_disciplinas.triggered.connect(self.editar_disciplinas)

        self.acao_editar_distribuicao = QAction("&Distribuição", self)
        self.acao_editar_distribuicao.triggered.connect(
            self.editar_distribuicao)

        self.acao_editar_grade = QAction("&Grade", self)
        self.acao_editar_grade.triggered.connect(
            self.editar_grade)

        self.acao_editar_json = QAction("&JSON", self)
        self.acao_editar_json.triggered.connect(
            self.editar_json)

        self.acao_adicionar_disciplina = QAction("Adicionar disciplina", self)
        self.acao_adicionar_disciplina.triggered.connect(
            self._adicionar_disciplina)

        self.acao_sobre = QAction("Sobre", self)
        self.acao_sobre.triggered.connect(self._mostrar_sobre)

        # Ações de atalhos para check nos anos
        for ano in (1, 2, 3, 4, 5):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{ano}"), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(
                lambda a=ano: self._toggle_ano_aba_ativa(a))

        shortcut_todos = QShortcut(QKeySequence("Ctrl+0"), self)
        shortcut_todos.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut_todos.activated.connect(self._ligar_todos_anos_aba_ativa)

        # Atalho para busca
        shortcut_busca = QShortcut(QKeySequence("F2"), self)
        shortcut_busca.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut_busca.activated.connect(self._focar_busca_aba_ativa)

        # Atalho para Tabs
        shortcut_tab = QShortcut(QKeySequence("Ctrl+Tab"), self)
        shortcut_tab.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut_tab.activated.connect(self._alternar_aba)

        # Atalho para Semestres
        shortcut_sem1 = QShortcut(QKeySequence("Alt+1"), self)
        shortcut_sem1.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut_sem1.activated.connect(
            lambda: self._definir_semestre_aba_ativa(1))

        shortcut_sem2 = QShortcut(QKeySequence("Alt+2"), self)
        shortcut_sem2.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut_sem2.activated.connect(
            lambda: self._definir_semestre_aba_ativa(2))

    def _criar_menus(self) -> None:
        menu_bar = self.menuBar()

        menu_arquivo = menu_bar.addMenu("&Arquivo")
        menu_arquivo.addAction(self.acao_novo)
        menu_arquivo.addAction(self.acao_abrir_distro)
        menu_arquivo.addAction(self.acao_abrir_grade)
        menu_arquivo.addAction(self.acao_abrir_docente)
        menu_arquivo.addSeparator()
        self.menu_recentes = menu_arquivo.addMenu("Documentos &Recentes")
        self._atualizar_menu_recentes()
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_salvar)
        menu_arquivo.addAction(self.acao_salvar_como)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_recarregar)
        menu_arquivo.addAction(self.acao_servidor)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_sair)

        menu_editar = menu_bar.addMenu("&Editar")
        # menu_editar.addAction(self.acao_editar_disciplinas)
        menu_editar.addAction(self.acao_editar_distribuicao)
        menu_editar.addAction(self.acao_editar_grade)
        menu_editar.addAction(self.acao_adicionar_disciplina)
        menu_editar.addSeparator()
        menu_editar.addAction(self.acao_editar_json)

        # menu_bar.addMenu("&Exibir")
        # menu_bar.addMenu("&Docentes")

        menu_ajuda = menu_bar.addMenu("&Ajuda")
        menu_ajuda.addAction(self.acao_sobre)

    def _criar_toolbar(self) -> None:
        toolbar = QToolBar("Principal", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.acao_painel = QAction("☰ Painel", self)
        self.acao_painel.setCheckable(True)
        self.acao_painel.setChecked(True)
        self.acao_painel.setShortcut("F9")
        self.acao_painel.setToolTip("Exibir/ocultar o painel lateral (F9)")
        self.acao_painel.toggled.connect(self._ao_alternar_painel)
        toolbar.addAction(self.acao_painel)

        toolbar.addSeparator()

        # toolbar.addWidget(QLabel("Semestre: "))
        self.combo_semestre = QComboBox()
        self.combo_semestre.addItem("1º Semestre", 1)
        self.combo_semestre.addItem("2º Semestre", 2)
        self.combo_semestre.currentIndexChanged.connect(
            self._ao_trocar_semestre)
        toolbar.addWidget(self.combo_semestre)

        toolbar.addSeparator()

        # Dias da semana
        dias = QLabel("Exibir:")
        dias.setStyleSheet("margin-right: 6px;")
        toolbar.addWidget(dias)
        self.checks_dia: dict[str, QCheckBox] = {}
        for i, dia in enumerate(self.service.dias_semana):
            check = QCheckBox(dia[:3].capitalize())
            check.setToolTip(dia.capitalize())
            check.setChecked(True)
            check.setStyleSheet("margin-right: 12px;")
            if i == 5:
                check.setStyleSheet("margin-right: 0px;")
            check.toggled.connect(self._ao_alternar_dias)
            toolbar.addWidget(check)
            self.checks_dia[dia] = check

        # Filtro somente em...
        toolbar.addSeparator()
        somente = QLabel("Somente em:")
        somente.setStyleSheet("margin-right: 6px;")
        toolbar.addWidget(somente)

        self.checks_filtro_dia: dict[str, QCheckBox] = {}
        for i, dia in enumerate(self.service.dias_semana):
            check = QCheckBox(dia[:3].capitalize())
            check.setToolTip(dia.capitalize())
            check.setChecked(True)
            check.setStyleSheet("margin-right: 12px;")
            if i == 5:
                check.setStyleSheet("margin-right: 0px;")
            check.toggled.connect(self._ao_filtrar_dias)
            toolbar.addWidget(check)
            self.checks_filtro_dia[dia] = check

        toolbar.addSeparator()

        btn_todos = QPushButton("🗓️ Todos")
        btn_todos.clicked.connect(self._exibir_em_todos)
        toolbar.addWidget(btn_todos)

        toolbar.addSeparator()
        self.acao_sincronizar = QAction("🔗 Sincronizar Grade → Distro", self)
        self.acao_sincronizar.setCheckable(True)
        toolbar.addAction(self.acao_sincronizar)

        cor = self.service.theme.get("interface", "header_fundo", "#3F557A")
        toolbar.setStyleSheet(f"""
        QToolBar::separator {{
            background: {cor};
            width: 2px;
            margin: 4px 10px;
        }}
    """)

    def _criar_area_central(self) -> None:
        self.tabs = QTabWidget()

        self.tab_distro = DistroTab(self.service, self)
        self.tab_grade = GradeTab(self.service, self)

        self.tab_distro.dados_alterados.connect(self.atualizar_tudo)
        self.tab_grade.dados_alterados.connect(self.atualizar_tudo)

        self.tabs.addTab(self.tab_distro, "Distribuição")
        self.tabs.addTab(self.tab_grade, "Grade")
        self.tab_grade.schedule_view.menu_extra = self._menu_da_grade
        self.setCentralWidget(self.tabs)

        # _criar_area_central, depois da aba Grade
        self.tab_docentes = DocentesTab(self.service, self)
        self.tabs.addTab(self.tab_docentes, "Docentes")

    def _criar_statusbar(self) -> None:
        # self.statusBar.setMinimumHeight(24)
        self.statusBar().setStyleSheet("""
        QStatusBar {min-height: 32px;}
        QStatusBar, QStatusBar QWidget {
        font-size: 14px; 
        }
        """)

        self.lbl_info = QLabel()
        self.lbl_conflitos = QLabel()
        self.lbl_dirty = QLabel()
        self.lbl_arquivo_status = QLabel()

        self.statusBar().addWidget(self.lbl_arquivo_status)
        self.statusBar().addWidget(self.lbl_dirty)
        self.statusBar().addPermanentWidget(self.lbl_conflitos)
        self.statusBar().addPermanentWidget(self.lbl_info)

        self.lbl_arquivo_status.setStyleSheet(
            "padding-left: 8px; padding-right: 8px; font-weight: bold;")
        self.lbl_dirty.setStyleSheet(
            "padding-left: 8px; padding-right: 8px; font-weight: bold; color: #E61C1C;")
        self.lbl_info.setStyleSheet("padding-right: 8px; font-weight: bold;")

    def atualizar_tudo(self) -> None:
        total = self.service.sincronizar_grade_distro(
            self.acao_sincronizar.isChecked())
        if total:
            self.statusBar().showMessage(
                f"{total} disciplina(s) atualizada(s) na Distro.", 3000)

        self.tab_distro.atualizar()
        self.tab_grade.atualizar()
        self.tab_docentes.atualizar()
        self.atualizar_status()

    def atualizar_status(self) -> None:
        if self.tabs.currentWidget() is self.tab_docentes:
            self.lbl_arquivo_status.setText(
                f"[ {self.service.repo.docentes_path.name} ]")
            self.lbl_info.setText(self.tab_docentes.resumo())
            self.lbl_conflitos.clear()
            self.lbl_dirty.setText(
                "[ Alterações não salvas ]" if self.service.dirty else "[ Salvo ]")
            self._atualizar_titulos_abas()
            return

        aba_atual = self.tabs.currentWidget()
        tipo = "grade" if aba_atual is self.tab_grade else "distro"

        self.lbl_arquivo_status.setText(
            f"[ {self.service.get_nome_arquivo(tipo)} ]")

        if aba_atual is self.tab_grade:
            n_disc = len(self.service.disciplinas_grade)
            n_disc_sem = len(
                [d for d in self.service.disciplinas_grade if d.semestre == self.semestre_atual])
        else:
            n_disc = len(self.service.disciplinas_distro)
            n_disc_sem = len(
                [d for d in self.service.disciplinas_distro if d.semestre == self.semestre_atual])

        n_doc = len(self.service.docentes)
        conflitos = len(
            self.service.detectar_conflitos_docentes(self.semestre_atual))

        self.lbl_info.setText(
            f"[ {n_disc_sem} de {n_disc} disciplinas | {n_doc} docentes | {self.semestre_atual}º Semestre ]"
        )

        if conflitos > 0:
            self.lbl_conflitos.setText(f"[ {conflitos} conflito(s) ]")
            self.lbl_conflitos.setStyleSheet(
                "padding-left: 8px; padding-right: 8px; font-weight: bold; color: #E61C1C;")
        else:
            self.lbl_conflitos.clear()

        self.lbl_dirty.setText(
            "[ Alterações não salvas ]" if self.service.dirty else "[ Salvo ]"
        )

        self._atualizar_titulos_abas()

    def _ao_trocar_semestre(self) -> None:
        self.semestre_atual = self.combo_semestre.currentData()
        self.tab_distro.set_semestre(self.semestre_atual)
        self.tab_grade.set_semestre(self.semestre_atual)
        self.atualizar_status()

    def _salvar(self, tipo: str, como: bool = False) -> bool:
        repo = self.service.repo
        atributo = f"{tipo}_path"
        anterior = getattr(repo, atributo)

        if como or anterior is None:
            dlg = QFileDialog(
                self, f"Salvar {tipo} como", "", "Arquivos JSON (*.json)")
            dlg.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            dlg.setDefaultSuffix("json")
            if not dlg.exec():
                return False
            setattr(repo, atributo, Path(dlg.selectedFiles()[0]))

        try:
            if tipo == "distro":
                self.service.salvar_distro()
            else:
                self.service.salvar_grade()
        except Exception as exc:
            setattr(repo, atributo, anterior)
            QMessageBox.critical(self, "Erro ao salvar", str(exc))
            return False

        self.atualizar_status()
        self._registrar_recente(getattr(repo, atributo))
        return True

    def salvar_dados_como(self) -> bool:
        if self.tabs.currentWidget() is self.tab_docentes:
            return

        tipo = "grade" if self.tabs.currentWidget() is self.tab_grade else "distro"
        return self._salvar(tipo, como=True)

    def salvar_dados(self) -> bool:
        if self.service.dirty_docentes:
            try:
                self.service.salvar_docentes()
            except Exception as exc:
                QMessageBox.critical(self, "Erro ao salvar", str(exc))
                return False

        aba = self.tabs.currentWidget()
        atual = ("grade" if aba is self.tab_grade
                 else "distro" if aba is self.tab_distro else None)

        for tipo in ("distro", "grade"):
            sujo = getattr(self.service, f"dirty_{tipo}")
            sem_nome = getattr(self.service.repo, f"{tipo}_path") is None
            if sujo or (sem_nome and tipo == atual):
                if not self._salvar(tipo):
                    return False
        self.statusBar().showMessage("Dados salvos com sucesso.", 3000)
        self.atualizar_status()
        return True

    def old_recarregar_dados(self) -> None:
        self.service.carregar_tudo()
        self.atualizar_tudo()
        self.statusBar().showMessage("Dados recarregados do JSON.", 3000)

    def recarregar_dados(self) -> None:
        if self.tabs.currentWidget() is self.tab_docentes:
            if self.service.dirty_docentes:
                resp = QMessageBox.question(
                    self, "Recarregar",
                    "As alterações não salvas em Docentes serão perdidas. Continuar?")
                if resp != QMessageBox.StandardButton.Yes:
                    return
            try:
                self.service.recarregar_docentes()
            except Exception as exc:
                QMessageBox.critical(self, "Erro ao recarregar", str(exc))
                return

            self.atualizar_tudo()
            self.statusBar().showMessage("Docentes recarregados.", 3000)
            return

        tipo = "grade" if self.tabs.currentWidget() is self.tab_grade else "distro"
        caminho = getattr(self.service.repo, f"{tipo}_path")

        if caminho is None:
            QMessageBox.information(
                self, "Recarregar", "Salve o arquivo novo antes de recarregar.")
            return

        if getattr(self.service, f"dirty_{tipo}"):
            resp = QMessageBox.question(
                self, "Recarregar",
                "As alterações não salvas desta guia serão perdidas. Continuar?")
            if resp != QMessageBox.StandardButton.Yes:
                return

        try:
            if tipo == "distro":
                self.service.carregar_distro(caminho)
            else:
                self.service.carregar_grade(caminho)
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao recarregar", str(exc))
            return

        self.atualizar_tudo()
        self.statusBar().showMessage("Dados recarregados do JSON.", 3000)

    def _mostrar_sobre(self) -> None:
        QMessageBox.about(
            self,
            "Sobre o DMApp",
            "DMApp — Gerenciador de Distribuição de Disciplinas e Grade Horária.\nAuthor: Thiago de Melo",
        )

    def closeEvent(self, event) -> None:
        if not self.service.dirty:
            event.accept()
            return

        resp = QMessageBox.question(
            self,
            "Alterações não salvas",
            "Existem alterações não salvas. Deseja salvar antes de sair?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )

        if resp == QMessageBox.StandardButton.Discard:
            event.accept()
        elif resp == QMessageBox.StandardButton.Save and self.salvar_dados():
            event.accept()
        else:
            event.ignore()

    def _toggle_ano_aba_ativa(self, ano: int) -> None:
        if self.tabs.currentWidget() is self.tab_docentes:
            return
        aba = self.tabs.currentWidget()
        cb = aba.checks_ano.get(ano)
        if cb:
            cb.setChecked(not cb.isChecked())

    def _ligar_todos_anos_aba_ativa(self) -> None:
        if self.tabs.currentWidget() is self.tab_docentes:
            return
        aba = self.tabs.currentWidget()
        for cb in aba.checks_ano.values():
            cb.blockSignals(True)
            cb.setChecked(True)
            cb.blockSignals(False)
        aba.aplicar_filtros()

    def _focar_busca_aba_ativa(self) -> None:
        aba = self.tabs.currentWidget()
        if hasattr(aba, "txt_busca"):
            aba.txt_busca.setFocus()
            aba.txt_busca.selectAll()

    def _alternar_aba(self) -> None:
        if self.tabs.count() < 2:
            return
        proximo = (self.tabs.currentIndex() + 1) % self.tabs.count()
        self.tabs.setCurrentIndex(proximo)

    def _definir_semestre_aba_ativa(self, semestre: int) -> None:
        aba = self.tabs.currentWidget()
        if hasattr(aba, "set_semestre"):
            aba.set_semestre(semestre)
        if hasattr(self, "combo_semestre"):
            self.combo_semestre.blockSignals(True)
            self.combo_semestre.setCurrentIndex(semestre - 1)
            self.combo_semestre.blockSignals(False)
        self._ao_trocar_semestre()
        # self.atualizar_status()

    def _novo_arquivo(self, tipo: str) -> None:
        if tipo not in ("grade", "distro"):
            return

        esta_sujo = (
            self.service.dirty_distro if tipo == "distro" else self.service.dirty_grade
        )
        rotulo = "Distro" if tipo == "distro" else "Grade"

        if esta_sujo:
            resp = QMessageBox.question(
                self,
                f"Novo arquivo ({rotulo})",
                f"Existem alterações não salvas em {rotulo}.\n\n"
                "Deseja salvar antes de criar um novo arquivo?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )

            if resp == QMessageBox.StandardButton.Cancel:
                return

            if resp == QMessageBox.StandardButton.Save and not self._salvar(tipo):
                return
                # Chame seu método de salvar existente; se o usuário cancelar o Save As, aborte
                # print("chamar o salvar aqui com segurança")
                # if not self._salvar_arquivo(tipo):
                #     return

        self.service.novo_servico(tipo)

        if tipo == "distro":
            self.tab_distro.novo()
            # self._atualizar_status_arquivo(0)

        else:
            self.tab_grade.atualizar()
            # self._atualizar_status_arquivo(1)

        self.atualizar_status()

    def old_abrir_arquivo(self, tipo: str) -> None:
        if tipo not in ("grade", "distro"):
            return

        titulo = f"Abrir arquivo de {tipo}"
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            titulo,
            "",
            "Arquivos JSON (*.json)",
        )
        if not caminho:
            return

        try:
            if tipo == "distro":
                self.service.carregar_distro(caminho)
                self.tab_distro.atualizar()
                self.tabs.setCurrentWidget(self.tab_distro)
            else:
                self.service.carregar_grade(caminho)
                self.tab_grade.atualizar()
                self.tabs.setCurrentWidget(self.tab_grade)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao abrir arquivo",
                f"Não foi possível carregar o arquivo:\n{exc}",
            )
            return

        # self.atualizar_tudo()
        # self._atualizar_status_arquivo(self.tabs.currentIndex())
        self.atualizar_status()

    def _abrir_arquivo(self, tipo: str) -> None:
        caminho, _ = QFileDialog.getOpenFileName(
            self, f"Abrir arquivo de {tipo}", "", "Arquivos JSON (*.json)")
        if caminho:
            self._abrir_caminho(caminho, tipo)

    def _abrir_caminho(self, caminho: str, tipo: str) -> bool:
        if getattr(self.service, f"dirty_{tipo}"):
            resp = QMessageBox.question(
                self, "Abrir",
                f"As alterações não salvas de {tipo} serão perdidas. Continuar?")
            if resp != QMessageBox.StandardButton.Yes:
                return False

        carregar, aba = {
            "grade": (self.service.carregar_grade, self.tab_grade),
            "distro": (self.service.carregar_distro, self.tab_distro),
            "docentes": (self.service.carregar_docentes, self.tab_docentes),
        }[tipo]

        try:
            carregar(caminho)
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao abrir", str(exc))
            return False

        self.tabs.setCurrentWidget(aba)
        self.atualizar_tudo()
        self._registrar_recente(caminho)
        return True

    def _atualizar_titulo(self) -> None:
        # caminho = self.service.repo.grade_path
        # nome = caminho.name if hasattr(caminho, "name") else str(caminho)
        self.setWindowTitle(
            f"DMApp — Distribuição de Disciplinas & Grade de Horários")

    def old_atualizar_status_arquivo(self, index: int) -> None:
        aba_atual = self.tabs.widget(index)

        if aba_atual is self.tab_grade:
            # path = self.service.repo.grade_path
            # prefixo = "Grade"
            path = self.service.get_nome_arquivo(tipo="grade")
        elif aba_atual is self.tab_distro:
            path = self.service.get_nome_arquivo(tipo="distro")
            # path = self.service.repo.distro_path
            # prefixo = "Distro"
        else:
            self.lbl_arquivo_status.clear()
            return

        self.lbl_arquivo_status.setText(
            f"Arquivo: {path}")
        # self.lbl_arquivo_status.setToolTip(str(path.resolve()))
        self.atualizar_status()

    def _atualizar_titulos_abas(self) -> None:
        idx_distro = self.tabs.indexOf(self.tab_distro)
        idx_grade = self.tabs.indexOf(self.tab_grade)

        nome_distro = "Distro*" if self.service.dirty_distro else "Distro"
        nome_grade = "Grade*" if self.service.dirty_grade else "Grade"

        self.tabs.setTabText(idx_distro, nome_distro)
        self.tabs.setTabText(idx_grade, nome_grade)

        self.tabs.setTabText(self.tabs.indexOf(
            self.tab_docentes), "Docentes*" if self.service.dirty_docentes else "Docentes")

    def editar_disciplinas(self) -> None:
        dlg = DisciplinasEditorDialog(self.service, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.atualizar_tudo()
            # self.tab_grade.atualizar()
            # self._atualizar_titulo()
            # self._atualizar_status_arquivo(self.tabs.currentIndex())
            self.atualizar_status()

    def editar_distribuicao(self) -> None:
        disciplinas = self.service.disciplinas_distro
        if not disciplinas:
            QMessageBox.information(
                self,
                "Sem disciplinas",
                "Nenhum arquivo JSON de distribuição está aberto no momento.",
            )
            return

        nome_arq = self.service.get_nome_arquivo("distro")

        dlg = DisciplinasEditorDialog(
            self.service,
            # self.service.disciplinas_distro,
            # parent=self,
            origem="distro",
            titulo=f"Editar Disciplinas — {nome_arq}",
        )
        dlg.exec()
        if dlg.alterado:
            self.tab_distro.atualizar()
            self.atualizar_status()  # ou self.atualizar_tudo()

    def editar_grade(self) -> None:
        disciplinas = self.service.disciplinas_grade
        if not disciplinas:
            QMessageBox.information(
                self,
                "Sem disciplinas",
                "Nenhum arquivo JSON de grade está aberto no momento.",
            )
            return

        nome_arq = self.service.get_nome_arquivo("grade")

        dlg = DisciplinasEditorDialog(
            self.service,
            # self.service.disciplinas_distro,
            # parent=self,
            origem="grade",
            titulo=f"Editar Grade — {nome_arq}",
        )
        dlg.exec()
        if dlg.alterado:
            self.tab_grade.atualizar()
            self.atualizar_status()

    def editar_json(self) -> None:
        if self.tabs.currentWidget() is self.tab_docentes:
            self._editar_json_docentes()
            return
        aba = self.tabs.currentWidget()
        tipo = ("grade" if aba is self.tab_grade
                else "distro" if aba is self.tab_distro else "docentes")
        caminho = getattr(self.service.repo, f"{tipo}_path")

        if caminho is None:
            QMessageBox.information(
                self, "Editar JSON", "Salve o arquivo antes de editá-lo.")
            return

        if getattr(self.service, f"dirty_{tipo}"):
            QMessageBox.information(
                self, "Editar JSON",
                "Há alterações não salvas. Salve ou recarregue antes de editar.")
            return

        try:
            dlg = JsonDuploDialog(
                self.service.repo.distro_path, self.service.repo.grade_path)
            if not dlg.exec():
                return
            carregar = {
                "grade": self.service.carregar_grade,
                "distro": self.service.carregar_distro,
                "docentes": self.service.carregar_docentes,
            }[tipo]
            carregar(caminho)
        except Exception as exc:
            QMessageBox.critical(self, "Editar JSON", str(exc))
            return

        self.atualizar_tudo()
        self.statusBar().showMessage(
            f"{Path(caminho).name} recarregado.", 3000)

    def _editar_json_docentes(self) -> None:
        if self.service.dirty_docentes:
            QMessageBox.information(
                self, "Editar JSON",
                "Salve ou recarregue os docentes antes de editar.")
            return

        caminho = self.service.repo.docentes_path
        try:
            dlg = JsonEditorDialog(caminho, self)
            if not dlg.exec():
                return
            self.service.carregar_docentes(caminho)
        except Exception as exc:
            QMessageBox.critical(self, "Editar JSON", str(exc))
            return

        self.atualizar_tudo()
        self.statusBar().showMessage("Docentes recarregados.", 3000)

    def baixar_do_servidor(self) -> None:
        if self.service.dirty:
            resp = QMessageBox.question(
                self,
                "Alterações não salvas",
                "Existem alterações não salvas.\n"
                "Baixar os arquivos originais do servidor irá sobrescrever "
                "grade-teste.json e distro-teste.json na pasta data/.\n\nDeseja continuar?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
        else:
            resp = QMessageBox.question(
                self,
                "Baixar do Servidor",
                "Isso irá baixar os arquivos originais do GitHub e sobrescrever "
                "grade-teste.json e distro-teste.json na pasta data/.\n\nDeseja continuar?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            grade_path, distro_path, docentes_path = baixar_arquivos_padrao(
                DATA_DIR)
            self.service.repo.grade_path = grade_path
            self.service.repo.distro_path = distro_path
            self.service.repo.docentes_path = docentes_path
            self.service.carregar_tudo()
            self.service.dirty_grade = False
            self.service.dirty_distro = False
            self.service.dirty_docentes = False

            self.tab_grade.atualizar()
            self.tab_distro.atualizar()
            self.tab_docentes.atualizar()
            self.atualizar_status()
            # self._atualizar_titulo()
            # self._atualizar_status_arquivo(self.tabs.currentIndex())

            QMessageBox.information(
                self,
                "Servidor",
                "Arquivos originais baixados e recarregados com sucesso!",
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao baixar do servidor",
                f"Não foi possível baixar os arquivos:\n{exc}",
            )

    def _adicionar_disciplina(self) -> None:
        dlg = AddCourseDialog(
            self.service,
            parent=self,
            origem="distro",
            semestre_padrao=self.tab_distro.semestre_atual,
        )
        if dlg.exec():
            self.tab_distro.atualizar()
            self.atualizar_status()  # ou self.atualizar_tudo()

    def _ao_alternar_dias(self) -> None:
        ocultos = {d for d, c in self.checks_dia.items() if not c.isChecked()}

        # mantém pelo menos um dia visível
        if len(ocultos) == len(self.checks_dia):
            self.sender().setChecked(True)
            return

        for aba in (self.tab_distro, self.tab_grade):
            view = aba.schedule_view
            view.dias_ocultos = ocultos
            view.renderizar(view._ultimas_disciplinas,
                            view._ultimos_conflitantes)

    def _ao_alternar_painel(self, visivel: bool) -> None:
        self.tabs.currentWidget().painel.setVisible(visivel)

        # para trocar todos de uma vez
        # for aba in (self.tab_distro, self.tab_grade, self.tab_docentes):
        #     aba.painel.setVisible(visivel)
        # daí, tire o método _sincronizar e sua conexão

    def _sincronizar_botao_painel(self) -> None:
        painel = self.tabs.currentWidget().painel
        self.acao_painel.setChecked(not painel.isHidden())

    def _atualizar_menu_recentes(self) -> None:
        self.menu_recentes.clear()
        caminhos = self.recentes.listar()

        grupos = {"distro": [], "grade": [], "docentes": [], "outros": []}

        for caminho in caminhos:
            try:
                tipo = detectar_tipo(caminho)
            except (OSError, ValueError):
                tipo = "outros"
            grupos[tipo].append(caminho)

        primeiro = True

        for itens in grupos.values():
            if not itens:
                continue

            if not primeiro:
                self.menu_recentes.addSeparator()

            primeiro = False

            for caminho in itens:

                acao = self.menu_recentes.addAction(caminho.replace("&", "&&"))
                acao.triggered.connect(
                    lambda _, c=caminho: self._abrir_recente(c))

        if not caminhos:
            self.menu_recentes.addAction("(vazio)").setEnabled(False)

        self.menu_recentes.addSeparator()
        limpar = self.menu_recentes.addAction("Limpar lista")
        limpar.setEnabled(bool(caminhos))
        limpar.triggered.connect(self._limpar_recentes)

    def _limpar_recentes(self) -> None:
        self.recentes.limpar()
        self._atualizar_menu_recentes()

    def _abrir_recente(self, caminho: str) -> None:
        if not Path(caminho).is_file():
            QMessageBox.warning(
                self, "Arquivo não encontrado",
                f"O arquivo não existe mais e será retirado da lista:\n{caminho}")
            self.recentes.remover(caminho)
            QTimer.singleShot(0, self._atualizar_menu_recentes)
            return

        try:
            tipo = detectar_tipo(caminho)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Erro ao abrir", str(exc))
            return

        self._abrir_caminho(caminho, tipo)

    def _registrar_recente(self, caminho) -> None:
        self.recentes.adicionar(caminho)
        QTimer.singleShot(0, self._atualizar_menu_recentes)

    def _ao_filtrar_dias(self) -> None:
        marcados = {d for d, c in self.checks_filtro_dia.items()
                    if c.isChecked()}
        # None = todos marcados, sem filtro
        filtro = None if len(marcados) == len(
            self.checks_filtro_dia) else marcados

        for aba in (self.tab_distro, self.tab_grade):
            view = aba.schedule_view
            view.dias_filtro = filtro
            view.renderizar(view._ultimas_disciplinas,
                            view._ultimos_conflitantes)

    def _exibir_em_todos(self):
        for cb in self.checks_filtro_dia.values():
            cb.setChecked(True)
        for cb in self.checks_dia.values():
            cb.setChecked(True)

    def _menu_da_grade(self, menu, disc) -> None:
        acao = menu.addAction("Inserir na Distro")
        acao.setEnabled(
            self.acao_sincronizar.isChecked()
            and not self.service.esta_na_distro(disc.id))
        # adiado: o redesenho não pode destruir o bloco com o menu ainda aberto
        acao.triggered.connect(
            lambda _: QTimer.singleShot(0, lambda: self._inserir_na_distro(disc)))

    def _inserir_na_distro(self, disc) -> None:
        try:
            self.service.inserir_na_distro(disc)
        except ValueError as exc:
            QMessageBox.warning(self, "Inserir na Distro", str(exc))
            return

        self.atualizar_tudo()
        self.statusBar().showMessage(f"{disc.nome} inserida na Distro.", 3000)
