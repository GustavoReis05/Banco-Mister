import os
import signal
from functools import partial
from pathlib import Path

from flask import Flask, flash, get_flashed_messages, redirect, request, url_for
from markupsafe import Markup, escape

from banco import Banco, RepositorioJSON


# ===========================================================================
# Construtor de HTML em Python puro
# ===========================================================================
ELEMENTOS_VAZIOS = {"meta", "link", "input", "br", "hr"}


def _renderizar(filho):
    """Converte um filho (texto, lista, Markup, None) em HTML seguro."""
    if filho is None or filho is False:
        return Markup("")
    if isinstance(filho, Markup):
        return filho
    if isinstance(filho, (list, tuple)):
        return Markup("").join(_renderizar(f) for f in filho)
    return escape(str(filho))


def tag(nome, *filhos, **atributos):
    """Monta um elemento HTML. Use `classe=` no lugar de `class=`."""
    texto_atributos = ""
    for chave, valor in atributos.items():
        if valor is None or valor is False:
            continue
        chave = "class" if chave == "classe" else chave
        if valor is True:
            texto_atributos += f" {chave}"
        else:
            texto_atributos += f' {chave}="{escape(str(valor))}"'

    abertura = f"<{nome}{texto_atributos}>"
    if nome in ELEMENTOS_VAZIOS:
        return Markup(abertura)

    return Markup(abertura) + _renderizar(list(filhos)) + Markup(f"</{nome}>")


class _Html:
    """Atalho: h.div(...), h.input(...), h.table(...) etc."""

    def __getattr__(self, nome):
        return partial(tag, nome)


h = _Html()


# ===========================================================================
# Estrutura comum das páginas
# ===========================================================================
LINKS_MENU = [
    ("inicio", "Início"),
    ("pagina_cadastro", "Cadastros"),
    ("pagina_lista", "Listagem"),
    ("pagina_busca", "Busca"),
    ("pagina_operacoes", "Operações"),
    ("pagina_extrato", "Extrato"),
    ("pagina_servicos", "Serviços"),
    ("pagina_extremos_saldos", "Extremos de Saldo"),
    ("pagina_grafico_pizza", "Gráfico de Patrimônio"),
    ("pagina_grafico_barras", "Gráfico de Movimentações"),
]


def _menu():
    links = [h.a(texto, href=url_for(endpoint)) for endpoint, texto in LINKS_MENU]
    return [h.nav(Markup(" | ").join(links)), h.hr()]


def _mensagens_flash():
    mensagens = get_flashed_messages()
    if not mensagens:
        return None
    return h.ul([h.li(h.strong(m)) for m in mensagens])


def _pagina(titulo, css, *corpo, menu=True):
    """Documento completo. `css` é o nome do CSS específico da página (ou None)."""
    arquivos_css = ["style.css"] + ([css] if css else [])
    cabecalho = h.head(
        h.meta(charset="UTF-8"),
        h.title(f"Banco Mister - {titulo}"),
        [h.link(rel="stylesheet", href=url_for("static", filename=a)) for a in arquivos_css],
    )
    conteudo = h.body(_menu() if menu else None, list(corpo))
    return Markup("<!DOCTYPE html>\n") + h.html(cabecalho, conteudo, lang="pt-BR")


def _campo(rotulo, controle):
    return [h.label(rotulo), h.br(), controle, h.br(), h.br()]


def _tabela(cabecalhos, linhas):
    return h.table(
        h.thead(h.tr([h.th(c) for c in cabecalhos])),
        h.tbody([h.tr([h.td(c) for c in linha]) for linha in linhas]),
        border="1",
        cellpadding="6",
    )


def _lista_detalhes(itens):
    return h.ul([h.li(h.strong(rotulo), f" {valor}") for rotulo, valor in itens])


# ===========================================================================
# Páginas
# ===========================================================================


