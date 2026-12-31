"""Janela com dois editores JSON lado a lado (Distro e Grade)."""

import json
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFontDatabase, QKeySequence, QShortcut, QTextCursor,
    QTextDocument, QTextFormat,
)
from PyQt6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSplitter, QTextEdit, QVBoxLayout, QWidget,
)

from ui.dialogs.edit_json import JsonHighlighter
from ui.dialogs.edit_json_numerado import EditorNumerado


class PainelJson(QWidget):
    """Um editor com título, busca e botão Salvar próprios."""

    salvo = pyqtSignal(str)  # "distro" ou "grade"

    def __init__(self, tipo: str, caminho: Path | None, parent=None):
        super().__init__(parent)
        self.tipo = tipo
        self.caminho = Path(caminho) if caminho else None

        layout = QVBoxLayout(self)

        topo = QHBoxLayout()
        self.titulo = QLabel()
        # self.titulo.setStyleSheet("{font-size: 14px;}")
        self.btn_salvar = QPushButton("Salvar")
        self.btn_salvar.setAutoDefault(False)
        self.btn_salvar.clicked.connect(lambda _: self.salvar())
        topo.addWidget(self.titulo, 1)
        topo.addWidget(self.btn_salvar)
        layout.addLayout(topo)

        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar (Enter / Shift+Enter)")
        self.busca.setClearButtonEnabled(True)
        self.busca.returnPressed.connect(self.buscar)
        layout.addWidget(self.busca)

        self.editor = EditorNumerado()
        self.fonte = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.FixedFont)
        self.fonte.setPointSize(13)
        self.editor.setFont(self.fonte)
        self.destaque = JsonHighlighter(self.editor.document())
        layout.addWidget(self.editor)

        if self.caminho:
            self.editor.setPlainText(
                self.caminho.read_text(encoding="utf-8"))
        else:
            self.editor.setPlaceholderText("Arquivo ainda sem nome.")
            self.editor.setReadOnly(True)
            self.btn_salvar.setEnabled(False)

        self.editor.cursorPositionChanged.connect(self._destacar_linha)
        self.editor.modificationChanged.connect(self._atualizar_titulo)
        self._destacar_linha()
        self._atualizar_titulo()
        self._criar_atalhos()

    def _criar_atalhos(self) -> None:
        # valem apenas para o painel que está com o foco
        for tecla, acao in (
            ("Ctrl+S", self.salvar),
            ("Ctrl+F", self.focar_busca),
            ("Ctrl++", self.editor.zoomIn),
            ("Ctrl+=", self.editor.zoomIn),
            ("Ctrl+-", self.editor.zoomOut),
            ("Ctrl+0", lambda: self.editor.setFont(self.fonte)),
        ):
            atalho = QShortcut(QKeySequence(tecla), self, activated=acao)
            atalho.setContext(
                Qt.ShortcutContext.WidgetWithChildrenShortcut)

    def _atualizar_titulo(self, *_) -> None:
        nome = self.caminho.name if self.caminho else "(sem nome)"
        marca = "*" if self.editor.document().isModified() else ""
        # self.titulo.setStyleSheet("{font-size: 14px;}")
        self.titulo.setText(f"<b>{self.tipo.capitalize()}</b>: {nome}{marca}")

    def _destacar_linha(self) -> None:
        selecao = QTextEdit.ExtraSelection()
        selecao.format.setBackground(QColor("#FFF3C4"))
        selecao.format.setProperty(
            QTextFormat.Property.FullWidthSelection, True)
        selecao.cursor = self.editor.textCursor()
        selecao.cursor.clearSelection()
        self.editor.setExtraSelections([selecao])

    def focar_busca(self) -> None:
        selecionado = self.editor.textCursor().selectedText()
        if selecionado:
            self.busca.setText(selecionado)
        self.busca.setFocus()
        self.busca.selectAll()

    def buscar(self) -> None:
        termo = self.busca.text()
        if not termo:
            return
        atras = bool(QApplication.keyboardModifiers()
                     & Qt.KeyboardModifier.ShiftModifier)
        opcoes = (QTextDocument.FindFlag.FindBackward if atras
                  else QTextDocument.FindFlag(0))
        if self.editor.find(termo, opcoes):
            return

        anterior = self.editor.textCursor()
        cursor = self.editor.textCursor()
        cursor.movePosition(
            QTextCursor.MoveOperation.End if atras
            else QTextCursor.MoveOperation.Start)
        self.editor.setTextCursor(cursor)
        if not self.editor.find(termo, opcoes):
            self.editor.setTextCursor(anterior)
            QApplication.beep()

    def salvar(self) -> bool:
        if not self.caminho:
            return False
        texto = self.editor.toPlainText()
        try:
            json.loads(texto)
            self.caminho.write_text(texto, encoding="utf-8")
        except json.JSONDecodeError as exc:
            QMessageBox.warning(
                self, "JSON inválido",
                f"Linha {exc.lineno}, coluna {exc.colno}: {exc.msg}")
            return False
        except OSError as exc:
            QMessageBox.critical(self, "Erro ao salvar", str(exc))
            return False
        self.editor.document().setModified(False)
        self.salvo.emit(self.tipo)
        return True


class JsonDuploDialog(QDialog):
    def __init__(self, caminho_distro, caminho_grade, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar JSON")
        self.setWindowFlags(Qt.WindowType.Window)
        self.resize(1300, 750)

        self.paineis = [
            PainelJson("distro", caminho_distro),
            PainelJson("grade", caminho_grade),
        ]
        divisor = QSplitter(Qt.Orientation.Horizontal)
        for painel in self.paineis:
            divisor.addWidget(painel)
        QVBoxLayout(self).addWidget(divisor)

    def keyPressEvent(self, event) -> None:
        # impede que o Enter da busca acione um botão do diálogo
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            event.accept()
            return
        super().keyPressEvent(event)

    def reject(self) -> None:
        """Esc e o X da janela: pergunta se houver texto não salvo."""
        pendentes = [p for p in self.paineis
                     if p.editor.document().isModified()]
        if pendentes:
            resp = QMessageBox.question(
                self, "Alterações não salvas",
                "Salvar as alterações antes de fechar?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if resp == QMessageBox.StandardButton.Save:
                if not all([p.salvar() for p in pendentes]):
                    return
            elif resp != QMessageBox.StandardButton.Discard:
                return
        super().reject()
