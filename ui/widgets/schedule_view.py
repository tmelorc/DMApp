from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QGraphicsScene, QGraphicsView, QMenu

from core.models import Disciplina, Horario, Atribuicao
from core.service import DMService, normalizar_texto
from core.theme import ThemeManager
from ui.widgets.course_item import CourseBlockItem


class ScheduleView(QGraphicsView):
    # sinais

    horario_alterado = pyqtSignal(str, int, object)     # disc_id, idx, Horario
    menu_disciplina_solicitado = pyqtSignal(
        object, object)  # Disciplina, QPointF
    # (disciplina_codigo ou id, docente_id)
    docente_atribuido = pyqtSignal(str, str)
    # já deve existir algo parecido
    disciplina_clicada = pyqtSignal(object)
    disciplina_ctrl_clicada = pyqtSignal(
        object)     # novo: Ctrl + clique em item
    # novo: Ctrl + clique no vazio (dia, hora)
    vazio_ctrl_clicado = pyqtSignal(str, int)

    HORA_INICIO = 8
    HORA_FIM = 23
    LARGURA_HEADER_HORA = 60.0
    ALTURA_HEADER_DIA = 34.0
    LARGURA_BLOCO = 156.0      # Largura fixa de todas as caixas de disciplina
    LARGURA_DIA_MIN = 158.0    # Largura mínima de uma coluna de dia
    MARGEM_X_BLOCO = 3.0
    GAP_BLOCO = 5.0  # gap horizontal entre blocos de disciplinas
    GAP_ENTRE_DIAS = 10.0  # Espaço visual entre as colunas dos dias
    GAP_HEADER_GRADE = 10.0    # Espaço vertical entre o header do dia e o 1º horário
    ALTURA_HORA = 54.0
    GAP_HORA = 5.0

    # CORES_ANO = {
    #     1: "#6EE7B7",  # Verde
    #     2: "#FCD34D",  # Amarelo
    #     3: "#93C5FD",  # Azul
    #     4: "#FDA4AF",  # Coral
    # }

    def __init__(self, service: DMService, tipo, mostrar_docentes: bool = True, colorir_por_ano: bool = False, parent=None):
        super().__init__(parent)
        self.tipo = tipo
        self.service = service
        self.theme = ThemeManager()
        self.mostrar_docentes = mostrar_docentes
        self.colorir_por_ano = colorir_por_ano

        self._ultimas_disciplinas: List[Disciplina] = []
        self._ultimos_conflitantes: Set[str] = set()
        self._ultima_largura_viewport = 0

        self._ultimos_dias: List[str] = []
        self._ultimos_x_dias: List[float] = []
        self._ultimas_larguras_dias: List[float] = []
        self.dias_ocultos: set[str] = set()
        self.dias_filtro: set[str] | None = None

        # função(menu, disciplina), definida pela janela
        self.menu_extra = None

        self.scene_grade = QGraphicsScene(self)
        self.setScene(self.scene_grade)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setAlignment(Qt.AlignmentFlag.AlignTop |
                          Qt.AlignmentFlag.AlignLeft)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        nova_largura = self.viewport().width()
        if abs(nova_largura - self._ultima_largura_viewport) >= 2:
            self._ultima_largura_viewport = nova_largura
            self.renderizar(self._ultimas_disciplinas,
                            self._ultimos_conflitantes)

    def _calcular_larguras_dias(
        self, dias: List[str], n_sub_cols_por_dia: Dict[str, int]
    ) -> Tuple[List[float], List[float]]:
        larguras_min: List[float] = []
        for dia in dias:
            n_cols = max(1, n_sub_cols_por_dia.get(dia, 1))
            larg_req = (
                n_cols * self.LARGURA_BLOCO
                + (n_cols - 1) * self.GAP_BLOCO
                + 2 * self.MARGEM_X_BLOCO
            )
            larguras_min.append(max(self.LARGURA_DIA_MIN, larg_req))

        total_gaps = max(0, len(dias) - 1) * self.GAP_ENTRE_DIAS
        largura_disponivel = max(
            0.0, self.viewport().width() - self.LARGURA_HEADER_HORA - total_gaps - 2)
        soma_min = sum(larguras_min)

        if largura_disponivel > soma_min and len(dias) > 0:
            extra_por_dia = (largura_disponivel - soma_min) / len(dias)
            larguras_finais = [l + extra_por_dia for l in larguras_min]
        else:
            larguras_finais = larguras_min

        x_dias: List[float] = []
        x_atual = self.LARGURA_HEADER_HORA
        for larg in larguras_finais:
            x_dias.append(x_atual)
            x_atual += larg + self.GAP_ENTRE_DIAS

        return x_dias, larguras_finais

    def renderizar(
        self,
        disciplinas: List[Disciplina],
        conflitantes: Optional[Set[str]] = None,
    ) -> None:
        self._ultimas_disciplinas = list(disciplinas)
        self._ultimos_conflitantes = set(
            conflitantes) if conflitantes else set()
        self._ultima_largura_viewport = self.viewport().width()

        self.scene_grade.clear()

        dias = [d for d in self.service.dias_semana if d not in self.dias_ocultos]
        n_horas = self.HORA_FIM - self.HORA_INICIO

        # 1. Agrupa por dia e aloca cada evento na primeira sub-coluna livre
        por_dia: Dict[str, List[Tuple[Disciplina, int, Horario]]
                      ] = defaultdict(list)
        for disc in self._ultimas_disciplinas:
            if self.dias_filtro is not None and any(
                    h.dia not in self.dias_filtro for h in disc.horarios):
                continue
            for idx, h in enumerate(disc.horarios):
                if h.dia in dias:
                    por_dia[h.dia].append((disc, idx, h))

        eventos_por_dia: Dict[str, List[Tuple[Disciplina, int, Horario]]] = {}
        sub_cols_por_dia: Dict[str, List[int]] = {}
        n_sub_cols_por_dia: Dict[str, int] = {}

        for dia in dias:
            if self.colorir_por_ano:
                def chave_ordem(item): return (
                    item[2].inicio,
                    item[0].ano,
                    -(item[2].fim - item[2].inicio),
                    item[0].nome,
                )
            else:
                def chave_ordem(item): return (
                    item[2].inicio,
                    -(item[2].fim - item[2].inicio),
                    item[0].ano,
                    item[0].nome,
                )

            eventos = sorted(por_dia.get(dia, []), key=chave_ordem)

            sub_cols, total_cols = self._alocar_sub_colunas(eventos)
            eventos_por_dia[dia] = eventos
            sub_cols_por_dia[dia] = sub_cols
            n_sub_cols_por_dia[dia] = total_cols

        # 2. Calcula posição X e largura real de cada coluna de dia
        x_dias, larguras_dias = self._calcular_larguras_dias(
            dias, n_sub_cols_por_dia)

        self._ultimos_dias = list(dias)
        self._ultimos_x_dias = list(x_dias)
        self._ultimas_larguras_dias = list(larguras_dias)

        y_inicio_grade = self.ALTURA_HEADER_DIA + self.GAP_HEADER_GRADE
        total_gaps = max(0, len(dias) - 1) * self.GAP_ENTRE_DIAS
        largura_total = self.LARGURA_HEADER_HORA + \
            sum(larguras_dias) + total_gaps
        altura_total = y_inicio_grade + n_horas * self.ALTURA_HORA
        self.scene_grade.setSceneRect(0, 0, largura_total, altura_total + 4)

        self._desenhar_fundo_grade(
            dias, x_dias, larguras_dias, largura_total, altura_total)

        theme = self.service.theme

        # 3. Desenha os blocos com largura fixa e alinhados por sub-coluna
        for col_idx, dia in enumerate(dias):
            x_dia = x_dias[col_idx]
            for (disc, h_idx, h), sub_col in zip(eventos_por_dia[dia], sub_cols_por_dia[dia]):
                x = x_dia + self.MARGEM_X_BLOCO + sub_col * \
                    (self.LARGURA_BLOCO + self.GAP_BLOCO)
                y = y_inicio_grade + \
                    (h.inicio - self.HORA_INICIO) * self.ALTURA_HORA + 1.0
                altura = max(1, h.fim - h.inicio) * self.ALTURA_HORA - 2.0

                nomes_doc = []
                for attr in disc.atribuicoes:
                    doc = self.service.get_docente(attr.docente_id)
                    if doc:
                        nomes_doc.append(doc.nome.split()[0])

                cor_hex = (
                    theme.get_cor_ano(
                        disc.ano) if self.colorir_por_ano else theme.get_cor_curso(disc.curso)
                )

                item = CourseBlockItem(
                    tipo=self.tipo,
                    disciplina=disc,
                    curso=disc.curso,
                    horario_idx=h_idx,
                    rect=QRectF(x, y, self.LARGURA_BLOCO, altura),
                    cor_hex=cor_hex,
                    dias_semana=dias,
                    hora_inicio_grade=self.HORA_INICIO,
                    hora_fim_grade=self.HORA_FIM,
                    largura_header_hora=self.LARGURA_HEADER_HORA,
                    altura_header_dia=y_inicio_grade,
                    x_dias=x_dias,
                    larguras_dias=larguras_dias,
                    altura_hora=self.ALTURA_HORA,
                    mostrar_docentes=self.mostrar_docentes,
                    nomes_docentes=nomes_doc,
                    em_conflito=(disc.id in self._ultimos_conflitantes),
                    on_moved=self._ao_mover_bloco,
                    on_context_menu=self._abrir_menu_contexto,
                )
                self.scene_grade.addItem(item)
                item.setData(0, disc)  # guarda a disciplina no próprio item

    def _desenhar_fundo_grade(
        self,
        dias: List[str],
        x_dias: List[float],
        larguras_dias: List[float],
        largura_total: float,
        altura_total: float,
    ) -> None:

        y_inicio_grade = self.ALTURA_HEADER_DIA + self.GAP_HEADER_GRADE

        pen_borda = QPen(QColor("#B8B8B8"), 1.0)
        pen_hora = QPen(QColor("#c7c7c7"), 1.0)
        fonte_header = QFont()
        fonte_header.setPointSize(9)
        fonte_header.setBold(True)

        # Cabeçalho e moldura individual de cada coluna de dia
        # Azul royal vibrante (veja outras opções abaixo)
        cor_header_fundo = QColor("#3f557a")
        cor_header_texto = QColor("#FFFFFF")
        pen_header = QPen(cor_header_fundo.darker(115), 1.0)

        for dia, x, larg in zip(dias, x_dias, larguras_dias):
            self.scene_grade.addRect(
                x, 0, larg, self.ALTURA_HEADER_DIA, pen_borda, cor_header_fundo
            )
            txt = self.scene_grade.addText(dia.capitalize(), fonte_header)
            txt.setDefaultTextColor(cor_header_texto)
            txt.setPos(x + 8, 6)

            # Bordas esquerda e direita da coluna
            self.scene_grade.addLine(
                x, y_inicio_grade, x, altura_total, pen_borda)
            self.scene_grade.addLine(
                x + larg, y_inicio_grade, x + larg, altura_total, pen_borda
            )

        # Linhas horizontais de hora apenas dentro de cada coluna (mantendo o espaço limpo)
        fonte_hora = QFont()
        fonte_hora.setPointSize(8)
        for h in range(self.HORA_INICIO, self.HORA_FIM + 1):
            y = y_inicio_grade + \
                (h - self.HORA_INICIO) * self.ALTURA_HORA
            for x, larg in zip(x_dias, larguras_dias):
                self.scene_grade.addLine(x, y, x + larg, y, pen_hora)

            if h < self.HORA_FIM:
                lbl = self.scene_grade.addText(f"{h:02d}:00", fonte_hora)
                lbl.setDefaultTextColor(QColor("#555555"))
                lbl.setPos(8, y + 2)

    @staticmethod
    def _alocar_sub_colunas(
        eventos: List[Tuple[Disciplina, int, Horario]]
    ) -> Tuple[List[int], int]:
        """Aloca cada evento na primeira sub-coluna sem interseção temporal."""
        if not eventos:
            return [], 1

        colunas_horarios: List[List[Horario]] = []
        sub_cols: List[int] = []

        for _, _, h in eventos:
            col_escolhida = None
            for idx, horarios_na_col in enumerate(colunas_horarios):
                if not any(h.conflita_com(existente) for existente in horarios_na_col):
                    col_escolhida = idx
                    horarios_na_col.append(h)
                    break
            if col_escolhida is None:
                col_escolhida = len(colunas_horarios)
                colunas_horarios.append([h])
            sub_cols.append(col_escolhida)

        return sub_cols, len(colunas_horarios)

    def _ao_mover_bloco(self, disc_id: str, idx: int, novo_horario: Horario) -> None:
        self.horario_alterado.emit(disc_id, idx, novo_horario)

    def _abrir_menu_contexto(self, disc: Disciplina, global_pos) -> None:
        menu = QMenu(self)

        # 1. Editar disciplina (abre o diálogo direto na aba)
        acao_editar = menu.addAction("Editar...")
        acao_editar.triggered.connect(
            lambda: self.menu_disciplina_solicitado.emit(disc, global_pos)
        )

        # 2. Adicionar docente (submenu em ordem alfabética sem acento)
        submenu_doc = menu.addMenu("Adicionar docentes")
        docentes_ordenados = sorted(
            self.service.docentes,
            key=lambda d: normalizar_texto(d.nome),
        )
        ids_atuais = {a.docente_id for a in disc.atribuicoes}

        if not docentes_ordenados:
            vazio = submenu_doc.addAction("(Nenhum docente cadastrado)")
            vazio.setEnabled(False)
        else:
            for doc in docentes_ordenados:
                acao = submenu_doc.addAction(doc.nome)
                acao.setCheckable(True)
                acao.setChecked(doc.id in ids_atuais)
                acao.triggered.connect(
                    lambda checked=False, d_id=doc.id: self._atribuir_docente_rapido(
                        disc, d_id
                    )
                )

        # 3. Limpar docente (remove todas as atribuições da disciplina)
        acao_limpar = menu.addAction("Remover docentes")
        acao_limpar.setEnabled(bool(disc.atribuicoes))
        acao_limpar.triggered.connect(lambda: self._limpar_docentes(disc))

        if self.menu_extra:
            menu.addSeparator()
            self.menu_extra(menu, disc)

        menu.exec(global_pos)

    def _atribuir_docente_rapido(self, disc: Disciplina, docente_id: str) -> None:
        ja_tem = any(a.docente_id == docente_id for a in disc.atribuicoes)
        if ja_tem:
            novas = [
                a for a in disc.atribuicoes if a.docente_id != docente_id
            ]
        else:
            # Usa os créditos/carga horária da disciplina se existirem; senão 0
            creditos = getattr(disc, "creditos", 0)
            carga_horaria = getattr(disc, "carga_horaria", 0)
            novas = list(disc.atribuicoes) + [
                Atribuicao(
                    docente_id=docente_id,
                    creditos=creditos,
                    carga_horaria=carga_horaria,
                )
            ]

        self.service.definir_atribuicoes(disc.id, novas)
        self.docente_atribuido.emit(disc.id, docente_id)

    def _limpar_docentes(self, disc: Disciplina) -> None:
        self.service.definir_atribuicoes(disc.id, [])
        self.docente_atribuido.emit(disc.id, "")

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            # Se clicou em um texto/filho dentro do bloco, sobe até o item pai
            disc = None
            while item is not None:
                dado = item.data(0)
                if dado is not None:
                    disc = dado
                    break
                item = item.parentItem()

            # 1. Verifica se clicou em um bloco de disciplina já existente
            if disc is not None:
                self.disciplina_ctrl_clicada.emit(disc)
                event.accept()
                return

            # 2. Caso contrário, calcula o dia e a hora correspondentes ao clique no vazio
            # Ctrl + clique no vazio -> converte para coordenadas da cena
            scene_pos = self.mapToScene(pos)
            dia_hora = self._dia_hora_em(scene_pos)
            if dia_hora is not None:
                dia, hora = dia_hora
                self.vazio_ctrl_clicado.emit(dia, hora)
                event.accept()
                return

        super().mousePressEvent(event)

    def _dia_hora_em(self, scene_pos: QPointF) -> Optional[Tuple[str, int]]:
        y_inicio_grade = self.ALTURA_HEADER_DIA + self.GAP_HEADER_GRADE
        y_fim_grade = y_inicio_grade + \
            (self.HORA_FIM - self.HORA_INICIO) * self.ALTURA_HORA

        # Fora da área vertical dos horários (ex.: cabeçalho dos dias)
        if scene_pos.y() < y_inicio_grade or scene_pos.y() >= y_fim_grade:
            return None

        # Descobre em qual coluna de dia o X caiu (ignorando os gaps entre dias)
        dia_clicado = None
        for dia, x, larg in zip(
            self._ultimos_dias, self._ultimos_x_dias, self._ultimas_larguras_dias
        ):
            if x <= scene_pos.x() <= x + larg:
                dia_clicado = dia
                break

        if dia_clicado is None:
            return None

        hora_offset = int((scene_pos.y() - y_inicio_grade) // self.ALTURA_HORA)
        hora = self.HORA_INICIO + hora_offset
        if not (self.HORA_INICIO <= hora < self.HORA_FIM):
            return None

        return dia_clicado, hora

    # bug: às vezes não muda o cursor, mesmo com o ctrl pressionado
    # def keyPressEvent(self, event) -> None:
    #     if event.key() == Qt.Key.Key_Control:
    #         self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
    #     super().keyPressEvent(event)

    # def keyReleaseEvent(self, event) -> None:
    #     if event.key() == Qt.Key.Key_Control:
    #         self.viewport().unsetCursor()
    #     super().keyReleaseEvent(event)

    # def leaveEvent(self, event) -> None:
    #     # Garante que o cursor volte ao normal se o mouse sair da agenda com Ctrl pressionado
    #     self.viewport().unsetCursor()
    #     super().leaveEvent(event)