def moeda(valor):
    """Metodo para formatar os milhares dos valora monetários"""
    return f"R$ {float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pagina_inicio(numero_agencias, numero_clientes, numero_contas, indicadores):
    return _pagina(
        "Início", "index.css",
        h.h1("🏦 Banco Mister - Painel Geral"),
        _lista_detalhes([
            ("Agências ativas:", numero_agencias),
            ("Clientes cadastrados:", numero_clientes),
            ("Contas abertas:", numero_contas),
            ("Montante total em custódia:", moeda(indicadores["saldo_total"])),
            ("Maior saldo registrado:", moeda(indicadores["maior_saldo"])),
            ("Saldo médio por conta:", moeda(indicadores["saldo_medio"])),
        ]),
        h.form(
            h.p("Deseja gravar todas as alterações no banco de dados e encerrar o sistema?"),
            h.button("Salvar Dados e Sair", type="submit", classe="btn-sair"),
            classe="form-sair", action=url_for("sair"), method="POST",
        ),
    )


def pagina_cadastros():
    return _pagina(
        "Cadastros", "cadastro.css",
        h.h1("Cadastros"),
        _mensagens_flash(),

        
        h.h2("Novo Cliente"),
        h.form(
            _campo(
                "CPF:",
                h.input(type="text", name="cpf", required=True),
            ),
            _campo(
                "Nome Completo:",
                h.input(type="text", name="nome", required=True),
            ),
            _campo(
                "Telefone:",
                h.input(type="text", name="telefone", required=True),
            ),
            _campo(
                "Email:",
                h.input(type="email", name="email", required=True),
            ),
            _campo(
                "Número da Agência:",
                h.input(
                    type="text",
                    name="numero_agencia",
                    placeholder="Ex: 0001",
                    required=True,
                ),
            ),
            h.button("Cadastrar Cliente", type="submit"),
            action=url_for("receber_cadastro_cliente"),
            method="POST",
        ),


        h.hr(),
        h.h2("Nova Conta"),
        h.form(
            _campo(
                "Cliente (CPF):",
                h.input(
                    type="text",
                    name="termo_busca",
                    placeholder="Digite o CPF do titular",
                    required=True,
                ),
            ),
            _campo(
                "Número da Conta:",
                h.input(
                    type="text",
                    name="numero_conta",
                    required=True,
                ),
            ),
            _campo(
                "Número da Agência:",
                h.input(
                    type="text",
                    name="numero_agencia",
                    placeholder="Ex: 0001",
                    required=True,
                ),
            ),
            _campo(
                "Tipo de Conta:",
                h.select(
                    h.option("Conta Corrente", value="ContaCorrente"),
                    h.option("Conta Poupança", value="ContaPoupanca"),
                    name="tipo",
                    required=True,
                ),
            ),
            h.button("Abrir Conta", type="submit"),
            action=url_for("cadastrar_conta"),
            method="POST",
        ),
    )



def pagina_listagem(agencias):
    """Estruturação da pagina de listagem geral. 
    Ela gera uma lista segmentada por agencia, informando os clientes de cada agencia e cada conta do cliente"""

    blocos_agencias = []

    for agencia in agencias:
        blocos_clientes = []

        for cliente in agencia["clientes"]:
            linhas_contas = []

            for conta in cliente["contas"]:
                linhas_contas.append([
                    conta["numero"],
                    conta["tipo"],
                    moeda(conta["saldo"])
                ])

            if linhas_contas:
                bloco_contas = _tabela(
                    ["Número", "Tipo", "Saldo"],
                    linhas_contas
                )
            else:
                bloco_contas = h.p("Nenhuma conta cadastrada.")

            blocos_clientes.append(
                h.div(
                    h.h3(cliente["nome"]),
                    h.p(f"CPF: {cliente['cpf']}"),
                    h.p(f"Telefone: {cliente['telefone']}"),
                    h.p(f"E-mail: {cliente['email']}"),
                    h.h4("Contas do cliente"),
                    bloco_contas,
                    classe="cliente-card"
                )
            )

        if not blocos_clientes:
            blocos_clientes = [
                h.p("Nenhum cliente cadastrado nesta agência.")
            ]

        blocos_agencias.append(
            h.div(
                h.h2(
                    f"Agência {agencia['numero']} - {agencia['nome']}"
                ),
                h.p(f"Endereço: {agencia['endereco']}"),
                h.h3("Clientes da agência"),
                blocos_clientes,
                classe="agencia-card"
            )
        )

    if not blocos_agencias:
        blocos_agencias = [
            h.p("Nenhuma agência cadastrada.")
        ]

    return _pagina(
        "Listagem Geral",
        "lista.css",
        h.h1("Listagem Geral"),
        blocos_agencias
    )





