import sys
import os
from datetime import datetime
import configparser
import ctypes

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QMessageBox,
    QLineEdit,
    QComboBox,
    QStyle,
    QRadioButton,
    QFileDialog,
    QTextEdit,
    QProgressBar,
    QCheckBox,
    QFrame
)
from PySide6.QtCore import QSize, Qt, QThread, Signal, QUrl
from PySide6.QtGui import QIcon, QDesktopServices

def resource_path(relative_path):
    """ Retorna o caminho absoluto para o recurso, funciona em dev e no PyInstaller """
    try:
        # O PyInstaller cria uma pasta temporária e armazena o caminho em _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

ESTILO_TEMA_MODERNO = """
    /* Fundo da Janela em Cinza Profissional (Gainsboro/Cloud) */
    QMainWindow {
        background-color: #f0f2f5; 
    }

    /* Fontes dos Labels: Segoe UI é a mais usada em softwares corporativos */
    QLabel {
        font-family: 'Segoe UI', Roboto, Helvetica, Arial;
        font-size: 13px;
        color: #333333;
        font-weight: bold;
    }
    
    QRadioButton {
        font-family: 'Segoe UI;
        font-size: 13px;
        color: #4a4a4a;
        font-weight: bold;
        spacing: 10px;
    }    
    
    QRadioButton::indicator {
        width: 16px;
        height: 16px;
    }
    
    QRadioButton::indicator:checked {
        background-color: #0078d4;
        border: 2px solid #f0f2f5;
        border-radius: 8px;
    }

    /* Campos de Entrada: Brancos para dar contraste com o fundo cinza */
    QLineEdit {
        font-family: 'Segoe UI';
        padding: 6px 10px;
        border: 1px solid #d1d1d1;
        border-radius: 5px;
        background-color: #ffffff;
        color: #333333;
    }

    /* Efeito de foco: Borda azul quando clica para digitar */
    QLineEdit:focus {
        border: 2px solid #0078d4;
    }

    /* Seletor do Navegador */
    QComboBox {
        font-family: 'Segoe UI';
        padding: 5px;
        border: 1px solid #d1d1d1;
        border-radius: 5px;
        background-color: #ffffff;
    }
    
    /* Botão Executar (Verde) */
    QPushButton#btnVerde {
        background-color: #28a745;
        border: none;
    }
    QPushButton#btnVerde:hover {
        background-color: #218838;
    }

    /* Botão Abrir Pasta (Cinza Profissional) */
    QPushButton#btnCinza {
        background-color: #6c757d;
        border: none;
    }
    QPushButton#btnCinza:hover {
        background-color: #5a6268;
    }
    
    QPushButton#btnAmarelo {
        background-color: #e67e22;
        border: none;        
    }
    QPushButton#btnAmarelo:hover {
        background-color: #d35400;
    }

    /* Botão com estilo moderno e robusto */
    QPushButton {
        font-family: 'Segoe UI';
        background-color: #0078d4;
        color: white;
        font-size: 14px;
        font-weight: bold;
        border-radius: 8px;
        min-height: 20px;      /* Altura maior */
        min-width: 10px;      /* Largura mínima maior */
        padding: 5 20px;       /* Espaço interno nas laterais */
       
    }

    QPushButton:hover {
        background-color: #106ebe;
    }

    QPushButton:pressed {
        background-color: #005a9e;
    }

    QPushButton:disabled {
        background-color: #c8c8c8;
        color: #f3f2f1;
    }
    
    #linha_separadora {
        border-top: 1px; solid #d1d1d1;
        margin-top: 10px;
    }
"""

