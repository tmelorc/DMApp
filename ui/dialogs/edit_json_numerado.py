from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QPlainTextEdit, QWidget


class EditorNumerado(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.margem = QWidget(self)
        self.margem.installEventFilter(self)
        self.blockCountChanged.connect(self._ajustar_largura)
        self.updateRequest.connect(self._atualizar_margem)
        self.cursorPositionChanged.connect(self.margem.update)
        self._ajustar_largura()

    def _largura(self) -> int:
        digitos = len(str(self.blockCount()))
        return 16 + self.fontMetrics().horizontalAdvance("9") * digitos

    def _ajustar_largura(self) -> None:
        self.setViewportMargins(self._largura(), 0, 0, 0)

    def _atualizar_margem(self, *_) -> None:
        self._ajustar_largura()  # acompanha o zoom
        self.margem.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        r = self.contentsRect()
        self.margem.setGeometry(
            QRect(r.left(), r.top(), self._largura(), r.height()))

    def eventFilter(self, obj, event) -> bool:
        if obj is self.margem and event.type() == event.Type.Paint:
            self._pintar_numeros()
            return True
        return super().eventFilter(obj, event)

    def _pintar_numeros(self) -> None:
        self.margem.resize(self._largura(), self.margem.height())
        p = QPainter(self.margem)
        p.fillRect(self.margem.rect(), QColor("#EEEEEE"))
        p.setPen(QColor("#777777"))
        p.setFont(self.font())

        bloco = self.firstVisibleBlock()
        linha_atual = self.textCursor().blockNumber()
        while bloco.isValid():
            topo = self.blockBoundingGeometry(bloco).translated(
                self.contentOffset()).top()
            if topo > self.margem.height():
                break
            fonte = self.font()
            fonte.setBold(bloco.blockNumber() == linha_atual)
            p.setFont(fonte)
            p.setPen(QColor("#ff0000" if bloco.blockNumber() == linha_atual
                            else "#777777"))
            p.drawText(0, int(topo), self.margem.width() - 8,
                       self.fontMetrics().height(),
                       Qt.AlignmentFlag.AlignRight,
                       str(bloco.blockNumber() + 1))
            bloco = bloco.next()