def _detalhes_resultado(tipo, resultado):

    if tipo == "cliente":
        return [
            ("CPF:", resultado.get("cpf")),
            ("Nome:", resultado.get("nome")),
            ("Telefone:", resultado.get("telefone")),
            ("Email:", resultado.get("email")),
        ]

    if tipo == "conta":
        detalhes = [
            ("Titular:", resultado.get("titular", "Não identificado")),
            ("Número da Conta:", resultado.get("numero")),
            ("Agência:", resultado.get("agencia")),
            ("Tipo:", resultado.get("tipo")),
            ("Saldo:", moeda(resultado.get("saldo", 0))),
        ]

        if resultado.get("tipo") == "ContaCorrente":
            detalhes.append(
                ("Tarifa mensal:", moeda(resultado.get("tarifaMensal", 0)))
            )

            chaves = resultado.get("chavesPix", [])

            if chaves:
                detalhes.append(
                    ("Chaves Pix:", ", ".join(chaves))
                )
            else:
                detalhes.append(
                    ("Chaves Pix:", "Nenhuma chave cadastrada")
                )

        elif resultado.get("tipo") == "ContaPoupanca":
            taxa = resultado.get("taxaRendimento", 0)

            detalhes.append(
                ("Taxa de rendimento mensal:", f"{taxa * 100:.2f}%")
            )

        return detalhes

    if tipo == "agencia":
        return [
            ("Número:", resultado.get("numero")),
            ("Nome:", resultado.get("nome")),
            ("Endereço:", resultado.get("endereco")),
        ]

    return []



def pagina_consulta(tipo, termo, resultado, mensagem):
    opcoes = [
        ("cliente", "Cliente (Nome)"),
        ("conta", "Conta (Número)"),
        ("agencia", "Agência (Código)"),
    ]

    if tipo == "cliente" and isinstance(resultado, list):

        bloco_resultado = [
            h.h3(
                f"Clientes encontrados: {len(resultado)}",
                classe="titulo-resultados"
            ),

            *[
                h.div(
                    h.h4(cliente["nome"], classe="cliente-nome"),

                        h.div(
                            h.p(f"CPF: {cliente['cpf']}"),
                            h.p(f"Telefone: {cliente['telefone']}"),
                            h.p(f"E-mail: {cliente['email']}"),
                            classe="cliente-dados"
                        ),
                    

                    h.ul([
                        h.li(
                            f"Conta: {conta['numero']} | "
                            f"Tipo: {conta['tipo']} | "
                            f"Saldo: {moeda(conta['saldo'])}"
                        )
                        for conta in cliente["contas"]
                    ], classe="lista-contas")
                    if cliente["contas"]
                    else h.p("Nenhuma conta cadastrada."),

                    classe="cliente-card"
                )
                for cliente in resultado
            ]
        ] if resultado else None

    else:
        bloco_resultado = [
            h.h3("Resultado encontrado"),
            _lista_detalhes(_detalhes_resultado(tipo, resultado))
        ] if resultado else None

    return _pagina(
        "Busca", "busca.css",
        h.h1("Consultar Registros"),

        h.form(
            h.label("Buscar por:"),
            h.select(
                [
                    h.option(texto, value=valor, selected=(tipo == valor))
                    for valor, texto in opcoes
                ],
                name="tipo"
            ),
            h.input(
                type="text",
                name="termo",
                value=termo,
                placeholder="Digite sua pesquisa",
                required=True
            ),
            h.button("Pesquisar", type="submit"),
            action=url_for("pagina_busca"),
            method="GET"
        ),

        h.hr(),
        h.p(mensagem) if mensagem else None,
        bloco_resultado
    )



