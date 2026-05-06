import os
import time
import shutil
import pandas as pd
import glob
import xml.etree.ElementTree as ET
import datetime

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.edge.options import Options as EdgeOptions

class NfseClient:
    def __init__(self, log_callback=None, progresso_callback=None):
        self.driver = None
        self.log_callback = log_callback
        self.progresso_callback = progresso_callback
        self.usuario_quer_relatorio = True
        self.diretorio_final = ""
        self.diretorio_canceladas = ""
        self.caminho_base_temporario = os.getcwd()
        self.dados_relatorio = []

    def info(self, mensagem):
        """Função auxiliar para enviar mensagens para a interface"""
        if self.log_callback:
            self.log_callback(mensagem)

    def iniciar_navegador(self, browser="Chrome"):
        self.info(f"Iniciando o navegador {browser}...")
        diretorio_temp = os.path.abspath(self.caminho_base_temporario)

        prefs = {
            "download.default_directory": diretorio_temp,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True,
            "profile.default_content_setting_values.automatic_downloads": 1,
            "profile.content_settings.exceptions.automatic_downloads.*.setting": 1,
            "profile.default_content_settings.popups": 0,
        }

        if browser == "Chrome":
            chrome_options = Options()
            chrome_options.add_experimental_option("prefs", prefs)
            chrome_options.add_argument("--start-maximized")
            self.driver = webdriver.Chrome(options=chrome_options)

        elif browser == "Edge":
            edge_options = EdgeOptions()
            edge_options.add_experimental_option("prefs", prefs)
            edge_options.add_argument("--start-maximized")
            self.driver = webdriver.Edge(options=edge_options)

        self.driver.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow", "downloadPath": diretorio_temp
        })
        return self.driver

    def preparar_pastas(self, caminho_base_usuario, data_inicio, data_fim, tipo_nota):
        self.info("Capturando dados da empresa para organizar pastas...")
        try:
            # 1. Captura o nome da empresa com split (Aprendizado anterior)
            elemento = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, '//*[@id="wgtMeusDados"]/div[2]/p[2]'))
            )
            texto_bruto = elemento.text

            # 2. Lógica para remover o "Nome:" do início
            if ":" in texto_bruto:
                nome_empresa = texto_bruto.split(":", 1)[1].strip()
            else:
                nome_empresa = texto_bruto.strip()

            # 3. Limpeza de caracteres que o Windows não aceita em pastas
            for char in '/\\:*?"<>|':
                nome_empresa = nome_empresa.replace(char, "")

            # 4. Formata o período e tipo
            periodo = f"{data_inicio.replace('/', '.')} a {data_fim.replace('/', '.')}"
            caminho_completo = os.path.join(caminho_base_usuario, "NFSe", nome_empresa,
                                            f"{periodo} - {tipo_nota.capitalize()}")

            # 5. Define os caminhos na classe
            self.diretorio_final = os.path.abspath(caminho_completo)
            self.diretorio_canceladas = os.path.join(self.diretorio_final, "Canceladas")

            # 6. CRIA AS PASTAS (Cria a árvore completa, incluindo a Canceladas)
            os.makedirs(self.diretorio_canceladas, exist_ok=True)

            self.info(f"Diretório definido: {nome_empresa}")
            return self.diretorio_final

        except Exception as e:
            self.info(f" Aviso: Usando pasta padrão devido a erro {e}")
            self.diretorio_final = os.path.abspath(os.path.join(caminho_base_usuario, "NFSe", "Empresa_Nao_Identificada"))
            os.makedirs(self.diretorio_canceladas, exist_ok=True)
            return self.diretorio_final

    def abrir_portal_e_aguardar_login(self):
        self.driver.get(
            "https://www.nfse.gov.br/EmissorNacional/Certificado"
        )

        wait = WebDriverWait(self.driver, 120)

        # Espera até aparecer link da área autenticada
        wait.until(
            EC.presence_of_element_located(
                (By.XPATH, "//a[contains(@href,'Emitidas')]")
            )
        )

    def ir_para_notas_emitidas(self):
        self.driver.get(
            "https://www.nfse.gov.br/EmissorNacional/Notas/Emitidas"
        )

    def ir_para_notas_recebidas(self):
        self.driver.get(
            "https://www.nfse.gov.br/EmissorNacional/Notas/Recebidas"
        )

    def consultar_periodo(self, data_inicio, data_fim):
        wait = WebDriverWait(self.driver, 30)

        def preencher_campo(id_campo, valor):
            campo = wait.until(EC.element_to_be_clickable((By.ID, id_campo)))
            campo.click()
            campo.send_keys(Keys.CONTROL + "a")
            campo.send_keys(Keys.BACKSPACE)
            campo.send_keys(valor)
            campo.send_keys(Keys.TAB)

        preencher_campo("datainicio", data_inicio)
        preencher_campo("datafim", data_fim)

        botao = self.driver.find_element(By.XPATH, '//*[@id="searchbar"]/form/div[2]/div[2]/div[2]/button')
        botao.click()

        # Espera tabela carregar
        wait.until(
            EC.presence_of_element_located(
                (By.XPATH, "//table")
            )
        )

    def configurar_diretorio_download_em_execucao(self, pasta):
        """Muda a pasta de download do Chrome/Edge sem fechar o navegador"""
        params = {
            "behavior": "allow",
            "downloadPath": os.path.abspath(pasta)
        }
        self.driver.execute_cdp_cmd("Page.setDownloadBehavior", params)

    def baixar_xmls(self):
        try:
            elemento_total = self.driver.find_element(By.XPATH, "/html/body/div[1]/div[4]/div[2]")
            texto_bruto = elemento_total.text
            import re
            numeros = re.findall(r'\d+', texto_bruto)
            total_geral = int(numeros[-1]) if numeros else 50
        except:
            total_geral = 100

        notas_processadas = 0

        while True:
            time.sleep(1)
            try:
                conteudo_antes = self.driver.find_element(By.XPATH, "//table/tbody/tr[1]").text
            except:
                conteudo_antes = None

            linhas = self.driver.find_elements(By.XPATH, "//table/tbody/tr")
            if not linhas:
                break

            for i in range(len(linhas)):
                try:
                    # Re-localiza a linha para evitar StaleElementReferenceException
                    linhas_atualizadas = self.driver.find_elements(By.XPATH, "//table/tbody/tr")
                    linha_atual = linhas_atualizadas[i]

                    # 1. Identifica se é cancelada
                    is_cancelada = False
                    try:
                        linha_atual.find_element(By.XPATH, ".//img[contains(@src, 'tb-cancelada.svg')]")
                        is_cancelada = True
                    except:
                        is_cancelada = False

                    # 2. Localiza o botão de ações (os três pontinhos)
                    botao = linha_atual.find_element(By.XPATH, ".//i[contains(@class, 'glyphicon-option-vertical')]/..")
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", botao)
                    time.sleep(0.2)

                    # 3. Define as opções de download
                    opcoes_download = [
                        {"label": "PDF", "xpath": ".//a[contains(., 'DANFS-e')] | .//span[contains(., 'DANFS-e')]"},
                        {"label": "XML", "xpath": ".//a[contains(., 'XML')] | .//span[contains(., 'XML')]"}
                    ]

                    for opcao in opcoes_download:
                        # AJUSTE CRÍTICO: Configura a pasta ANTES de cada clique
                        pasta_destino = self.diretorio_canceladas if is_cancelada else self.diretorio_final
                        self.configurar_diretorio_download_em_execucao(pasta_destino)
                        time.sleep(0.2)

                        # Abre o menu
                        self.driver.execute_script("arguments[0].click();", botao)
                        time.sleep(0.3)

                        # Tenta clicar no link de download (PDF ou XML)
                        elementos = self.driver.find_elements(By.XPATH, opcao["xpath"])
                        clicou = False
                        for el in elementos:
                            if el.is_displayed():
                                self.driver.execute_script("arguments[0].click();", el)
                                status = "CANCELADA" if is_cancelada else "NORMAL"
                                self.info(f"Baixando {opcao['label']} da nota {i + 1} ({status})...")
                                clicou = True
                                time.sleep(0.3)  # Tempo para o download iniciar
                                break

                        if not clicou:
                            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)

                    notas_processadas +=1
                    self.atualizar_progresso(notas_processadas, total_geral)

                except Exception as e:
                    self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)

            # --- PAGINAÇÃO ---
            try:
                btn_prox = self.driver.find_element(By.XPATH, "//a[@data-original-title='Próxima']")
                if "disabled" in btn_prox.find_element(By.XPATH, "./..").get_attribute("class"):
                    break
                self.driver.execute_script("arguments[0].click();", btn_prox)

                # Aguarda mudar o conteúdo
                mudou = False
                for _ in range(10):
                    time.sleep(0.8)
                    try:
                        if self.driver.find_element(By.XPATH, "//table/tbody/tr[1]").text != conteudo_antes:
                            mudou = True
                            break
                    except:
                        continue
                if not mudou: break
            except:
                break

        if self.usuario_quer_relatorio:
            self.extrair_dados_dos_xmls()

    def extrair_dados_dos_xmls(self):
        self.info(f"📊 Analisando XMLs para o relatório de notas {self.tipo_nota_atual}...")
        dados = []
        caminhos = [os.path.join(self.diretorio_final, "*.xml"),
                    os.path.join(self.diretorio_canceladas, "*.xml")]
        arquivos_xml = []
        for p in caminhos:
            arquivos_xml.extend(glob.glob(p))

        total_arquivos = len(arquivos_xml)
        if total_arquivos == 0:
            self.info("Nenhum XML encontrado para gerar relatório.")
            return

        for i, arquivo in enumerate(arquivos_xml):
            try:
                tree = ET.parse(arquivo)
                root = tree.getroot()

                def extrair_valor(tag):
                    el = root.find(f'.//{{*}}{tag}')
                    if el is not None and el.text:
                        try:
                            return float(el.text.replace(',', '.'))
                        except:
                            return 0.0
                    return 0.0

                numero = root.find('.//{*}nNFSe').text if root.find('.//{*}nNFSe') is not None else "N/A"
                competencia = root.find('.//{*}dCompet').text if root.find('.//{*}dCompet') is not None else "N/A"
                data = root.find('.//{*}dhEmi').text if root.find('.//{*}dhEmi') is not None else "N/A"
                valor = root.find('.//{*}vServ').text if root.find('.//{*}vServ') is not None else "N/A"
                status = "Cancelada" if "Canceladas" in arquivo else "Normal"

                # 1. Lógica de data individualizada
                def formatar_data_xml(dt_string):
                    if dt_string and dt_string != "N/A" and len(dt_string) >= 10:
                        p = dt_string[:10].split('-')
                        return f"{p[2]}/{p[1]}/{p[0]}" if len(p) == 3 else dt_string[:10]
                    return "N/A"

                data_emissao_br = formatar_data_xml(data)
                competencia_br = formatar_data_xml(competencia)

                # Lógica de Colunas: Se Emitidas -> Tomador | Se Recebidas -> Emitente

                if self.tipo_nota_atual == "emitidas":

                    parceiro_bloco = root.find('.//{*}toma') or root.find('.//{*}tom')

                    label_nome, label_doc = "Tomador (Cliente)", "CNPJ/CPF Cliente"

                else:

                    parceiro_bloco = root.find('.//{*}emit')

                    label_nome, label_doc = "Emitente (Fornecedor)", "CNPJ/CPF Fornecedor"

                    valores_bloco = root.find('.//{*}valores')

                nome_final = "Não Identificado"

                doc_final = "-"

                if parceiro_bloco is not None:
                    nome_el = parceiro_bloco.find('.//{*}xNome')
                    if nome_el is not None:
                        nome_final = nome_el.text

                    # Procura CNPJ ou CPF em qualquer subnível do bloco do parceiro
                    doc_el = parceiro_bloco.find('.//{*}CNPJ')
                    if doc_el is None:
                        doc_el = parceiro_bloco.find('.//{*}CPF')

                    # Se ainda assim for None, tenta uma busca profunda por qualquer tag que contenha o texto
                    if doc_el is None:
                        for el in parceiro_bloco.iter():
                            if 'CNPJ' in el.tag or 'CPF' in el.tag:
                                doc_el = el
                                break

                    if doc_el is not None and doc_el.text:
                        doc_final = self.formatar_doc(doc_el.text)

                # Conversão do valor principal
                try:
                    valor_float = float(valor.replace(',', '.'))
                except:
                    valor_float = 0.0

                # --- MONTAR LINHA (Fora do try anterior, mas dentro do try principal) ---
                linha = {
                    "Número NFSe": numero,
                    "Competência": competencia_br,
                    "Data da Emissão": data_emissao_br,
                    "Valor Serviço": valor_float,
                }

                if self.tipo_nota_atual == "recebidas":
                    linha.update({
                        "Base de Cálculo": extrair_valor('vBC'),
                        "ISSQN Apurado": extrair_valor('vISSQN'),
                        "Total Retenções": extrair_valor('vTotalRet'),
                        "Valor Líquido": extrair_valor('vLiq'),
                        "Emitente (Fornecedor)": nome_final,
                        "CNPJ/CPF Fornecedor": doc_final,
                    })
                elif self.tipo_nota_atual == "emitidas":
                    linha.update({
                        "ISSQN Retido": extrair_valor('vISSQN'),
                        "Total de Retenções Federais": extrair_valor('vRetIRRF'),
                        "Previdenciário": extrair_valor('vRetCP'),
                        "Valor Líquido": extrair_valor('vLiq'),
                        "Desconto Incondicionado": extrair_valor('vDescIncond'),
                        "Tomador (Cliente)": nome_final,
                        "CNPJ/CPF Cliente": doc_final,
                    })

                linha["Status"] = status
                dados.append(linha)

            except Exception as e:
                self.info(f"Erro no XML {os.path.basename(arquivo)}: {e}")
                continue

        if dados:
            df = pd.DataFrame(dados)
            nome_arq = f"Relatorio_Notas_{self.tipo_nota_atual.capitalize()}.xlsx"
            caminho_excel = os.path.join(self.diretorio_final, nome_arq)

            writer = pd.ExcelWriter(caminho_excel, engine='xlsxwriter')
            df.to_excel(writer, index=False, sheet_name=f'Relatorio {self.tipo_nota_atual}')

            workbook = writer.book
            worksheet = writer.sheets[f'Relatorio {self.tipo_nota_atual}']

            # --- DEFINIÇÃO DOS FORMATOS ---
            formato_cabecalho = workbook.add_format({
                'bold': True,
                'bg_color': '#D3D3D3',
                'border': 1,
                'align': 'center',
                'valign': 'vcenter'
            })

            # Formato Centralizado (Padrão para textos e datas)
            formato_centro = workbook.add_format({
                'align': 'center',
                'valign': 'vcenter'
            })

            # Formato Moeda (Centralizado também!)
            formato_moeda = workbook.add_format({
                'num_format': 'R$ #,##0.00',
                'align': 'center',
                'valign': 'vcenter'
            })

            # --- APLICAÇÃO NAS COLUNAS ---
            for i, col in enumerate(df.columns):
                # Cálculo de largura (Autofit)
                largura = max(df[col].astype(str).map(len).max(), len(col)) + 2
                largura = min(largura, 60)

                # Se a coluna for de valor, usa o formato_moeda (que já centraliza)
                if any(k in col.upper() for k in ['VALOR', 'ISSQN', 'BASE', 'TOTAL', 'LÍQUIDO', 'PREVIDENCIÁRIO']):
                    worksheet.set_column(i, i, largura, formato_moeda)
                else:
                    # Todas as outras colunas (Número, Data, CNPJ, Status) ficam centralizadas
                    worksheet.set_column(i, i, largura, formato_centro)

                # Reaplica o cabeçalho no topo (sempre centralizado e negrito)
                worksheet.write(0, i, col, formato_cabecalho)

            worksheet.freeze_panes(1, 0)

            writer.close()
        else:
            self.info("⚠️ Sem dados para formatar.")

    def formatar_doc(self, doc):
        doc = "".join(filter(str.isdigit, str(doc)))

        if len(doc) == 11: # CPF
            return f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
        elif len(doc) == 14: # CNPJ
            return f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
        return doc

    def atualizar_progresso(self, atual, total):
        if self.progresso_callback and total > 0:
            porcentagem = int((atual / total) * 100)
            self.progresso_callback(porcentagem)

    def compactar_resultado(self):
        """Compacta a pasta base de resultados em um arquivo ZIP"""
        try:
            self.log_callback("Compactando arquivos em pacote ZIP...")
            pasta_para_zipar = self.diretorio_final
            data_str = datetime.datetime.now().strftime("%d-%m-%Y")
            nome_zip = f"Notas_{self.tipo_nota_atual}_{data_str}"
            destino_zip = os.path.join(os.path.dirname(pasta_para_zipar), nome_zip)
            shutil.make_archive(destino_zip, 'zip', pasta_para_zipar)
            self.log_callback(f"Compactação concluída: {nome_zip}.zip")
        except Exception as e:
            self.log_callback(f"Erro ao compactar: {e}")

    # def encerrar(self):
    #     """Fecha o navegador com segurança."""
    #     if self.driver:
    #         try:
    #             self.driver.quit()
    #             self.info("🌐 Navegador encerrado.")
    #         except Exception as e:
    #             print(f"Erro ao fechar navegador: {e}")
