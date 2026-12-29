# Relatório de análise: DMApp

**Gerenciador de Distribuição de Disciplinas e Grade Horária (Python + PyQt6)**
Data da análise: 23/12/2026

## 1. Resumo

A base do projeto é boa: há separação entre modelos, persistência, serviço e interface, uso de `dataclass`, `pathlib` e sinais do Qt. Porém, **a versão atual não deve ser usada com dados reais**, porque há falhas que apagam informação sem avisar e funções centrais que não fazem nada.

Os cinco problemas mais urgentes:

1. **Atribuir ou remover docentes não funciona**, e por isso cargas e conflitos ficam sempre zerados.
2. O editor de disciplinas **apaga os horários** da disciplina editada.
3. O botão **“Salvar como…” não grava o arquivo**, mas fecha a janela como se tivesse gravado.
4. Salvar **descarta os metadados** dos JSON e o campo **área** de todos os docentes.
5. O botão **“Adicionar” disciplina** copia a disciplina anterior por cima da nova, inclusive o ID.

### Como a análise foi feita

- Leitura do código Python e inspeção dos arquivos JSON.
- A sintaxe de todos os arquivos `.py` foi verificada.
- O PyQt6 não pôde ser instalado no ambiente, então **a interface não foi aberta**.
- Itens marcados com ✅ foram reproduzidos executando o código do projeto sobre uma cópia dos dados, com substitutos simples no lugar dos componentes Qt.
- Itens marcados com 🔎 vêm da leitura do código e do comportamento conhecido do Qt. Vale confirmá-los na tela.

Seu zip original não foi alterado.

---

## 2. Análise dos recursos

| Recurso | Situação | Observação |
|---|---|---|
| Abrir Grade / Distro | Parcial | Abre, mas ignora os metadados e não avisa sobre alterações pendentes |
| Salvar (Ctrl+S) | **Com perda de dados** | B4, B6, B7 |
| Recarregar JSON | Arriscado | Descarta alterações sem confirmar; erro de leitura não é tratado |
| Obter JSON do servidor | Parcial | B16 |
| Aba Distro: visualização | Parcial | Com os dados de 2027, mostra no máximo 13 de 48 disciplinas (B9) |
| Aba Grade: visualização e resumo | Funciona | Departamentos novos podem vir desmarcados (B14) |
| Arrastar horários | Parcial | Um clique simples já marca alteração (B12) |
| Atribuir docentes (menu e diálogo) | **Não funciona** | B1 |
| Contador de créditos por docente | **Não funciona** | B1 |
| Detecção de conflitos | **Não funciona** | B1 |
| Editar disciplina (botão direito) | Parcial | Não marca como alterado (B2) |
| Editor de Disciplinas | **Com perda de dados** | B3, B5, B8 |
| Filtros e busca | Funcionam, em geral | A busca do editor não ignora acentos |
| Atalhos (Ctrl+1–4, Ctrl+0, Alt+1/2, F2) | Parecem corretos 🔎 | Não estão documentados na interface |
| Menus “Exibir” e “Docentes” | Vazios | Implementar ou ocultar |
| Sobre | Funciona 🔎 | Poderia mostrar a versão |

---

## 3. Bugs críticos

### B1. `service.disciplinas` está sempre vazia ✅
**Onde:** `core/service.py`

A lista é criada vazia no `__init__` e nunca é preenchida. Os dados ficam em `disciplinas_grade` e `disciplinas_distro`, mas estes métodos usam a lista vazia:

- `get_disciplina()` devolve sempre `None`;
- `definir_atribuicoes()` não faz nada;
- `recalcular_cargas()` zera todos os docentes;
- `detectar_conflitos_docentes()` devolve sempre um conjunto vazio.

**Cuidado na correção:** grade e distro têm **IDs repetidos** (13 nos dados de 2027). Não basta juntar as duas listas. Passe o próprio objeto:

```python
def definir_atribuicoes(self, disc: Disciplina, atribuicoes: list[Atribuicao]) -> None:
    disc.atribuicoes = atribuicoes
    disc.status = "atribuida" if atribuicoes else "pendente"
    self.recalcular_cargas()
    if any(d is disc for d in self.disciplinas_distro):
        self.dirty_distro = True
    else:
        self.dirty_grade = True
```