def pagina_operacoes_bancarias():
    return _pagina(
        "Operações", "operacoes.css",
        h.h1("Operações Bancárias"),
        _mensagens_flash(),

        # DEPÓSITO
        h.h2("Depósito"),
        h.form(
            h.input(
                type="hidden",
                name="operacao",
                value="depositar"
            ),

            _campo(
                "CPF do titular: ",
                h.input(
                    type="text",
                    name="cpf",
                    required=True
                )

            ),

            _campo(
                "Número da Conta:",
                h.input(
                    type="text",
                    name="numero_conta",
                    required=True
                )
            ),

            _campo(
                "Valor (R$):",
                h.input(
                    type="text",
                    name="valor",
                    required=True
                )
            ),

            h.button("Depositar", type="submit"),
            action=url_for("pagina_operacoes"),
            method="POST"
        ),

        h.hr(),

        # SAQUE
        h.h2("Saque"),
        h.form(
            h.input(
                type="hidden",
                name="operacao",
                value="sacar"
            ),

            _campo(
                "CPF do Titular:",
                h.input(
                    type="text",
                    name="cpf",
                    required=True
                )
            ),

            _campo(
                "Número da Conta:",
                h.input(
                    type="text",
                    name="numero_conta",
                    required=True
                )
            ),

            _campo(
                "Valor (R$):",
                h.input(
                    type="text",
                    name="valor",
                    required=True
                )
            ),

            h.button("Sacar", type="submit"),
            action=url_for("pagina_operacoes"),
            method="POST"
        ),

        h.hr(),

        # TRANSFERÊNCIA
        h.h2("Transferência"),
        h.form(
            h.input(
                type="hidden",
                name="operacao",
                value="transferir"
            ),

            _campo(
                "CPF do Titular da conta de origem:",
                h.input(
                    type="text",
                    name="cpf",
                    required=True
                )
            ),

            _campo(
                "Conta de Origem:",
                h.input(
                    type="text",
                    name="numero_conta",
                    required=True
                )
            ),

            _campo(
                "Conta de Destino:",
                h.input(
                    type="text",
                    name="numero_destino",
                    required=True
                )
            ),

            _campo(
                "Valor (R$):",
                h.input(
                    type="text",
                    name="valor",
                    required=True
                )
            ),

            h.button("Transferir", type="submit"),
            action=url_for("pagina_operacoes"),
            method="POST"
        )
    )


def pagina_extrato(numero_conta="", conta=None, titular=None, mensagem=None):
    """Constrói a página de consulta ao extrato bancário."""

    if conta is None:
        bloco_extrato = (
            h.p(mensagem)
            if mensagem
            else h.p("Informe o número de uma conta para consultar o extrato.")
        )

    else:
        transacoes = conta.emitirExtrato()

        if transacoes:
            linhas = []

            for transacao in reversed(transacoes):
                data = transacao.data
                tipo = transacao.tipo.replace("_", " ").title()
                valor = transacao.valor

                linhas.append([
                    data,
                    tipo,
                    moeda(valor)
                ])

            bloco_extrato = _tabela(
                ["Data", "Operação", "Valor"],
                linhas,
            )
        else:
            bloco_extrato = h.p(
                "Esta conta ainda não possui movimentações."
            )

        bloco_extrato = [
            h.h2(f"Extrato da Conta {conta.numero}"),

            h.div(
                h.p(f"Titular: {titular.nome if titular else 'Não identificado'}"),
                h.p(f"CPF: {titular.cpf if titular else 'Não identificado'}"),
                h.p(f"Agência: {conta.agencia.numero}"),
                h.p(f"Tipo: {conta.tipo}"),
                h.p(f"Saldo atual: {moeda(conta.getSaldo())}"),
                classe="dados-extrato"
            ),

            h.hr(),
            bloco_extrato,
        ]


    return _pagina(
        "Extrato Bancário",
        "extrato.css",
        h.h1("Extrato Bancário"),

        h.form(
            _campo(
                "Número da Conta:",
                h.input(
                    type="text",
                    name="numero_conta",
                    value=numero_conta,
                    placeholder="N° Conta",
                    required=True,
                ),
            ),
            h.button("Consultar Extrato", type="submit"),
            action=url_for("pagina_extrato"),
            method="GET",
        ),

        h.hr(),
        bloco_extrato,
    )



