import sys
import re
import sqlite3
from pathlib import Path

import requests
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QComboBox, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QMessageBox,
    QScrollArea, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog
)

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
except ImportError:
    colors = None

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "cadastro.db"


class Banco:
    def __init__(self):
        self.conexao = sqlite3.connect(DB_PATH)
        self.conexao.execute("PRAGMA foreign_keys = ON")
        self.criar_tabela()

    def criar_tabela(self):
        self.conexao.execute("""
            CREATE TABLE IF NOT EXISTS pessoas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                cpf_cnpj TEXT NOT NULL,
                email TEXT NOT NULL,
                celular TEXT NOT NULL,
                cep TEXT NOT NULL,
                logradouro TEXT NOT NULL,
                numero TEXT NOT NULL,
                complemento TEXT,
                bairro TEXT NOT NULL,
                cidade TEXT NOT NULL,
                estado TEXT NOT NULL
            )
        """)
        self.conexao.commit()

    def inserir(self, dados):
        self.conexao.execute("""
            INSERT INTO pessoas
            (nome, cpf_cnpj, email, celular, cep, logradouro, numero,
             complemento, bairro, cidade, estado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, dados)
        self.conexao.commit()

    def listar(self, filtro=""):
        filtro = f"%{filtro.strip()}%"
        return self.conexao.execute("""
            SELECT id, nome, cpf_cnpj, email, celular, cep, logradouro,
                   numero, complemento, bairro, cidade, estado
            FROM pessoas
            WHERE nome LIKE ? COLLATE NOCASE
               OR cpf_cnpj LIKE ? COLLATE NOCASE
               OR email LIKE ? COLLATE NOCASE
               OR celular LIKE ? COLLATE NOCASE
               OR cidade LIKE ? COLLATE NOCASE
               OR estado LIKE ? COLLATE NOCASE
            ORDER BY id DESC
        """, (filtro, filtro, filtro, filtro, filtro, filtro)).fetchall()

    def buscar_por_id(self, pessoa_id):
        return self.conexao.execute(
            "SELECT id, nome, cpf_cnpj, email, celular, cep, logradouro, numero, complemento, bairro, cidade, estado FROM pessoas WHERE id = ?",
            (pessoa_id,)
        ).fetchone()

    def atualizar(self, pessoa_id, dados):
        self.conexao.execute("""
            UPDATE pessoas SET
                nome=?, cpf_cnpj=?, email=?, celular=?, cep=?, logradouro=?,
                numero=?, complemento=?, bairro=?, cidade=?, estado=?
            WHERE id=?
        """, (*dados, pessoa_id))
        self.conexao.commit()

    def excluir(self, pessoa_id):
        self.conexao.execute("DELETE FROM pessoas WHERE id = ?", (pessoa_id,))
        self.conexao.commit()

    def fechar(self):
        self.conexao.close()


class CadastroPessoa(QWidget):
    COLUNAS = [
        "ID", "Nome", "CPF/CNPJ", "E-mail", "Celular", "CEP",
        "Logradouro", "Número", "Complemento", "Bairro", "Cidade", "Estado"
    ]

    def __init__(self):
        super().__init__()
        self.banco = Banco()
        self.id_edicao = None
        self.setWindowTitle("PeopleHub - Gestão de Pessoas")
        self.resize(1250, 820)
        self.setMinimumSize(1050, 720)
        self.montar_interface()
        self.aplicar_estilo()
        self.carregar_tabela()

    def montar_interface(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(235)

        logo = QLabel("PeopleHub")
        logo.setObjectName("logo")
        logo_sub = QLabel("GESTÃO DE PESSOAS")
        logo_sub.setObjectName("logoSub")
        linha = QFrame()
        linha.setObjectName("linha")
        menu_titulo = QLabel("MENU")
        menu_titulo.setObjectName("menuTitulo")

        self.menu_cadastro = QPushButton("●   Cadastro")
        self.menu_cadastro.setObjectName("menuAtivo")
        self.menu_pessoas = QPushButton("☷   Pessoas")
        self.menu_pessoas.setObjectName("menuBotao")

        menu = QVBoxLayout()
        menu.setSpacing(7)
        menu.addWidget(menu_titulo)
        menu.addSpacing(5)
        menu.addWidget(self.menu_cadastro)
        menu.addWidget(self.menu_pessoas)
        menu.addStretch()
        sistema = QLabel("Sistema de cadastro\nCRUD + filtro + PDF")
        sistema.setObjectName("sistema")
        menu.addWidget(sistema)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(22, 30, 22, 22)
        sidebar_layout.addWidget(logo)
        sidebar_layout.addWidget(logo_sub)
        sidebar_layout.addSpacing(25)
        sidebar_layout.addWidget(linha)
        sidebar_layout.addSpacing(25)
        sidebar_layout.addLayout(menu)

        area = QWidget()
        area_layout = QVBoxLayout(area)
        area_layout.setContentsMargins(35, 30, 35, 30)
        area_layout.setSpacing(15)

        topo = QHBoxLayout()
        titulo_area = QVBoxLayout()
        self.titulo = QLabel("Novo cadastro")
        self.titulo.setObjectName("titulo")
        self.subtitulo = QLabel("Adicione uma nova pessoa ao sistema")
        self.subtitulo.setObjectName("subtitulo")
        titulo_area.addWidget(self.titulo)
        titulo_area.addWidget(self.subtitulo)
        topo.addLayout(titulo_area)
        topo.addStretch()
        status = QLabel("●  Sistema online")
        status.setObjectName("status")
        topo.addWidget(status)
        area_layout.addLayout(topo)

        self.abas = QTabWidget()
        self.abas.currentChanged.connect(self.atualizar_menu)
        self.aba_cadastro = self.criar_aba_cadastro()
        self.aba_pessoas = self.criar_aba_pessoas()
        self.abas.addTab(self.aba_cadastro, "Cadastro")
        self.abas.addTab(self.aba_pessoas, "Pessoas cadastradas")
        area_layout.addWidget(self.abas)

        principal = QHBoxLayout(self)
        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(0)
        principal.addWidget(sidebar)
        principal.addWidget(area, 1)

        self.menu_cadastro.clicked.connect(lambda: self.abas.setCurrentIndex(0))
        self.menu_pessoas.clicked.connect(lambda: self.abas.setCurrentIndex(1))

    def criar_aba_cadastro(self):
        conteudo = QWidget()
        layout = QVBoxLayout(conteudo)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(18)

        card_pessoal = QFrame()
        card_pessoal.setObjectName("card")
        titulo = QLabel("Identificação")
        titulo.setObjectName("cardTitulo")
        desc = QLabel("Informações básicas da pessoa")
        desc.setObjectName("cardDesc")

        self.nome = QLineEdit(); self.nome.setPlaceholderText("Nome completo")
        self.cpf_cnpj = QLineEdit(); self.cpf_cnpj.setPlaceholderText("CPF ou CNPJ")
        self.email = QLineEdit(); self.email.setPlaceholderText("email@exemplo.com")
        self.celular = QLineEdit(); self.celular.setPlaceholderText("(00) 00000-0000")

        grid = QGridLayout(); grid.setSpacing(16)
        grid.addWidget(self.criar_campo("NOME", self.nome), 0, 0, 1, 2)
        grid.addWidget(self.criar_campo("CPF / CNPJ", self.cpf_cnpj), 1, 0)
        grid.addWidget(self.criar_campo("CELULAR", self.celular), 1, 1)
        grid.addWidget(self.criar_campo("E-MAIL", self.email), 2, 0, 1, 2)
        card_layout = QVBoxLayout(card_pessoal)
        card_layout.setContentsMargins(25, 23, 25, 25)
        card_layout.addWidget(titulo); card_layout.addWidget(desc); card_layout.addSpacing(15); card_layout.addLayout(grid)

        card_end = QFrame(); card_end.setObjectName("card")
        titulo = QLabel("Localização"); titulo.setObjectName("cardTitulo")
        desc = QLabel("Informe o endereço residencial ou comercial"); desc.setObjectName("cardDesc")

        self.cep = QLineEdit(); self.cep.setPlaceholderText("00000-000"); self.cep.setMaxLength(9)
        self.botao_cep = QPushButton("Buscar endereço"); self.botao_cep.setObjectName("botaoCep"); self.botao_cep.clicked.connect(self.consultar_cep)
        cep_linha = QHBoxLayout(); cep_linha.setSpacing(10); cep_linha.addWidget(self.cep, 1); cep_linha.addWidget(self.botao_cep)
        cep_container = QWidget(); cep_layout = QVBoxLayout(cep_container); cep_layout.setContentsMargins(0,0,0,0); cep_layout.setSpacing(7)
        label_cep = QLabel("CEP"); label_cep.setObjectName("label"); cep_layout.addWidget(label_cep); cep_layout.addLayout(cep_linha)

        self.logradouro = QLineEdit(); self.logradouro.setPlaceholderText("Rua, Avenida, Alameda...")
        self.numero = QLineEdit(); self.numero.setPlaceholderText("Número")
        self.complemento = QLineEdit(); self.complemento.setPlaceholderText("Apartamento, bloco...")
        self.bairro = QLineEdit(); self.bairro.setPlaceholderText("Bairro")
        self.cidade = QLineEdit(); self.cidade.setPlaceholderText("Cidade")
        self.estado = QComboBox(); self.estado.addItems(["Selecione", "AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA","PB","PR","PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO"])

        grid = QGridLayout(); grid.setSpacing(16)
        grid.addWidget(cep_container, 0, 0)
        grid.addWidget(self.criar_campo("LOGRADOURO", self.logradouro), 0, 1, 1, 2)
        grid.addWidget(self.criar_campo("NÚMERO", self.numero), 1, 0)
        grid.addWidget(self.criar_campo("COMPLEMENTO", self.complemento), 1, 1)
        grid.addWidget(self.criar_campo("BAIRRO", self.bairro), 1, 2)
        grid.addWidget(self.criar_campo("CIDADE", self.cidade), 2, 0, 1, 2)
        grid.addWidget(self.criar_campo("ESTADO", self.estado), 2, 2)
        end_layout = QVBoxLayout(card_end); end_layout.setContentsMargins(25,23,25,25)
        end_layout.addWidget(titulo); end_layout.addWidget(desc); end_layout.addSpacing(15); end_layout.addLayout(grid)

        botoes = QHBoxLayout(); botoes.setSpacing(12)
        self.aviso = QLabel("Os dados serão armazenados no banco SQLite."); self.aviso.setObjectName("aviso")
        self.botao_limpar = QPushButton("Limpar"); self.botao_limpar.setObjectName("cancelar"); self.botao_limpar.clicked.connect(self.limpar)
        self.botao_salvar = QPushButton("✓   Salvar cadastro"); self.botao_salvar.setObjectName("salvar"); self.botao_salvar.clicked.connect(self.salvar)
        botoes.addWidget(self.aviso); botoes.addStretch(); botoes.addWidget(self.botao_limpar); botoes.addWidget(self.botao_salvar)

        layout.addWidget(card_pessoal); layout.addWidget(card_end); layout.addLayout(botoes); layout.addStretch()
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame); scroll.setWidget(conteudo)
        wrapper = QWidget(); wlayout = QVBoxLayout(wrapper); wlayout.setContentsMargins(0,0,0,0); wlayout.addWidget(scroll)
        return wrapper

    def criar_aba_pessoas(self):
        aba = QWidget()
        layout = QVBoxLayout(aba)
        layout.setContentsMargins(5,5,5,5); layout.setSpacing(12)

        topo = QHBoxLayout()
        self.filtro = QLineEdit(); self.filtro.setPlaceholderText("🔎  Digite uma palavra para filtrar por nome, documento, e-mail, cidade...")
        self.filtro.textChanged.connect(self.carregar_tabela)
        topo.addWidget(self.filtro, 1)
        self.botao_atualizar = QPushButton("↻  Atualizar"); self.botao_atualizar.setObjectName("acao")
        self.botao_atualizar.clicked.connect(self.carregar_tabela); topo.addWidget(self.botao_atualizar)
        self.botao_pdf = QPushButton("▣  Exportar PDF"); self.botao_pdf.setObjectName("pdf")
        self.botao_pdf.clicked.connect(self.exportar_pdf); topo.addWidget(self.botao_pdf)
        layout.addLayout(topo)

        self.tabela = QTableWidget(0, len(self.COLUNAS))
        self.tabela.setHorizontalHeaderLabels(self.COLUNAS)
        self.tabela.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SingleSelection)
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.cellDoubleClicked.connect(self.editar_selecionado)
        layout.addWidget(self.tabela, 1)

        acoes = QHBoxLayout()
        self.info_tabela = QLabel("Selecione uma linha para editar ou excluir."); self.info_tabela.setObjectName("aviso")
        acoes.addWidget(self.info_tabela); acoes.addStretch()
        editar = QPushButton("✎  Editar selecionado"); editar.setObjectName("editar"); editar.clicked.connect(self.editar_selecionado)
        excluir = QPushButton("✕  Excluir selecionado"); excluir.setObjectName("excluir"); excluir.clicked.connect(self.excluir_selecionado)
        acoes.addWidget(editar); acoes.addWidget(excluir)
        layout.addLayout(acoes)
        return aba

    def atualizar_menu(self, indice):
        if indice == 0:
            self.menu_cadastro.setObjectName("menuAtivo"); self.menu_pessoas.setObjectName("menuBotao")
            self.titulo.setText("Editar cadastro" if self.id_edicao else "Novo cadastro")
            self.subtitulo.setText("Atualize os dados da pessoa no banco de dados" if self.id_edicao else "Adicione uma nova pessoa ao sistema")
        else:
            self.menu_cadastro.setObjectName("menuBotao"); self.menu_pessoas.setObjectName("menuAtivo")
            self.titulo.setText("Pessoas cadastradas"); self.subtitulo.setText("Consulte, filtre, edite, exclua e exporte os registros")
        self.menu_cadastro.style().unpolish(self.menu_cadastro); self.menu_cadastro.style().polish(self.menu_cadastro)
        self.menu_pessoas.style().unpolish(self.menu_pessoas); self.menu_pessoas.style().polish(self.menu_pessoas)

    def criar_campo(self, texto, widget):
        container = QWidget(); layout = QVBoxLayout(container); layout.setContentsMargins(0,0,0,0); layout.setSpacing(7)
        label = QLabel(texto); label.setObjectName("label"); layout.addWidget(label); layout.addWidget(widget)
        return container

    def aplicar_estilo(self):
        self.setStyleSheet("""
        QWidget { background-color:#090d16; color:#e5e7eb; font-family:"Segoe UI"; }
        QFrame#sidebar { background-color:#0d121d; border-right:1px solid #1c2535; }
        QLabel#logo { color:white; font-size:25px; font-weight:800; }
        QLabel#logoSub { color:#64748b; font-size:9px; font-weight:700; }
        QFrame#linha { background-color:#1c2535; max-height:1px; }
        QLabel#menuTitulo { color:#475569; font-size:10px; font-weight:700; }
        QPushButton#menuBotao, QPushButton#menuAtivo { text-align:left; border:none; border-radius:9px; padding:13px; font-size:13px; font-weight:600; }
        QPushButton#menuBotao { background:transparent; color:#718096; }
        QPushButton#menuBotao:hover { background:#151d2b; color:#dbeafe; }
        QPushButton#menuAtivo { background:#172554; color:#60a5fa; border:1px solid #1e40af; }
        QLabel#sistema { color:#475569; font-size:10px; }
        QLabel#titulo { color:#f8fafc; font-size:27px; font-weight:750; }
        QLabel#subtitulo { color:#64748b; font-size:13px; }
        QLabel#status { background:#0d2b1d; color:#4ade80; border:1px solid #14532d; border-radius:20px; padding:8px 13px; font-size:11px; font-weight:600; }
        QFrame#card { background:#0f1622; border:1px solid #1e293b; border-radius:14px; }
        QLabel#cardTitulo { color:#f1f5f9; font-size:16px; font-weight:700; }
        QLabel#cardDesc { color:#64748b; font-size:11px; }
        QLabel#label { color:#94a3b8; font-size:10px; font-weight:700; }
        QLineEdit,QComboBox { background:#0b111b; color:#e2e8f0; border:1px solid #263246; border-radius:8px; padding:11px 12px; min-height:20px; selection-background-color:#2563eb; }
        QLineEdit:focus,QComboBox:focus { border:1px solid #3b82f6; background:#0d1522; }
        QLineEdit::placeholder { color:#475569; }
        QComboBox::drop-down { border:none; width:30px; }
        QComboBox QAbstractItemView { background:#101827; color:#e2e8f0; selection-background-color:#1d4ed8; }
        QPushButton#botaoCep,QPushButton#acao { background:#172554; color:#60a5fa; border:1px solid #1e40af; border-radius:8px; padding:10px 14px; font-weight:700; }
        QPushButton#salvar { background:#2563eb; color:white; border:1px solid #3b82f6; border-radius:8px; padding:11px 22px; font-weight:700; }
        QPushButton#cancelar { background:transparent; color:#94a3b8; border:1px solid #334155; border-radius:8px; padding:11px 20px; }
        QPushButton#editar { background:#172554; color:#60a5fa; border:1px solid #1e40af; border-radius:8px; padding:10px 15px; font-weight:700; }
        QPushButton#excluir { background:#3a1720; color:#fb7185; border:1px solid #7f1d1d; border-radius:8px; padding:10px 15px; font-weight:700; }
        QPushButton#pdf { background:#14532d; color:#86efac; border:1px solid #166534; border-radius:8px; padding:10px 15px; font-weight:700; }
        QLabel#aviso { color:#64748b; font-size:10px; }
        QTabWidget::pane { border:1px solid #1e293b; border-radius:10px; background:#090d16; }
        QTabBar::tab { background:#0f1622; color:#64748b; padding:10px 18px; border:1px solid #1e293b; border-bottom:none; }
        QTabBar::tab:selected { background:#172554; color:#60a5fa; }
        QTableWidget { background:#0b111b; color:#e2e8f0; border:1px solid #1e293b; gridline-color:#1e293b; selection-background-color:#1d4ed8; selection-color:white; alternate-background-color:#0e1521; }
        QHeaderView::section { background:#111827; color:#94a3b8; border:1px solid #1e293b; padding:8px; font-weight:700; }
        QScrollArea { border:none; background:transparent; }
        """)

    def consultar_cep(self):
        cep = re.sub(r"\D", "", self.cep.text())
        if len(cep) != 8:
            QMessageBox.warning(self, "CEP inválido", "Digite um CEP com 8 números.")
            return
        try:
            resposta = requests.get(f"https://viacep.com.br/ws/{cep}/json/", timeout=5)
            if resposta.status_code != 200:
                raise requests.RequestException()
            dados = resposta.json()
            if dados.get("erro"):
                QMessageBox.warning(self, "CEP não encontrado", "O CEP informado não foi encontrado.")
                return
            self.logradouro.setText(dados.get("logradouro", "")); self.bairro.setText(dados.get("bairro", "")); self.cidade.setText(dados.get("localidade", ""))
            indice = self.estado.findText(dados.get("uf", ""))
            if indice >= 0: self.estado.setCurrentIndex(indice)
        except requests.RequestException:
            QMessageBox.warning(self, "Erro de conexão", "Não foi possível consultar o CEP agora.")

    def validar_cpf(self, cpf):
        cpf = re.sub(r"\D", "", cpf)
        if len(cpf) != 11 or cpf == cpf[0] * 11: return False
        soma = sum(int(cpf[i]) * (10-i) for i in range(9)); resto = soma % 11; digito = 0 if resto < 2 else 11-resto
        if int(cpf[9]) != digito: return False
        soma = sum(int(cpf[i]) * (11-i) for i in range(10)); resto = soma % 11; digito = 0 if resto < 2 else 11-resto
        return int(cpf[10]) == digito

    def validar_cnpj(self, cnpj):
        cnpj = re.sub(r"\D", "", cnpj)
        if len(cnpj) != 14 or cnpj == cnpj[0] * 14: return False
        pesos = [5,4,3,2,9,8,7,6,5,4,3,2]
        soma = sum(int(cnpj[i]) * pesos[i] for i in range(12)); resto=soma%11; digito=0 if resto<2 else 11-resto
        if int(cnpj[12]) != digito: return False
        pesos = [6,5,4,3,2,9,8,7,6,5,4,3,2]
        soma=sum(int(cnpj[i])*pesos[i] for i in range(13)); resto=soma%11; digito=0 if resto<2 else 11-resto
        return int(cnpj[13]) == digito

    def validar_email(self, email):
        return re.match(r"^[\w.\-+]+@[\w.\-]+\.\w+$", email) is not None

    def validar_celular(self, celular):
        return len(re.sub(r"\D", "", celular)) in (10, 11)

    def obter_dados_formulario(self):
        return (
            self.nome.text().strip(), self.cpf_cnpj.text().strip(), self.email.text().strip(),
            self.celular.text().strip(), self.cep.text().strip(), self.logradouro.text().strip(),
            self.numero.text().strip(), self.complemento.text().strip(), self.bairro.text().strip(),
            self.cidade.text().strip(), self.estado.currentText()
        )

    def validar_formulario(self, dados):
        nome, documento, email, celular, cep, logradouro, numero, complemento, bairro, cidade, estado = dados
        if not nome:
            QMessageBox.warning(self, "Atenção", "Informe o nome completo."); self.nome.setFocus(); return False
        numeros = re.sub(r"\D", "", documento)
        if len(numeros) == 11 and not self.validar_cpf(documento):
            QMessageBox.warning(self, "Atenção", "O CPF informado é inválido."); self.cpf_cnpj.setFocus(); return False
        if len(numeros) == 14 and not self.validar_cnpj(documento):
            QMessageBox.warning(self, "Atenção", "O CNPJ informado é inválido."); self.cpf_cnpj.setFocus(); return False
        if len(numeros) not in (11,14):
            QMessageBox.warning(self, "Atenção", "Informe um CPF com 11 números ou CNPJ com 14 números."); return False
        if not self.validar_email(email):
            QMessageBox.warning(self, "Atenção", "Informe um e-mail válido."); self.email.setFocus(); return False
        if not self.validar_celular(celular):
            QMessageBox.warning(self, "Atenção", "Informe um celular válido."); self.celular.setFocus(); return False
        if len(re.sub(r"\D", "", cep)) != 8:
            QMessageBox.warning(self, "Atenção", "Informe um CEP válido."); self.cep.setFocus(); return False
        for valor, campo in [(logradouro,"logradouro"),(numero,"número"),(bairro,"bairro"),(cidade,"cidade")]:
            if not valor:
                QMessageBox.warning(self, "Atenção", f"Informe o {campo}."); return False
        if estado == "Selecione":
            QMessageBox.warning(self, "Atenção", "Selecione o estado."); return False
        return True

    def salvar(self):
        dados = self.obter_dados_formulario()
        if not self.validar_formulario(dados): return
        mensagem = "Deseja atualizar este cadastro?" if self.id_edicao else "Deseja salvar este cadastro?"
        if QMessageBox.question(self, "Confirmar", mensagem, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        try:
            if self.id_edicao:
                self.banco.atualizar(self.id_edicao, dados)
                texto = "✓ Cadastro atualizado com sucesso!"
            else:
                self.banco.inserir(dados)
                texto = "✓ Pessoa cadastrada com sucesso!"
            QMessageBox.information(self, "Concluído", texto)
            self.limpar(); self.carregar_tabela(); self.abas.setCurrentIndex(1)
        except sqlite3.Error as erro:
            QMessageBox.critical(self, "Erro no banco", f"Não foi possível salvar os dados.\n\n{erro}")

    def limpar(self):
        for campo in [self.nome,self.cpf_cnpj,self.email,self.celular,self.cep,self.logradouro,self.numero,self.complemento,self.bairro,self.cidade]: campo.clear()
        self.estado.setCurrentIndex(0); self.id_edicao=None
        self.botao_salvar.setText("✓   Salvar cadastro"); self.titulo.setText("Novo cadastro"); self.subtitulo.setText("Adicione uma nova pessoa ao sistema")
        self.nome.setFocus()

    def carregar_tabela(self):
        if not hasattr(self, "tabela"): return
        filtro = self.filtro.text() if hasattr(self, "filtro") else ""
        registros = self.banco.listar(filtro)
        self.tabela.setRowCount(0)
        for registro in registros:
            linha = self.tabela.rowCount(); self.tabela.insertRow(linha)
            for coluna, valor in enumerate(registro):
                item = QTableWidgetItem("" if valor is None else str(valor))
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.tabela.setItem(linha, coluna, item)
        self.info_tabela.setText(f"{len(registros)} registro(s) encontrado(s). Duplo clique em uma linha para editar.")

    def id_selecionado(self):
        linha = self.tabela.currentRow()
        if linha < 0: return None
        item = self.tabela.item(linha, 0)
        return int(item.text()) if item else None

    def editar_selecionado(self, *_):
        pessoa_id = self.id_selecionado()
        if pessoa_id is None:
            QMessageBox.information(self, "Editar", "Selecione uma pessoa na tabela."); return
        registro = self.banco.buscar_por_id(pessoa_id)
        if not registro: return
        self.id_edicao = registro[0]
        campos = [self.nome,self.cpf_cnpj,self.email,self.celular,self.cep,self.logradouro,self.numero,self.complemento,self.bairro,self.cidade]
        for campo, valor in zip(campos, registro[1:11]): campo.setText("" if valor is None else str(valor))
        indice = self.estado.findText(registro[11]); self.estado.setCurrentIndex(indice if indice >= 0 else 0)
        self.botao_salvar.setText("✓   Atualizar cadastro")
        self.titulo.setText("Editar cadastro"); self.subtitulo.setText("Altere os dados e salve a atualização no banco")
        self.abas.setCurrentIndex(0)

    def excluir_selecionado(self):
        pessoa_id = self.id_selecionado()
        if pessoa_id is None:
            QMessageBox.information(self, "Excluir", "Selecione uma pessoa na tabela."); return
        registro = self.banco.buscar_por_id(pessoa_id)
        if not registro: return
        if QMessageBox.question(self, "Confirmar exclusão", f"Deseja excluir o cadastro de {registro[1]}?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        try:
            self.banco.excluir(pessoa_id); self.carregar_tabela()
            QMessageBox.information(self, "Exclusão", "Cadastro excluído com sucesso!")
        except sqlite3.Error as erro:
            QMessageBox.critical(self, "Erro", f"Não foi possível excluir o cadastro.\n\n{erro}")

    def exportar_pdf(self):
        if colors is None:
            QMessageBox.critical(self, "Biblioteca ausente", "Instale as dependências com: pip install -r requirements.txt")
            return
        registros = self.banco.listar(self.filtro.text())
        if not registros:
            QMessageBox.information(self, "PDF", "Não há dados para exportar."); return
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar PDF", "pessoas_cadastradas.pdf", "PDF (*.pdf)")
        if not caminho: return
        try:
            doc = SimpleDocTemplate(caminho, pagesize=landscape(A4), rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)
            styles = getSampleStyleSheet()
            titulo = Paragraph("PeopleHub - Pessoas cadastradas", styles["Title"])
            subtitulo = Paragraph(f"Filtro aplicado: {self.filtro.text() or 'nenhum'} | Total: {len(registros)}", styles["Normal"])
            cabecalho = ["ID","Nome","CPF/CNPJ","E-mail","Celular","CEP","Logradouro","Nº","Complemento","Bairro","Cidade","UF"]
            dados_pdf = [cabecalho] + [[str(x or "") for x in registro] for registro in registros]
            tabela = Table(dados_pdf, repeatRows=1)
            tabela.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#172554")),
                ("TEXTCOLOR", (0,0), (-1,0), colors.white),
                ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                ("FONTSIZE", (0,0), (-1,-1), 6),
                ("GRID", (0,0), (-1,-1), 0.3, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f1f5f9")]),
                ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
                ("LEFTPADDING", (0,0), (-1,-1), 4), ("RIGHTPADDING", (0,0), (-1,-1), 4),
            ]))
            doc.build([titulo, Spacer(1,8), subtitulo, Spacer(1,12), tabela])
            QMessageBox.information(self, "PDF", "PDF exportado com sucesso!")
        except Exception as erro:
            QMessageBox.critical(self, "Erro ao exportar", f"Não foi possível gerar o PDF.\n\n{erro}")

    def closeEvent(self, evento):
        self.banco.fechar(); evento.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    janela = CadastroPessoa()
    janela.show()
    sys.exit(app.exec())