Em `recalcular_cargas()` e `detectar_conflitos_docentes()`, use `self.disciplinas_distro` (assumindo que a distribuição de docentes é feita na Distro).

Em um teste só com essa lista, o arquivo `distro-2027` passou a mostrar 2 disciplinas em conflito no 2º semestre e as cargas deixaram de ser zero.

### B2. Alterações do diálogo não marcam o arquivo como modificado ✅
**Onde:** `service.py` e `edit_course_dialog.py`

A `@property dirty` foi definida **dentro** do `__init__`, por erro de indentação, então não existe na classe. `self.dirty = True` cria um atributo comum que ninguém lê. Resultado: nome, horários e outros campos mudam na tela, o “Salvar” não grava e o programa fecha sem perguntar.

```python
class DMService:
    def __init__(self, repo):
        ...

    @property
    def dirty(self) -> bool:          # no nível da classe
        return self.dirty_grade or self.dirty_distro
```

Depois, troque `self.dirty = True` por `dirty_grade` ou `dirty_distro`, conforme a origem.

### B3. Editor de Disciplinas apaga os horários ✅
**Onde:** `disciplinas_editor_dialog.py`, `_salvar_form_na_atual`

As células são criadas com `setCellWidget`, mas lidas com `item()`, que devolve `None` nesse caso. Todas as linhas são puladas. No teste, uma disciplina com 2 horários ficou com 0. Isso acontece **só de selecionar outra disciplina** na lista, e se torna permanente ao salvar.

```python
sp_inicio = self.tbl_horarios.cellWidget(row, 1)
sp_fim = self.tbl_horarios.cellWidget(row, 2)
```

### B4. Metadados dos JSON são perdidos ao salvar ✅
**Onde:** `repository.py`

`carregar_disciplinas` nunca guarda o `meta`. Ao salvar, sobra apenas `{"tipo": "grade"}`: somem `ano`, `versao_schema`, `modalidades` e `dias_semana`.

Há um segundo efeito: como `grade_meta` fica vazio, o programa usa os padrões, de segunda a sexta. **As aulas de sábado da Distro (2 nos dados de 2027) não aparecem.**

**Correção:** devolver o `meta` junto com as disciplinas e guardá-lo em `grade_meta` ou `distro_meta` depois de validar o tipo. A aba Distro deve usar os dias e modalidades do meta da própria Distro.

### B5. “Salvar como…” não grava nada ✅
**Onde:** `disciplinas_editor_dialog.py`, `_salvar_como`

O método chama `service.salvar()`, que só grava se `dirty_grade` for verdadeiro, e isso não é definido antes. O arquivo não é criado, o caminho atual muda e a janela fecha.

```python
self.service.repo.salvar_disciplinas(self._disciplinas, path=destino, tipo="grade")
self.service.disciplinas_grade = self._disciplinas
self.service.repo.grade_path = destino
self.service.dirty_grade = False
```

Só atualize o estado **depois** que a gravação der certo.

### B6. A área dos docentes é apagada ✅
**Onde:** `models.py`, `Docente.to_dict`

O campo `area` é lido, mas não é escrito. Depois de um salvamento da Distro, todos os docentes perdem a área (e a cor na lista).

```python
"area": self.area,
```

### B7. Gravação direta sobre o arquivo original 🔎
`open("w")` esvazia o arquivo antes de escrever. Uma queda ou erro no meio deixa o JSON corrompido. Grave em um temporário e substitua:

```python
tmp = destino.with_suffix(".json.tmp")
with tmp.open("w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
tmp.replace(destino)
```

Também vale manter uma cópia `.bak`.

### B8. “Adicionar” disciplina duplica a anterior ✅
**Onde:** `disciplinas_editor_dialog.py`, `_adicionar_disciplina`

`_idx_atual` passa a apontar para a nova disciplina enquanto o formulário ainda mostra a anterior. Em seguida, `_ao_selecionar_item` salva o formulário na nova, que vira uma cópia **com o mesmo ID**.