def pagina_servicos(numero_conta="", meses="", projecao=None, mensagem=None):
    """Atualização de cadastro, encerramento, Pix, tarifa, rendimentos e resgate."""

    if projecao is not None:
        bloco_projecao = [
            h.h3("Resultado da Projeção"),
            _lista_detalhes([
                ("Conta:", projecao["numero_conta"]),
                ("Saldo atual:", moeda(projecao["saldo_atual"])),
                ("Taxa de rendimento mensal:", f"{projecao['taxa'] * 100:.2f}%"),
                ("Prazo:", f"{projecao['meses']} mês(es)"),
                ("Saldo projetado:", moeda(projecao["saldo_projetado"])),
                ("Rendimento estimado:", moeda(projecao["rendimento"])),
            ]),
        ]
    elif mensagem:
        bloco_projecao = h.p(h.strong(mensagem))
    else:
        bloco_projecao = None

    tipos_chave = [
        ("cpf", "CPF"),
        ("email", "E-mail"),
        ("telefone", "Telefone"),
        ("aleatoria", "Chave aleatória"),
    ]

    return _pagina(
        "Serviços", None,
        h.h1("Serviços Bancários"),
        _mensagens_flash(),

        h.h2("Atualizar Cadastro"),
        h.p("Deixe em branco os campos que não deseja alterar."),
        h.form(
            _campo("Cliente (CPF):",
                   h.input(type="text", name="termo_busca", required=True)),
            _campo("Novo Nome:", h.input(type="text", name="nome")),
            _campo("Novo Telefone:", h.input(type="text", name="telefone")),
            _campo("Novo Email:", h.input(type="email", name="email")),
            h.button("Atualizar Cadastro", type="submit"),
            action=url_for("atualizar_cadastro"), method="POST",
        ),

        h.hr(),
        h.h2("Encerrar Conta"),
        h.p("Só é possível encerrar contas com saldo zero."),
        h.form(
            _campo("Número da Conta:", h.input(type="text", name="numero_conta", required=True)),
            h.button("Encerrar Conta", type="submit"),
            action=url_for("encerrar_conta"), method="POST",
            onsubmit="return confirm('Deseja realmente encerrar esta conta?')",
        ),

        h.hr(),
        h.h2("Cadastrar Chave Pix"),
        h.p("Apenas contas correntes. Para chave aleatória, deixe a chave em branco."),
        h.form(
            _campo("Número da Conta:", h.input(type="text", name="numero_conta", required=True)),
            _campo("Tipo de Chave:",
                   h.select([h.option(texto, value=valor) for valor, texto in tipos_chave],
                            name="tipo_chave", required=True)),
            _campo("Chave:", h.input(type="text", name="chave",
                                     placeholder="CPF, e-mail ou telefone")),
            h.button("Cadastrar Chave", type="submit"),
            action=url_for("cadastrar_chave_pix"), method="POST",
        ),

        h.hr(),
        h.h2("Cobrar Tarifa Mensal"),
        h.p("Desconta a tarifa mensal de todas as contas correntes."),
        h.form(
            h.button("Cobrar Tarifa Mensal", type="submit"),
            action=url_for("cobrar_tarifa_mensal"), method="POST",
            onsubmit="return confirm('Cobrar a tarifa mensal de todas as contas correntes?')",
        ),

        h.hr(),
        h.h2("Aplicar Rendimentos"),
        h.p("Credita o rendimento mensal em todas as contas poupança."),
        h.form(
            h.button("Aplicar Rendimentos", type="submit"),
            action=url_for("aplicar_rendimentos"), method="POST",
            onsubmit="return confirm('Aplicar o rendimento em todas as contas poupança?')",
        ),

        h.hr(),
        h.h2("Projeção de Rendimentos"),
        h.form(
            _campo("Número da Conta (poupança):",
                   h.input(type="text", name="numero_conta", value=numero_conta, required=True)),
            _campo("Meses:",
                   h.input(type="number", name="meses", value=meses,
                           min="0", max="1200", required=True)),
            h.button("Projetar", type="submit"),
            action=url_for("pagina_servicos"), method="GET",
        ),
        bloco_projecao,

        h.hr(),
        h.h2("Resgate Total da Poupança"),
        h.form(
            _campo("Número da Conta (poupança):",
                   h.input(type="text", name="numero_conta", required=True)),
            h.button("Resgatar Tudo", type="submit"),
            action=url_for("resgatar_poupanca"), method="POST",
            onsubmit="return confirm('Resgatar todo o saldo desta poupança?')",
        ),
    )


