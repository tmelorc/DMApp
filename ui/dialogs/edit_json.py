import json
from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QFontDatabase, QKeySequence, QShortcut, QTextFormat, QTextCursor, QTextDocument
from PyQt6.QtCore import QRegularExpression, Qt
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QMessageBox, QPlainTextEdit, QVBoxLayout, QTextEdit, QLineEdit, QApplication, QWidget
)


from ui.dialogs.edit_json_numerado import EditorNumerado


class JsonHighlighter(QSyntaxHighlighter):
    # Um só padrão: assim, números dentro de textos não são coloridos à parte
    PADRAO = QRegularExpression(
        r'(?<chave>"(?:\\.|[^"\\])*"(?=\s*:))'
        r'|(?<texto>"(?:\\.|[^"\\])*")'
        r'|(?<numero>-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b)'
        r'|(?<literal>\b(?:true|false|null)\b)'
        r'|(?<pontuacao>[{}\[\]:,])'
    )

    CORES = {
        "chave": "#1565C0",
        "texto": "#2E7D32",
        "numero": "#C62828",
        "literal": "#6A1B9A",
        "pontuacao": "#757575",
    }

    def highlightBlock(self, linha: str) -> None:
        iterador = self.PADRAO.globalMatch(linha)
        while iterador.hasNext():
            m = iterador.next()
            for nome, cor in self.CORES.items():
                if m.capturedStart(nome) >= 0:
                    formato = QTextCharFormat()
                    formato.setForeground(QColor(cor))
                    if nome == "chave":
                        formato.setFontWeight(QFont.Weight.Bold)
                    self.setFormat(
                        m.capturedStart(), m.capturedLength(), formato)
                    break


class JsonEditorDialog(QDialog):
    def __init__(self, caminho: Path, parent=None):
        super().__init__(parent)
        self.caminho = Path(caminho)
        self.setWindowTitle(self.caminho.name)
        self.resize(1200, 700)

        self.setWindowFlags(Qt.WindowType.Window)
        # self.setWindowFlags(self.windowFlags() |
        #                     Qt.WindowType.WindowMinMaxButtonsHint)

        layout = QVBoxLayout(self)
        # self.editor = QPlainTextEdit()
        self.editor = EditorNumerado()
        self.destaque = JsonHighlighter(self.editor.document())
        # self.editor.setFont(QFontDatabase.systemFont(
        # QFontDatabase.SystemFont.FixedFont))
        fonte = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        fonte.setPointSize(12)  # ajuste ao seu gosto
        self.editor.setFont(fonte)

        QShortcut(QKeySequence("Ctrl+0"), self,
                  activated=lambda: self.editor.setFont(fonte))

        for atalho, acao in (("Ctrl++", self.editor.zoomIn),
                             ("Ctrl+=", self.editor.zoomIn),
                             ("Ctrl+-", self.editor.zoomOut)):
            QShortcut(QKeySequence(atalho), self, activated=acao)
        self.editor.setPlainText(self.caminho.read_text(encoding="utf-8"))
        self.editor.cursorPositionChanged.connect(self._destacar_linha)
        self._destacar_linha()

        self.busca = QLineEdit()
        self.busca.setPlaceholderText(
            "Buscar... (Enter: próxima | Shift+Enter: anterior)")
        self.busca.setClearButtonEnabled(True)
        self.busca.hide()
        self.busca.returnPressed.connect(self._buscar)

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._abrir_busca)

        layout.addWidget(self.busca)
        layout.addWidget(self.editor)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel)
        # for botao in botoes.buttons():
        #     botao.setAutoDefault(False)
        #     botao.setDefault(False)
        botoes.accepted.connect(self._salvar)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def _salvar(self) -> None:
        print('executado _salvar')
        texto = self.editor.toPlainText()
        try:
            json.loads(texto)
        except json.JSONDecodeError as exc:
            QMessageBox.warning(
                self, "JSON inválido",
                f"Linha {exc.lineno}, coluna {exc.colno}: {exc.msg}")
            return
        self.caminho.write_text(texto, encoding="utf-8")
        self.accept()

    def reject(self) -> None:
        print('executado reject')
        if self.busca.isVisible():
            self.busca.hide()
            self.editor.setFocus()
            return
        if self.editor.document().isModified():
            resp = QMessageBox.question(
                self,
                "Alterações não salvas",
                "Deseja salvar as alterações antes de fechar?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if resp == QMessageBox.StandardButton.Save:
                self._salvar()  # se o JSON for inválido, a janela continua aberta
                return
            if resp != QMessageBox.StandardButton.Discard:
                return

        super().reject()

    def _destacar_linha(self) -> None:
        selecao = QTextEdit.ExtraSelection()
        selecao.format.setBackground(QColor("#FFF3C4"))
        selecao.format.setProperty(
            QTextFormat.Property.FullWidthSelection, True)
        selecao.cursor = self.editor.textCursor()
        selecao.cursor.clearSelection()
        self.editor.setExtraSelections([selecao])

    def _abrir_busca(self) -> None:
        selecionado = self.editor.textCursor().selectedText()
        if selecionado:
            self.busca.setText(selecionado)
        self.busca.show()
        self.busca.setFocus()
        self.busca.selectAll()

    def _buscar(self) -> None:
        print('executado _buscar')
        termo = self.busca.text()
        if not termo:
            return

        atras = bool(QApplication.keyboardModifiers()
                     & Qt.KeyboardModifier.ShiftModifier)
        opcoes = (QTextDocument.FindFlag.FindBackward if atras
                  else QTextDocument.FindFlag(0))

        if not self.editor.find(termo, opcoes):
            # chegou ao fim (ou ao início): recomeça do outro lado
            anterior = self.editor.textCursor()
            cursor = self.editor.textCursor()
            cursor.movePosition(
                QTextCursor.MoveOperation.End if atras
                else QTextCursor.MoveOperation.Start)
            self.editor.setTextCursor(cursor)

            if not self.editor.find(termo, opcoes):
                self.editor.setTextCursor(anterior)
                QApplication.beep()

    def keyPressEvent(self, event) -> None:
        enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        if enter and self.busca.hasFocus():
            event.accept()  # o Enter não chega ao botão padrão
            return
        super().keyPressEvent(event)