**Correção:** antes de `_popular_lista()`, use `self._idx_atual = -1`, e deixe `_ao_selecionar_item` definir o índice.

---

## 4. Outros bugs

### Severidade alta

**B9. Disciplinas com `ano = 0` ficam invisíveis na Distro** ✅
Em `distro-2027-matematica.json`, 35 das 48 disciplinas têm ano 0 (ao que parece, ofertas para outros cursos). Os filtros só têm 1º a 4º ano. Crie uma opção “Sem ano / Serviço”. Além disso, o diálogo de edição aceita apenas de 1 a 6 e transformaria 0 em 1 ao salvar 🔎.

**B10. `main.py` ignora o repositório configurado** ✅
O `repo` com os arquivos de 2027 é criado e não é usado: `DMService(DataRepository())` carrega os arquivos de **teste**.

```python
service = DMService(repo)
```

Faça essa troca **somente depois** de corrigir B1–B8 e com cópia de segurança dos dados.

**B11. O programa só abre se executado de dentro da pasta** ✅
Os caminhos padrão (`data/...` e `cores.json`) são relativos ao diretório atual. De outra pasta ocorre `FileNotFoundError`. Monte-os a partir de `Path(__file__).resolve().parent`.

**B12. Riscos no arrastar e no menu de contexto** 🔎
- Um clique sem movimento chama `on_moved`, marca o arquivo como alterado e redesenha tudo. Compare o novo horário com o atual antes de emitir.
- O redesenho (`scene.clear()`) destrói o bloco enquanto o próprio evento dele ainda está em execução, o que pode causar falha de segmentação. Adie com `QTimer.singleShot(0, ...)`.
- Com seleção múltipla, vários blocos se movem na tela, mas só um é gravado.

**B13. Erros não tratados podem encerrar o programa** 🔎
O PyQt6 aborta a aplicação quando uma exceção escapa de um evento ou slot. `recarregar_dados`, `salvar_dados` (inclusive ao fechar) e a carga inicial não têm `try/except`. Mostre um `QMessageBox` e, no `closeEvent`, **cancele o fechamento** se o salvamento falhar.

Relacionado: **abrir, recarregar e baixar** podem descartar alterações. Abrir e recarregar nem perguntam.

### Severidade média e baixa

| # | Problema | Onde | Sugestão |
|---|---|---|---|
| B14 | Ao abrir outra grade, departamentos novos vêm desmarcados 🔎 | `grade_tab.py` | Guardar os **desmarcados**, não os marcados |
| B15 | `tipo_arquivo` não é definido sem `tipo_esperado` ✅; JSON sem `meta` gera erro pouco claro ✅ | `repository.py` | `raw.get("meta", {}).get("tipo")` e validar só se houver tipo esperado |
| B16 | O download grava na pasta do arquivo atual, não necessariamente em `data/`; se o segundo download falhar, fica um par misturado 🔎 | `main_window.py`, `server_sync.py` | Pasta fixa; validar os dois antes de gravar; executar fora da thread da interface |
| B17 | `atribuir_docente` quebra se for chamado ✅ | `service.py` | Remover (é código sem uso) |
| B18 | O teste de excesso de créditos considera os dois semestres 🔎 | `service.py` | Iterar sobre `discs_sem` |
| B19 | “Dividir igualmente” perde frações (4 cr ÷ 3 = 3,9) e restos de carga horária 🔎 | `edit_course_dialog.py` | Dar o resto ao último docente |
| B20 | Adicionar um segundo docente sobrescreve valores digitados à mão 🔎 | `edit_course_dialog.py` | Dividir só pelo botão |
| B21 | Pelo menu rápido, cada docente recebe os créditos integrais, o que gera “conflito” na codocência 🔎 | `schedule_view.py` | Redistribuir ou perguntar |
| B22 | O editor permite ID vazio ou repetido | editor | Validar ao salvar |
| B23 | A dica do bloco usa `<b>` com `\n`; em texto rico as quebras somem 🔎 | `course_item.py` | Usar `<br>` |
| B24 | A dica trunca créditos fracionários com `int()` 🔎 | `course_item.py` | `f"{creditos:g}"` |