def pagina_extremos(possui_contas, extremos):
    if possui_contas:
        corpo = _lista_detalhes([
            ("Maior Saldo:", moeda(extremos["maior_saldo"])),
            ("Menor Saldo:", moeda(extremos["menor_saldo"])),
        ])
    else:
        corpo = h.p("Não há contas cadastradas no momento para calcular os extremos de saldo.")

    return _pagina("Extremos de Saldo", "min_max_saldo.css", h.h1("Menor e Maior Saldo"), corpo)


def pagina_encerramento():
    return _pagina(
        "Encerramento", None,
        h.div(
            h.h1("✅ Dados salvos com sucesso!"),
            h.p("Você já pode fechar esta aba."),
            classe="encerramento",
        ),
        menu=False,
    )


def pagina_grafico_pizza(grafico=None, mensagem=None):
    return _pagina(
        "Gráfico de Patrimônio",
        "graficos.css",
        None,
        h.h1("Distribuição do Patrimônio"),

        h.form(
            _campo(
                "CPF do cliente:",
                h.input(
                    type="text",
                    name="cpf",
                    required=True
                )
            ),

            h.button("Gerar Gráfico", type="submit"),

            action=url_for("pagina_grafico_pizza"),
            method="GET"
        ),

        h.hr(),

        h.p(mensagem) if mensagem else None,

        grafico
    )


def pagina_grafico_barras(grafico=None, mensagem=None):
    return _pagina(
        "Gráfico de Movimentações",
        "graficos.css",
        None,
        h.h1("Movimentações Mensais"),

        h.form(
            _campo(
                "CPF do cliente:",
                h.input(
                    type="text",
                    name="cpf",
                    required=True
                )
            ),

            h.button("Gerar Gráfico", type="submit"),

            action=url_for("pagina_grafico_barras"),
            method="GET"
        ),

        h.hr(),

        h.p(mensagem) if mensagem else None,

        grafico
    )

