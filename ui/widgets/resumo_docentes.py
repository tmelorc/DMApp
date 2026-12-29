"""Resumo lateral da aba Docentes: cartões por área e gráfico de créditos."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget


class GraficoAreas(QWidget):
    """Barras horizontais de créditos por área (1º e 2º semestres)."""

    ALTURA_GRUPO = 44

    def __init__(self):
        super().__init__()
        self.dados: list[tuple[str, float, float, str]] = []

    def definir(self, dados: list[tuple[str, float, float, str]]) -> None:
        self.dados = dados
        self.setFixedHeight(self.ALTURA_GRUPO * len(dados))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        maximo = max((max(s1, s2)
                     for _, s1, s2, _ in self.dados), default=0) or 1
        largura = self.width() - 40  # reserva espaço para o número

        for i, (area, s1, s2, cor) in enumerate(self.dados):
            topo = i * self.ALTURA_GRUPO
            p.setPen(self.palette().windowText().color())
            p.drawText(0, topo + 12, area)

            for j, valor in enumerate((s1, s2)):
                y = topo + 17 + j * 12
                cor_barra = QColor(cor)
                # 2º sem. mais claro
                cor_barra.setAlpha(255 if j == 0 else 120)
                comprimento = largura * valor / maximo
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(cor_barra)
                p.drawRoundedRect(QRectF(0, y, comprimento, 9), 4, 4)
                p.setPen(self.palette().windowText().color())
                p.drawText(int(comprimento) + 6, y + 9, f"{valor:g}")


class ResumoDocentes(QScrollArea):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        conteudo = QWidget()
        layout = QVBoxLayout(conteudo)
        layout.setContentsMargins(0, 8, 0, 0)

        lbl_titulo_resumo = QLabel("<b>Resumo</b>")
        lbl_titulo_resumo.setStyleSheet(
            "font-weight: 700; font-size: 16px; color: #1E293B; border: none;"
        )
        layout.addWidget(lbl_titulo_resumo)
        self.cartoes = QVBoxLayout()
        layout.addLayout(self.cartoes)

        layout.addWidget(QLabel("<b>Créditos por área</b>"))
        layout.addWidget(QLabel("1º sem. | 2º sem."))
        self.grafico = GraficoAreas()
        layout.addWidget(self.grafico)
        layout.addStretch()
        self.setWidget(conteudo)

    def atualizar(self, docentes: list) -> None:
        por_area: dict[str, list[float]] = {}  # área: [qtd, sem. 1, sem. 2]
        for doc in docentes:
            soma = por_area.setdefault(doc.area or "Sem área", [0, 0, 0])
            soma[0] += 1
            soma[1] += doc.creditos_atribuidos.get("semestre_1", 0)
            soma[2] += doc.creditos_atribuidos.get("semestre_2", 0)

        while self.cartoes.count():
            widget = self.cartoes.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

        padrao = self.theme.get("areas_docentes", "padrao", "#222222")
        dados_grafico = []
        for area in sorted(por_area):
            qtd, s1, s2 = por_area[area]
            cor = self.theme.get("areas_docentes", area, padrao)
            self._cartao(area, qtd, s1, s2, cor)
            dados_grafico.append((area, s1, s2, cor))

        totais = [sum(v[i] for v in por_area.values()) for i in range(3)]
        cor_total = self.theme.get("interface", "header_fundo", "#3F557A")
        self._cartao("Total", *totais, cor_total)
        self.grafico.definir(dados_grafico)

    def _cartao(self, titulo, qtd, s1, s2, cor) -> None:
        cartao = QLabel(
            f"<b>{titulo}</b> · {qtd:g} docente(s)<br>"
            f"1º: <b>{s1:g}</b> &nbsp; 2º: <b>{s2:g}</b> &nbsp; "
            f"Total: <b>{s1 + s2:g}</b> cr")
        cartao.setWordWrap(True)
        cartao.setStyleSheet(
            f"background: {cor}; color: white; border-radius: 8px; padding: 8px;")
        self.cartoes.addWidget(cartao)
