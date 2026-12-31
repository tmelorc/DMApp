from typing import Callable, List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem,
    QMenu,
    QWidget,
)

from core.models import Disciplina, Horario


class CourseBlockItem(QGraphicsRectItem):
    def __init__(
        self,
        tipo: str,
        disciplina: Disciplina,
        curso: str,
        horario_idx: int,
        rect: QRectF,
        cor_hex: str,
        dias_semana: List[str],
        hora_inicio_grade: int,
        hora_fim_grade: int,
        largura_header_hora: float,
        altura_header_dia: float,
        x_dias: List[float],
        larguras_dias: List[float],
        altura_hora: float,
        mostrar_docentes: bool = True,
        nomes_docentes: Optional[List[str]] = None,
        em_conflito: bool = False,
        on_moved: Optional[Callable[[str, int, Horario], None]] = None,
        on_context_menu: Optional[Callable[[
            Disciplina, QPointF], None]] = None,
    ):
        super().__init__(rect)
        self.disciplina = disciplina
        self.curso = curso
        self.ano = self.disciplina.ano
        self.tipo = tipo
        self.horario_idx = horario_idx
        self.horario = disciplina.horarios[horario_idx]
        self.duracao = max(1, self.horario.fim - self.horario.inicio)

        self.dias_semana = dias_semana
        self.hora_inicio_grade = hora_inicio_grade
        self.hora_fim_grade = hora_fim_grade
        self.largura_header_hora = largura_header_hora
        self.altura_header_dia = altura_header_dia
        self.x_dias = x_dias
        self.larguras_dias = larguras_dias
        self.altura_hora = altura_hora

        self.mostrar_docentes = mostrar_docentes
        self.nomes_docentes = nomes_docentes or []
        self.em_conflito = em_conflito
        self.on_moved = on_moved
        self.on_context_menu = on_context_menu

        self.cor_fundo = QColor(cor_hex)
        self.cor_fundo.setAlpha(220)

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
        )
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip(self._montar_tooltip())

    def _montar_tooltip(self) -> str:
        doc_txt = ", ".join(
            self.nomes_docentes) if self.nomes_docentes else ""
        return (
            f"<b>{self.disciplina.nome}</b><br>"
            f"Curso: <b>{self.curso}</b><br>"
            f"Depto: {self.disciplina.departamento}<br>"
            f"<b>Ano: {self.disciplina.ano}º | Sem: {self.disciplina.semestre}º</b><br>"
            f"Mod: {self.disciplina.modalidade}<br>"
            f"Horário: {self.horario.dia} {self.horario.inicio:02d}:00–{self.horario.fim:02d}:00<br>"
            f"Docente(s): {doc_txt}"
        )

    def _coluna_para_x(self, x: float) -> int:
        for i, (x_ini, larg) in enumerate(zip(self.x_dias, self.larguras_dias)):
            if x_ini <= x < x_ini + larg:
                return i
        if x < self.x_dias[0]:
            return 0
        return len(self.dias_semana) - 1

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: Optional[QWidget] = None,
    ) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()

        painter.setBrush(QBrush(self.cor_fundo))
        if self.em_conflito:
            pen = QPen(QColor("#D32F2F"), 2.5)
        elif self.isSelected():
            pen = QPen(QColor("#1A237E"), 2.0)
        else:
            pen = QPen(self.cor_fundo.darker(130), 1.0)
        painter.setPen(pen)
        painter.drawRoundedRect(r, 5, 5)

        texto_rect = r.adjusted(5, 3, -5, -3)
        painter.setPen(QColor("#111111"))

        # Informação textual: texto, cor, negrito, italico, tamanho
        modalidade = ""
        if self.tipo == "grade":
            modalidade = f" ({self.disciplina.modalidade})"

        linhas = [(self.disciplina.nome, "#000000", True, False, 10)]

        if self.tipo == "distro":
            linhas.append((self.curso, "#000000", False, True, 10))
        linhas.append(
            (f"{self.disciplina.ano}º ano{modalidade} • {self.disciplina.carga_horaria}h",
             "#000000", False, False, 9)
        )
        if self.tipo == "grade":
            linhas.append((f"\n{self.disciplina.departamento}",
                          "#000000", False, True, 10))
        if self.mostrar_docentes or self.tipo == "distro":
            doc_str = ", ".join(
                self.nomes_docentes) if self.nomes_docentes else "(sem docente)"
            linhas.append((doc_str, "#111111", True, False, 10))

        self._texto_linhas_coloridas(painter, r.adjusted(5, 3, -5, -3), linhas)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.setZValue(100)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setZValue(1)

        if event.button() != Qt.MouseButton.LeftButton:
            return

        scene_top_left = self.mapToScene(self.rect().topLeft())
        col = self._coluna_para_x(
            scene_top_left.x() + self.rect().width() / 2.0)
        novo_dia = self.dias_semana[col]

        hora_offset = round(
            (scene_top_left.y() - self.altura_header_dia) / self.altura_hora)
        nova_hora_inicio = self.hora_inicio_grade + hora_offset
        nova_hora_inicio = max(
            self.hora_inicio_grade,
            min(self.hora_fim_grade - self.duracao, nova_hora_inicio),
        )
        nova_hora_fim = nova_hora_inicio + self.duracao

        novo_horario = Horario(
            dia=novo_dia, inicio=nova_hora_inicio, fim=nova_hora_fim)
        if self.on_moved:
            self.on_moved(self.disciplina.id, self.horario_idx, novo_horario)

    def contextMenuEvent(self, event) -> None:
        if self.on_context_menu:
            self.on_context_menu(self.disciplina, event.screenPos())

    def _texto_linhas_coloridas(self, painter: QPainter, area: QRectF, linhas) -> None:
        painter.save()
        painter.setClipRect(area)  # o texto não sai do bloco

        flags = (Qt.AlignmentFlag.AlignLeft |
                 Qt.AlignmentFlag.AlignTop |
                 Qt.TextFlag.TextWordWrap)
        restante = QRectF(area)

        for texto, cor, negrito, italico, tamanho in linhas:
            fonte = QFont()
            fonte.setPointSize(tamanho)
            fonte.setBold(negrito)
            fonte.setItalic(italico)
            painter.setFont(fonte)
            painter.setPen(QColor(cor))

            # drawText devolve o retângulo que o texto ocupou
            usado = painter.drawText(restante, flags, texto)
            restante.setTop(usado.bottom() + 1)
            if restante.height() <= 0:
                break

        painter.restore()