# ===========================================================================
# Aplicação
# ===========================================================================
class BancoMisterApp:
    """Encapsula o Flask, as rotas e o acesso ao Banco."""



    OPERACOES = {
        "sacar": lambda banco, f: banco.sacar(f.get("cpf", ""), f.get("numero_conta", ""), f.get("valor", "")),
        "depositar": lambda banco, f: banco.depositar(f.get("cpf", ""), f.get("numero_conta", ""), f.get("valor", "")),
        "transferir": lambda banco, f: banco.transferir(
            f.get("cpf", ""),f.get("numero_conta", ""), f.get("numero_destino", ""), f.get("valor", "")
        ),
    }

    def __init__(self, arquivo_dados=None):
        self.flask = Flask(__name__)
        self.flask.secret_key = "banco-mister"

        self.repositorio = RepositorioJSON(
            arquivo_dados or Path(__file__).parent / "dados_bancarios.json"
        )

        self.banco = Banco(self.repositorio)
        self._salvou = False
        self._encerrando = False
        self._registrar_rotas()

    # ---------------------------------------------------------- utilitários
    def _banco(self):
        return self.banco

    def _cadastrar(self, acao, mensagem_sucesso, **campos):
        """Fluxo comum dos três cadastros."""
        banco = self._banco()
        try:
            acao(banco)(**{p: request.form.get(c, "") for p, c in campos.items()})

        except ValueError as erro:
            flash(str(erro))

        else:
            flash(mensagem_sucesso)

        return redirect(url_for("pagina_cadastro"))

    def _servico(self, acao):
        """Fluxo comum dos serviços: executa, avisa o resultado e volta à página."""
        try:
            mensagem = acao(self._banco(), request.form)

        except ValueError as erro:
            flash(str(erro))

        else:
            flash(mensagem)

        return redirect(url_for("pagina_servicos"))

    def _registrar_rotas(self):
        rotas = [
            ("/", "inicio", self.inicio, ["GET"]),
            ("/cadastro", "pagina_cadastro", self.pagina_cadastro, ["GET"]),
            ("/cadastrar-cliente", "receber_cadastro_cliente", self.cadastrar_cliente, ["POST"]),
            ("/cadastrar-conta", "cadastrar_conta", self.cadastrar_conta, ["POST"]),
            ("/lista", "pagina_lista", self.pagina_lista, ["GET"]),
            ("/busca", "pagina_busca", self.pagina_busca, ["GET"]),
            ("/operacoes", "pagina_operacoes", self.pagina_operacoes, ["GET", "POST"]),
            ("/extrato", "pagina_extrato", self.pagina_extrato, ["GET"]),
            ("/servicos", "pagina_servicos", self.pagina_servicos, ["GET"]),
            ("/servicos/atualizar-cadastro", "atualizar_cadastro", self.atualizar_cadastro, ["POST"]),
            ("/servicos/encerrar-conta", "encerrar_conta", self.encerrar_conta, ["POST"]),
            ("/servicos/chave-pix", "cadastrar_chave_pix", self.cadastrar_chave_pix, ["POST"]),
            ("/servicos/tarifa-mensal", "cobrar_tarifa_mensal", self.cobrar_tarifa_mensal, ["POST"]),
            ("/servicos/rendimentos", "aplicar_rendimentos", self.aplicar_rendimentos, ["POST"]),
            ("/servicos/resgate-poupanca", "resgatar_poupanca", self.resgatar_poupanca, ["POST"]),
            ("/min_max_saldo", "pagina_extremos_saldos", self.pagina_extremos_saldos, ["GET"]),
            ("/graficos/pizza", "pagina_grafico_pizza", self.pagina_grafico_pizza, ["GET"]),
            ("/graficos/barras", "pagina_grafico_barras", self.pagina_grafico_barras, ["GET"]),
            ("/sair", "sair", self.sair, ["POST"]),
        ]
        for caminho, endpoint, view, metodos in rotas:
            self.flask.add_url_rule(caminho, endpoint, view, methods=metodos)

    # --------------------------------------------------------------- rotas
    def inicio(self):
        banco = self._banco()
        return pagina_inicio(
            numero_agencias= len(banco.agencias),
            numero_clientes=len(banco.clientes),
            numero_contas=len(banco.contas),
            indicadores=banco.indicadores_saldos(),
        )

    def pagina_cadastro(self):
        return pagina_cadastros()


    def cadastrar_cliente(self):
        return self._cadastrar(
            lambda b: b.cadastrar_cliente,
            "Cliente cadastrado com sucesso!",
            nome="nome",
            cpf="cpf",
            telefone="telefone",
            email="email",
            numero_agencia="numero_agencia",
        )


    
    def cadastrar_conta(self):
        return self._cadastrar(
            lambda b: b.cadastrar_conta,
            "Conta cadastrada com sucesso!",
            termo_busca="termo_busca",
            numero_conta="numero_conta",
            tipo="tipo",
            numero_agencia="numero_agencia",
        )


    
    def pagina_lista(self):
        banco = self._banco()

        agencias = [
            agencia.to_dict()
            for agencia in banco.agencias
        ]

        return pagina_listagem(agencias)

    
    def pagina_busca(self):
        """Página responsável pelas buscas de clientes, contas ou agencias"""
        tipo = request.args.get("tipo", "cliente")
        termo = request.args.get("termo", "").strip()
        
        resultado= None
        mensagem= None

        if "termo" in request.args:

            if not termo:
                mensagem = "Informe um termo para realizar a busca."

            elif tipo == "cliente":
                encontrados = self.banco.procurar_clientes(termo)

                if encontrados:
                    resultado = encontrados
                else:
                    mensagem = "Nenhum cliente encontrado."

            elif tipo == "conta":
                conta = self.banco.procurar_conta(termo)

                if conta is not None:
                    resultado = conta.to_dict()

                    for cliente in self.banco.clientes:
                        if conta in cliente.getContas():
                            resultado["titular"] = cliente.nome
                            break

                else:
                    mensagem = "Conta não encontrada."


            elif tipo == "agencia":
                agencia = self.banco.procurar_agencia(termo)

                if agencia is not None:
                    resultado = agencia.to_dict()
                else:
                    mensagem = "Agência não encontrada."

        return pagina_consulta(tipo, termo, resultado, mensagem)



    def pagina_grafico_pizza(self):
        cpf = request.args.get("cpf", "").strip()

        grafico = None
        mensagem = None

        if cpf:
            try:
                cliente = self.banco.procurar_cliente(cpf)

                if cliente is None:
                    raise ValueError("Cliente não encontrado.")

                fig = cliente.grafico_pizza()

                grafico = Markup(
                    fig.to_html(
                        full_html=False,
                        include_plotlyjs=True
                    )
                )

            except ValueError as erro:
                mensagem = str(erro)

        return pagina_grafico_pizza(grafico, mensagem)


    def pagina_grafico_barras(self):
        cpf = request.args.get("cpf", "").strip()

        grafico = None
        mensagem = None

        if cpf:
            try:
                cliente = self.banco.procurar_cliente(cpf)

                if cliente is None:
                    raise ValueError("Cliente não encontrado.")

                fig = cliente.grafico_barras()

                grafico = Markup(
                    fig.to_html(
                        full_html=False,
                        include_plotlyjs=True
                    )
                )

            except ValueError as erro:
                mensagem = str(erro)

        return pagina_grafico_barras(grafico, mensagem)
    

    def pagina_operacoes(self):
        if request.method == "POST":
            banco = self._banco()
            executar = self.OPERACOES.get(request.form.get("operacao", ""))
            try:
                if executar is None:
                    raise ValueError("Selecione uma operação válida.")
                mensagem = executar(banco, request.form)

            except ValueError as erro:
                flash(str(erro))

            else:
                flash(mensagem)

            return redirect(url_for("pagina_operacoes"))

        return pagina_operacoes_bancarias()

    def pagina_extrato(self):
        """Busca uma conta e apresenta seu extrato."""
        numero_conta = request.args.get("numero_conta", "").strip()

        conta = None
        titular = None
        mensagem = None

        if numero_conta:
            conta = self.banco.procurar_conta(numero_conta)

            if conta is None:
                mensagem = "Conta não encontrada."

            else:
                for cliente in self.banco.clientes:
                    if conta in cliente.getContas():
                        titular = cliente
                        break

        return pagina_extrato(
            numero_conta=numero_conta,
            conta=conta,
            titular= titular,
            mensagem=mensagem
        )

    def pagina_servicos(self):
        numero_conta = request.args.get("numero_conta", "").strip()
        meses = request.args.get("meses", "").strip()
        projecao, mensagem = None, None

        if "numero_conta" in request.args:
            try:
                projecao = self._banco().projetar_rendimento(numero_conta, meses)
            except ValueError as erro:
                mensagem = str(erro)

        return pagina_servicos(numero_conta, meses, projecao, mensagem)

    def atualizar_cadastro(self):
        return self._servico(
            lambda b, f: b.atualizar_cliente(
                f.get("termo_busca", ""), f.get("nome", ""),
                f.get("telefone", ""), f.get("email", ""),
            )
        )

    def encerrar_conta(self):
        return self._servico(lambda b, f: b.encerrar_conta(f.get("numero_conta", "")))

    def cadastrar_chave_pix(self):
        return self._servico(
            lambda b, f: b.cadastrar_chave_pix(
                f.get("numero_conta", ""), f.get("tipo_chave", ""), f.get("chave", "")
            )
        )

    def cobrar_tarifa_mensal(self):
        return self._servico(lambda b, f: b.cobrar_tarifa_mensal())

    def aplicar_rendimentos(self):
        return self._servico(lambda b, f: b.aplicar_rendimentos())

    def resgatar_poupanca(self):
        return self._servico(lambda b, f: b.resgatar_poupanca(f.get("numero_conta", "")))

    def pagina_extremos_saldos(self):
        banco = self._banco()
        return pagina_extremos(bool(banco.contas), banco.extremos_saldos())

    def sair(self):
        if not self._salvou:
            self.banco.salvar()
            self._salvou = True

        self._encerrando = True

        return pagina_encerramento()

    def executar(self, **kwargs):
        try:
            self.flask.run(**kwargs)
        finally:
            if not self._salvou:
                self.banco.salvar()
                self._salvou = True

aplicacao = BancoMisterApp()
app = aplicacao.flask

if __name__ == "__main__":
    aplicacao.executar(debug=False)
