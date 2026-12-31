# bug: ao editar uma disc pelo editor, não atualiza o dirty para informar o não salvo
# todo: desabilitirar o menu de contexto de adicionar docentes pela grade
from typing import Dict, List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    # QMenu,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.models import Disciplina, Horario
from core.service import DMService, normalizar_texto
from ui.dialogs.edit_course_dialog import EditCourseDialog
from ui.widgets.schedule_view import ScheduleView


class GradeTab(QWidget):
    dados_alterados = pyqtSignal()

    def __init__(self, service: DMService, parent=None):
        super().__init__(parent)
        self.service = service
        self.semestre_atual = 1

        self.checks_depto: Dict[str, QCheckBox] = {}
        self.checks_mod: Dict[str, QCheckBox] = {}
        self.checks_ano: Dict[int, QCheckBox] = {}

        self._montar_ui()
        self.atualizar()

    def _montar_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- Painel Lateral ---
        painel = QWidget()
        painel.setMinimumWidth(370)
        painel.setMaximumWidth(400)
        p_layout = QVBoxLayout(painel)
        self.painel = painel

        # Busca
        self.txt_busca = QLineEdit()
        self.txt_busca.setPlaceholderText(
            "Buscar disciplina ou docente... (F2)")
        self.txt_busca.setClearButtonEnabled(True)
        self.txt_busca.textChanged.connect(self.aplicar_filtros)
        p_layout.addWidget(self.txt_busca)

        # Departamentos
        grp_depto = QGroupBox("Departamento")
        self.depto_layout = QVBoxLayout(grp_depto)
        p_layout.addWidget(grp_depto)

        # Modalidade
        grp_mod = QGroupBox("Modalidade")
        mod_layout = QVBoxLayout(grp_mod)
        for sigla, nome in self.service.modalidades.items():
            cb = QCheckBox(f"{nome} ({sigla})")
            cb.setChecked(True)
            # cor = self.service.cores_modalidade.get(sigla, "#CCCCCC")
            # cb.setStyleSheet(
            #     f"QCheckBox {{ color: #222; }} QCheckBox::indicator:checked {{ background-color: {cor}; border: 1px solid #444; }}")
            cb.stateChanged.connect(self.aplicar_filtros)
            self.checks_mod[sigla] = cb
            mod_layout.addWidget(cb)
        p_layout.addWidget(grp_mod)

        # Ano
        grp_ano = QGroupBox("Ano")
        ano_layout = QHBoxLayout(grp_ano)
        for ano in (1, 2, 3, 4):
            cb = QCheckBox(f"{ano}º")
            cb.setChecked(True)
            cor = self.service.theme.get_cor_ano(ano)
            cb.setStyleSheet(
                f"QCheckBox {{ color: #222; }} "
                f"QCheckBox::indicator:checked {{ background-color: {cor}; border: 1px solid #444; }}"
            )
            cb.stateChanged.connect(self.aplicar_filtros)
            self.checks_ano[ano] = cb
            ano_layout.addWidget(cb)
        p_layout.addWidget(grp_ano)

        # Resumo da grade
        self.frame_resumo = QFrame()
        self.frame_resumo.setObjectName("frameResumoGrade")
        self.frame_resumo.setStyleSheet("""
            QFrame#frameResumoGrade {
                background-color: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
        """)

        resumo_root = QVBoxLayout(self.frame_resumo)
        resumo_root.setContentsMargins(12, 10, 12, 10)
        resumo_root.setSpacing(6)

        lbl_titulo_resumo = QLabel("Resumo da Grade")
        lbl_titulo_resumo.setStyleSheet(
            "font-weight: 700; font-size: 16px; color: #1E293B; border: none;"
        )
        resumo_root.addWidget(lbl_titulo_resumo)

        # Container dinâmico que será preenchido em _atualizar_resumo()
        self.resumo_layout = QVBoxLayout()
        self.resumo_layout.setContentsMargins(0, 2, 0, 0)
        self.resumo_layout.setSpacing(6)
        resumo_root.addLayout(self.resumo_layout)

        # Empurra o resumo para o final do painel lateral
        p_layout.addStretch(1)
        p_layout.addWidget(self.frame_resumo)

        # p_layout.addStretch()

        # --- Área Principal ---
        self.schedule_view = ScheduleView(
            self.service, mostrar_docentes=False, colorir_por_ano=True, tipo="grade")
        self.schedule_view.horario_alterado.connect(self._ao_mover_horario)
        self.schedule_view.menu_disciplina_solicitado.connect(
            self._editar_disciplina)
        self.schedule_view.docente_atribuido.connect(
            lambda *_: self.dados_alterados.emit())

        splitter.addWidget(painel)
        splitter.addWidget(self.schedule_view)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([270, 990])

        layout.addWidget(splitter)

    def _reconstruir_deptos(self) -> None:
        old_deptos = list(self.checks_depto.items())
        marcados = {d for d, cb in self.checks_depto.items() if cb.isChecked()}
        primeira_vez = len(self.checks_depto) == 0

        while self.depto_layout.count():
            item = self.depto_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.checks_depto.clear()

        deptos = sorted(
            {d.departamento for d in self.service.disciplinas_grade if d.departamento != ""})
        for depto in deptos:
            cb = QCheckBox(depto)
            cb.setChecked(True if primeira_vez else (
                depto in marcados or depto not in old_deptos))
            cb.stateChanged.connect(self.aplicar_filtros)
            self.checks_depto[depto] = cb
            self.depto_layout.addWidget(cb)

    def set_semestre(self, semestre: int) -> None:
        self.semestre_atual = semestre
        self.atualizar()

    def atualizar(self) -> None:
        self._reconstruir_deptos()
        self.aplicar_filtros()

    def aplicar_filtros(self) -> None:
        busca = normalizar_texto(self.txt_busca.text())
        deptos_ativos = {
            d for d, cb in self.checks_depto.items() if cb.isChecked()}
        mods_ativos = {m for m, cb in self.checks_mod.items()
                       if cb.isChecked()}
        anos_ativos = {a for a, cb in self.checks_ano.items()
                       if cb.isChecked()}

        filtradas: List[Disciplina] = []
        for d in self.service.disciplinas_grade:
            if d.semestre != self.semestre_atual:
                continue

            # somente disciplinas do curso da Matemática
            if normalizar_texto(getattr(d, "curso", "")) != "matematica":
                continue
            if (
                d.departamento not in deptos_ativos
                or d.modalidade not in mods_ativos
                or d.ano not in anos_ativos
            ):
                continue
            if busca:
                alvo = f"{normalizar_texto(d.nome)} {normalizar_texto(d.codigo)} {normalizar_texto(d.departamento)}"
                if busca not in alvo:
                    continue
            filtradas.append(d)

        self.schedule_view.renderizar(filtradas)
        self._atualizar_resumo(filtradas)

    def _ao_mover_horario(self, disc_id: str, idx: int, novo_horario: Horario) -> None:
        self.service.atualizar_horario(
            disc_id, idx, novo_horario, origem="grade")
        self.dados_alterados.emit()

    def _editar_disciplina(self, disc: Disciplina, _screen_pos=None) -> None:
        dlg = EditCourseDialog(self.service, disc, self)
        if dlg.exec():
            self.dados_alterados.emit()

    def _cor_do_ano(self, ano: int) -> str:
        return self.service.theme.get_cor_ano(ano)
        # ou, se não criou get_cor_ano:
        # return self.service.theme.get("ano", ano, "#64748B")

    def _atualizar_resumo(self, disciplinas_visiveis: list) -> None:
        # Limpa os itens anteriores
        while self.resumo_layout.count():
            item = self.resumo_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        # Agrupa por ano
        por_ano: dict[int, dict[str, float]] = {}
        for d in disciplinas_visiveis:
            stats = por_ano.setdefault(d.ano, {"qtd": 0, "ch": 0, "cred": 0.0})
            stats["qtd"] += 1
            stats["ch"] += d.carga_horaria
            stats["cred"] += float(d.creditos)

        if not por_ano:
            lbl_vazio = QLabel("Nenhuma disciplina exibida.")
            lbl_vazio.setStyleSheet(
                "color: #64748B; font-size: 12px; border: none;")
            self.resumo_layout.addWidget(lbl_vazio)
            return

        total_qtd = 0
        total_ch = 0
        total_cred = 0.0

        for ano in sorted(por_ano.keys()):
            s = por_ano[ano]
            total_qtd += int(s["qtd"])
            total_ch += int(s["ch"])
            total_cred += s["cred"]

            cor = self._cor_do_ano(ano)
            cr_txt = (
                f"{int(s['cred'])}"
                if s["cred"].is_integer()
                else f"{s['cred']:.1f}"
            )

            card = QFrame()
            card.setStyleSheet(f"""
                QFrame {{
                    background-color: #FFFFFF;
                    border: 1px solid #E2E8F0;
                    border-left: 4px solid {cor};
                    border-radius: 6px;
                }}
                QLabel {{
                    border: none;
                    background: transparent;
                }}
            """)
            c_layout = QHBoxLayout(card)
            c_layout.setContentsMargins(8, 5, 8, 5)

            lbl_ano = QLabel(f"{ano}º Ano")
            lbl_ano.setStyleSheet(
                f"font-weight: 700; font-size: 12px; color: {cor};"
            )

            lbl_info = QLabel(
                f"{int(s['qtd'])} disc. · {int(s['ch'])}h · {cr_txt} cr")
            lbl_info.setStyleSheet("font-size: 12px; color: #334155;")

            c_layout.addWidget(lbl_ano)
            c_layout.addStretch(1)
            c_layout.addWidget(lbl_info)
            self.resumo_layout.addWidget(card)

        # Rodapé com o total geral
        total_cr_txt = (
            f"{int(total_cred)}"
            if total_cred.is_integer()
            else f"{total_cred:.1f}"
        )
        lbl_total = QLabel(
            f"Total: {total_qtd} disc. · {total_ch}h · {total_cr_txt} cr")
        lbl_total.setStyleSheet("""
            font-weight: 700;
            font-size: 12px;
            color: #0F172A;
            padding-top: 4px;
            border: none;
            border-top: 1px solid #CBD5E1;
        """)
        self.resumo_layout.addWidget(lbl_total)