class Worker(QThread):
    finalizando = Signal()
    erro = Signal(str)
    log = Signal(str)
    progresso = Signal(int)

    def __init__(self, data_inicio, data_fim, navegador, tipo_nota, caminho_usuario, gerar_relatorio, compactar):
        super().__init__()
        self.data_inicio = data_inicio
        self.data_fim = data_fim
        self.navegador = navegador
        self.tipo_nota = tipo_nota
        self.caminho_usuario = caminho_usuario
        self.gerar_relatorio = gerar_relatorio
        self.compactar = compactar

    def run(self):
        try:
            from core.nfse_client import NfseClient
            self.cliente = NfseClient(log_callback=self.log.emit, progresso_callback=self.progresso.emit)
            self.log.emit(f"Iniciando navegador {self.navegador}...")

            self.cliente.usuario_quer_relatorio = self.gerar_relatorio
            self.cliente.tipo_nota_atual = self.tipo_nota

            self.driver = self.cliente.iniciar_navegador(browser=self.navegador)
            self.cliente.abrir_portal_e_aguardar_login()

            self.log.emit("Capturando dados da empresa e organizando pastas...")
            diretorio_final = self.cliente.preparar_pastas(
                self.caminho_usuario,
                self.data_inicio,
                self.data_fim,
                self.tipo_nota
            )

            if diretorio_final:
                self.cliente.configurar_diretorio_download_em_execucao(diretorio_final)
            else:
                raise Exception("Não foi possível determinar o diretório de download.")

            if self.tipo_nota == "emitidas":
                self.cliente.ir_para_notas_emitidas()
            else:
                self.cliente.ir_para_notas_recebidas()

            self.cliente.consultar_periodo(self.data_inicio, self.data_fim)
            self.cliente.baixar_xmls()

            if self.gerar_relatorio:
                self.log.emit("Gerando relatório Excel detalahdo...")
                self.cliente.extrair_dados_dos_xmls()

            if hasattr(self, 'compactar') and self.compactar:
                self.log.emit("Compactando arquivos em pacotes ZIP...")
                self.cliente.compactar_resultado()

            self.finalizando.emit()


        except Exception as e:

            # 1. Define o caminho da pasta de erros dentro da pasta escolhida pelo usuário

            pasta_erros = os.path.join(self.caminho_usuario, "erros_automacao")

            # 2. Cria a pasta se ela não existir

            if not os.path.exists(pasta_erros):

                try:

                    os.makedirs(pasta_erros)

                except:

                    # Caso não consiga criar (ex: pendrive removido), usa o diretório atual

                    pasta_erros = "erros"

                    if not os.path.exists(pasta_erros): os.makedirs(pasta_erros)

            timestamp = datetime.now().strftime("%d-%m-%Y_%H-%M-%S")

            caminho_print = os.path.join(pasta_erros, f"erro_{timestamp}.png")

            # 3. Tira o print se o driver ainda estiver vivo

            try:

                if hasattr(self, 'cliente') and self.cliente.driver:
                    self.cliente.driver.save_screenshot(caminho_print)

                    self.log.emit(f"📸 Print do erro salvo em: {caminho_print}")

            except:

                self.log.emit("⚠️ Não foi possível capturar o print da tela.")

            self.erro.emit(f"Erro crítico: {str(e)}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        myappid = 'meu.robo.nfse.v1'
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)

        self.setWindowTitle("NFSe Downloader")

        caminho_icone = resource_path(os.path.join("ui", "nfse.png"))
        if os.path.exists(caminho_icone):
            icon = QIcon()
            icon.addFile(caminho_icone, QSize(16, 16))
            icon.addFile(caminho_icone, QSize(32, 32))
            icon.addFile(caminho_icone, QSize(256, 256))
            self.setWindowIcon(icon)

        self.setStyleSheet(ESTILO_TEMA_MODERNO)

        layout_principal = QVBoxLayout()
        layout_principal.setContentsMargins(15, 15, 15, 15)  # Margens um pouco maiores para respiro
        layout_principal.setSpacing(15) # Espaçamento vertical entre blocos

        # --- SELEÇÃO DE DESTINO ---
        layout_destino = QHBoxLayout()
        self.input_destino = QLineEdit()
        self.input_destino.setPlaceholderText("Selecione a pasta de destino...")
        self.input_destino.setReadOnly(True)
        self.input_destino.setFixedHeight(32) # Alinha altura com o botão

        self.btn_selecionar_pasta = QPushButton("Selecionar Pasta")
        self.btn_selecionar_pasta.setFixedHeight(32) # Botão mais alto conforme solicitado
        self.btn_selecionar_pasta.setMinimumWidth(150)
        self.btn_selecionar_pasta.setObjectName("btnAmarelo")
        self.btn_selecionar_pasta.clicked.connect(self.selecionar_diretorio)

        self.config = configparser.ConfigParser()
        self.config_file = "config.ini"

        self.config.read(self.config_file)
        ultima_pasta = self.config.get("DEFAULT", "ultima_pasta", fallback="")
        self.input_destino.setText(ultima_pasta)

        layout_destino.addWidget(self.input_destino)
        layout_destino.addWidget(self.btn_selecionar_pasta)

        # --- TIPO DE NOTA ---
        layout_tipo_nota = QHBoxLayout()
        layout_tipo_nota.setSpacing(30)
        layout_tipo_nota.setAlignment(Qt.AlignCenter) # Centraliza na janela

        self.radio_emitidas = QRadioButton("Notas Emitidas")
        self.radio_recebidas = QRadioButton("Notas Recebidas")
        self.radio_emitidas.setMinimumWidth(200) # Largura para não cortar o "s"
        self.radio_recebidas.setMinimumWidth(130)
        self.radio_emitidas.setChecked(True)

        layout_tipo_nota.addWidget(self.radio_emitidas)
        layout_tipo_nota.addWidget(self.radio_recebidas)

        # --- DATAS ---
        layout_datas = QHBoxLayout()
        layout_datas.setSpacing(10)
        layout_datas.setAlignment(Qt.AlignCenter) # Centraliza na janela

        label_inicio = QLabel("Data Inicial:")
        self.input_inicio = QLineEdit()
        self.input_inicio.setAlignment(Qt.AlignCenter)
        self.input_inicio.setFixedWidth(100)
        self.input_inicio.setFixedHeight(30)
        self.input_inicio.setInputMask("99/99/9999;_")

        label_fim = QLabel("Data Final:")
        self.input_fim = QLineEdit()
        self.input_fim.setAlignment(Qt.AlignCenter)
        self.input_fim.setFixedWidth(100)
        self.input_fim.setFixedHeight(30)
        self.input_fim.setInputMask("99/99/9999;_")

        layout_datas.addWidget(label_inicio)
        layout_datas.addWidget(self.input_inicio)
        layout_datas.addSpacing(140) # Espaço entre os blocos de data
        layout_datas.addWidget(label_fim)
        layout_datas.addWidget(self.input_fim)

        # --- NAVEGADOR ---
        layout_linha_nav = QHBoxLayout()
        layout_linha_nav.setSpacing(10)
        layout_linha_nav.setAlignment(Qt.AlignCenter) # Centraliza na janela

        label_nav = QLabel("Selecione o navegador:")
        self.combo_browser = QComboBox()
        self.combo_browser.addItems(["Chrome", "Edge"])
        self.combo_browser.setFixedWidth(100)
        self.combo_browser.setFixedHeight(28)
        self.combo_browser.setEditable(True)
        self.combo_browser.lineEdit().setReadOnly(True)
        self.combo_browser.lineEdit().setAlignment(Qt.AlignCenter)

        layout_linha_nav.addWidget(label_nav)
        layout_linha_nav.addWidget(self.combo_browser)

        self.check_relatorio = QCheckBox("Gerar Relatório ao finalizar(.xlsx)")
        self.check_relatorio.setChecked(True)
        self.check_relatorio.setStyleSheet("font-weight: bold; coloc: #0078d4;")

        self.check_compactar = QCheckBox("Compactar arquivos ao finalizar(.zip)")
        self.check_compactar.setChecked(False)
        self.check_compactar.setStyleSheet("font-weight: bold; coloc: #0078d4;")

        # --- ADICIONANDO AO LAYOUT PRINCIPAL ---
        layout_principal.addLayout(layout_destino)
        layout_principal.addSpacing(5)
        layout_principal.addLayout(layout_tipo_nota)
        layout_principal.addLayout(layout_datas)
        layout_principal.addLayout(layout_linha_nav)
        layout_principal.addWidget(self.check_relatorio)
        layout_principal.addWidget(self.check_compactar)

        # ---------LOG------------
        container_log = QWidget()
        layout_log = QVBoxLayout(container_log)
        layout_log.setContentsMargins(0, 0, 0, 0)
        layout_log.setSpacing(5)

        lbl_log = QLabel("<b>Log de Operações:</b>")
        self.log_output = QTextEdit()
        self.log_output.setFixedHeight(200)
        self.log_output.setReadOnly(True)
        self.log_output.setStyleSheet("background-color: #ffffff; "
                                      "font-family: "
                                      "'Consolas'; "
                                      "font-size: 11px;"
                                      "border: 1px solid #d1d1d1;"
                                      "border-radius: 5px;")
        layout_log.addWidget(lbl_log)
        layout_log.addWidget(self.log_output)
        layout_principal.addWidget(container_log)

        # Adicionar um espaçador pequeno aqui para garantir separação
        layout_principal.addSpacing(20)

        # --- SEÇÃO DO PROGRESSO ---
        container_progresso = QWidget()
        layout_prog = QVBoxLayout(container_progresso)
        layout_prog.setContentsMargins(0, 0, 0, 0)
        layout_prog.setSpacing(5)

        self.label_progresso = QLabel("<b>Progresso:</b>")
        self.barra_progresso = QProgressBar()
        self.barra_progresso.setFixedHeight(25)  # Um pouco mais alta
        self.barra_progresso.setValue(0)
        self.barra_progresso.setTextVisible(True)
        self.barra_progresso.setStyleSheet("""
            QProgressBar {
                border: 1px solid #d1d1d1;
                border-radius: 5px;
                text-align: center;
                background-color: #f0f0f0;
            }
            QProgressBar::chunk {
                background-color: #0078d4;
                border-radius: 4px;
            }
        """)

        layout_prog.addWidget(self.label_progresso)
        layout_prog.addWidget(self.barra_progresso)
        layout_principal.addWidget(container_progresso)

        # --- BOTÃO EXECUTAR ---
        self.btn_executar = QPushButton("Abrir Portal NFS-e e Baixar XML e PDF")
        self.btn_executar.setObjectName("btnVerde")
        self.btn_executar.setFixedHeight(45) # Destaque maior para o botão principal
        self.btn_executar.clicked.connect(self.executar_fluxo)

        icone_play = self.style().standardIcon(QStyle.SP_ComputerIcon)
        self.btn_executar.setIcon(icone_play)
        self.btn_executar.setIconSize(QSize(24, 24))

        # layout_principal.addStretch(1)
        layout_principal.addWidget(self.btn_executar)
        layout_principal.addSpacing(10)

        self.btn_abrir_pasta = QPushButton("📂 Abrir Pasta de Destino")
        self.btn_abrir_pasta.setObjectName("btnCinza")
        self.btn_abrir_pasta.setEnabled(False)
        self.btn_abrir_pasta.clicked.connect(self.abrir_pasta_destino)
        layout_principal.addWidget(self.btn_abrir_pasta)

        linha = QFrame()
        linha.setFrameShape(QFrame.HLine)
        linha.setFrameShadow(QFrame.Plain)
        linha.setStyleSheet("color: #d1d1d1;")
        layout_principal.addWidget(linha)

        layout_rodape = QHBoxLayout()
        layout_rodape.setContentsMargins(5, 2, 5, 0)

        lbl_assinatura = QLabel("Desenvolvido por: <b>Samuel Faria</b>")
        lbl_assinatura.setStyleSheet("font-size: 10px; color: #888888; font-weight: normal;")
        lbl_assinatura.setAlignment(Qt.AlignRight)

        lbl_versao = QLabel("v1.0.0")
        lbl_versao.setStyleSheet('font-size: 10px; color: #bbbbbb')

        layout_rodape.addWidget(lbl_assinatura)
        layout_rodape.addStretch()
        layout_rodape.addWidget(lbl_versao)
        layout_principal.addLayout(layout_rodape)

        container = QWidget()
        container.setLayout(layout_principal)
        self.setCentralWidget(container)
        self.setFixedSize(620, 700) # Ajustado para acomodar os novos tamanhos

    def executar_fluxo(self):
        data_inicio = self.input_inicio.text()
        data_fim = self.input_fim.text()
        navegador_escolhido = self.combo_browser.currentText()
        tipo_nota = "emitidas" if self.radio_emitidas.isChecked() else "recebidas"
        caminho_usuario = self.input_destino.text()
        gerar_excel = self.check_relatorio.isChecked()
        compactar = self.check_compactar.isChecked()

        try:
            datetime.strptime(data_inicio, "%d/%m/%Y")
            datetime.strptime(data_fim, "%d/%m/%Y")
        except ValueError:
            QMessageBox.warning(self, "Erro", "Por favor, insira datas válidas no formato DD/MM/AAAA.")
            return

        if not caminho_usuario:
            QMessageBox.warning(self, "Erro", "Selecione uma pasta de destino antes de iniciar.")
            return

        self.btn_executar.setEnabled(False)
        self.btn_executar.setText("Processando...")

        self.thread = Worker(data_inicio, data_fim, navegador_escolhido, tipo_nota, caminho_usuario, gerar_relatorio=gerar_excel, compactar=compactar)
        self.thread.progresso.connect(self.barra_progresso.setValue)
        self.thread.log.connect(self.escrever_log)
        self.thread.finalizando.connect(self.on_finalizando)
        self.thread.erro.connect(self.on_erro)
        self.thread.finished.connect(lambda: self.btn_abrir_pasta.setEnabled(True))
        self.btn_abrir_pasta.setEnabled(False)

        self.cliente_atual = None
        # self.thread.finalizando.connect(self.on_finalizando)
        self.thread.start()

    def selecionar_diretorio(self):
        diretorio = QFileDialog.getExistingDirectory(self, "Selecionar Pasta de Destino")
        if diretorio:
            self.input_destino.setText(diretorio)
            self.config["DEFAULT"] = {"ultima_pasta": diretorio}
            with open(self.config_file, "w") as f:
                self.config.write(f)

    def escrever_log(self, mensagem):
        self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] {mensagem}")

    def on_finalizando(self):
        # 1. Mensagem de sucesso
        QMessageBox.information(self, "Sucesso", "Automação concluída com sucesso!")


        # 3. Reseta a interface
        self.btn_executar.setEnabled(True)
        self.btn_executar.setText("Executar Automação")
        self.btn_abrir_pasta.setEnabled(True)
        self.escrever_log("✅ Processo finalizado.")

    def on_erro(self, mensagem):
        QMessageBox.critical(self, "Erro", f"Ocorreu um problema:{mensagem}")
        self.resetar_botao()

    # def resetar_botao(self):
    #     self.btn_executar.setEnabled(True)
    #     self.btn_executar.setText("Executar Automação")

    def abrir_pasta_destino(self):
        """Abre a pasta onde os arquivos foram salvos no explorados de arquivos."""
        self.caminho_usuario = self.input_destino.text()
        if os.path.exists(self.caminho_usuario):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.caminho_usuario))
        else:
            QMessageBox.warning(self, "Aviso", " A pasta de destinho ainda não foi criada ou não existe.")