Há também 3 IDs de docentes usados em `distro-2027` que não existem em `docentes.json`: `brena`, `ronaldo` e `lucas_s` ✅. Eles não entram nas cargas nem aparecem nos blocos. Avise o usuário ao carregar.

---

## 5. Compatibilidade

- **Python 3.10 ou superior** é necessário por causa de `str | Path`.
- **Dependências:** não há `requirements.txt` nem `pyproject.toml`. Declare ao menos `PyQt6`, com a versão que você testou.
- **Tema escuro** 🔎: várias cores são fixas (texto `#222` nas caixas de seleção, cartões brancos), o que pode deixar texto ilegível. Use a paleta do Qt ou force um tema claro.
- **Telas pequenas** 🔎: o painel lateral tem largura entre 330 e 400 px, e `setSizes([270, 990])` contradiz o mínimo.
- **Horários:** os dois diálogos aceitam intervalos diferentes (início 7–23 e 7–22), e a grade começa às 8h. Uma aula às 7h seria desenhada sobre o cabeçalho.
- **Licença:** o PyQt6 é distribuído sob GPL ou licença comercial. Isso importa se o programa for redistribuído.

---

## 6. Organização e repositório

**Versionamento (urgente).** Pelo `git status`, `main.py`, `core/`, `ui/` e `README` **não estão versionados**; só o `.gitignore` e os dois JSON de exemplo estão. Faça um commit antes de começar as correções.

**`.gitignore`.** A regra `*.json` ignora qualquer JSON, inclusive um futuro `cores.json`. Prefira `data/*.json`.

**Dados pessoais.** `docentes.json` contém nomes e e-mails. Mantenha-o fora de repositórios públicos e cuidado ao compartilhar o zip.

**Limpeza.** Retire do pacote `__pycache__/` e `data/json-old.zip` (que tem um `lixo.json`). Remova código morto e comentado: `old_salvar_disciplinas`, `_criar_painel_placeholder`, `_criar_guia_placeholder` e o menu antigo.

**Duplicações:**
- `DIAS_SEMANA` aparece em dois diálogos, além do serviço;
- há três funções de normalização de texto;
- há dois editores de disciplina com regras diferentes;
- as cores repetem valores que já estão no `ThemeManager`.

**README.** Descreve a geração de um JSON, mas não explica o que o programa faz, como instalar, executar ou qual é o formato dos arquivos.

---

## 7. Melhorias sugeridas

**Confiabilidade**
- Testes com `pytest` para o `core`. Um teste de “carregar, salvar e comparar” teria detectado B4 e B6.
- Validação do esquema dos JSON, com mensagens que indiquem o registro com problema.
- `logging` no lugar de `print`.

**Uso**
- Desfazer e refazer (`QUndoStack`), útil ao arrastar blocos.
- Lembrar os últimos arquivos e o tamanho da janela (`QSettings`).
- Painel de conflitos explicando **quem**, **quando** e **com qual disciplina**.
- Alertas de carga mínima e máxima, além de indisponibilidades e afastamentos (os campos já existem e não são usados).
- Conflitos também por sala (se esse campo for criado) e por ano na Grade.
- Exportar a grade para PDF ou imagem e a distribuição para CSV.
- Preencher os menus “Exibir” e “Docentes”, inclusive com cadastro de docentes.

**Arquitetura**
- Há um `todo` em `main_window.py` sobre separar Grade e Distro. Uma opção é a Distro **referenciar** disciplinas da Grade por ID e guardar apenas atribuições e ajustes. Assim o arquivo oficial não é alterado sem querer.
- Concentrar toda alteração de dados no serviço. Hoje os diálogos modificam os objetos diretamente.

---

## 8. Ordem recomendada de correção

1. Commit do estado atual e cópia de segurança de `data/`.
2. Perda de dados: **B3, B4, B5, B6, B7, B8**.
3. Funções centrais: **B1, B2**.
4. Estabilidade: **B11, B12, B13**.
5. Dados reais: **B9**, IDs de docentes inexistentes e só então **B10**.
6. Testes, limpeza e documentação.
7. Novos recursos.
