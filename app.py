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
    ("pagina_extremos_saldos", "Extremos de Saldo"),
]


def moeda(valor):
    return f"R$ {float(valor):.2f}"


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
            _campo("CPF:", h.input(type="text", name="cpf", placeholder="000.000.000-00", required=True)),
            _campo("Nome Completo:", h.input(type="text", name="nome", required=True)),
            _campo("Data de Nascimento:", h.input(type="date", name="data_nascimento", required=True)),
            _campo("Telefone:", h.input(type="text", name="numero_telefone", required=True)),
            h.button("Cadastrar Cliente", type="submit"),
            action=url_for("receber_cadastro_cliente"), method="POST",
        ),

        h.hr(),

        h.h2("Nova Conta"),
        h.form(
            _campo(
                "Cliente (CPF ou Nome):",
                h.input(type="text", name="termo_busca",
                        placeholder="Digite o CPF ou nome do titular", required=True),
            ),
            _campo("Número da Conta:", h.input(type="text", name="numero_conta", required=True)),
            _campo(
                "Tipo de Conta:",
                h.select(
                    h.option("Conta Corrente", value="corrente"),
                    h.option("Conta Poupança", value="poupança"),
                    name="tipo", required=True,
                ),
            ),
            h.button("Abrir Conta", type="submit"),
            action=url_for("cadastrar_conta"), method="POST",
        ),
    )


def pagina_listagem(clientes, agencias, contas):
    if clientes:
        bloco_clientes = _tabela(
            ["CPF", "Nome", "Data de Nascimento", "Telefone"],
            [[c["cpf"], c["nome"], c["data_nascimento"], c["numero_telefone"]] for c in clientes],
        )
    else:
        bloco_clientes = h.p("Nenhum cliente cadastrado.")

    if contas:
        bloco_contas = _tabela(
            ["Número", "Agência", "CPF do Titular", "Tipo", "Saldo"],
            [
                [c["numero_conta"], c["agencia_cod"], c["cpf"],
                 str(c["tipo"]).capitalize(), moeda(c["saldo_conta"])]
                for c in contas
            ],
        )
    else:
        bloco_contas = h.p("Nenhuma conta cadastrada.")

    return _pagina(
        "Listagem", "lista.css",
        h.h1("Listagem Geral"),
        h.h2("Agência"),
        _tabela(
            ["Código", "Nome", "Cidade/Estado"],
            [[a["codigo_agencia"], a["nome_agencia"], a["cidade_estado"]] for a in agencias],
        ),
        h.h2(f"Clientes ({len(clientes)})"),
        bloco_clientes,
        h.h2(f"Contas ({len(contas)})"),
        bloco_contas,
    )


def _detalhes_resultado(tipo, r):
    if tipo == "cliente":
        return [
            ("CPF:", r.get("cpf")),
            ("Nome:", r.get("nome")),
            ("Data de Nascimento:", r.get("data_nascimento")),
            ("Telefone:", r.get("numero_telefone")),
        ]
    if tipo == "conta":
        return [
            ("Número da Conta:", r.get("numero_conta")),
            ("Agência:", r.get("agencia_cod")),
            ("CPF do Titular:", r.get("cpf")),
            ("Tipo:", str(r.get("tipo", "")).capitalize()),
            ("Saldo:", moeda(r.get("saldo_conta", 0))),
        ]
    return [
        ("Código:", r.get("codigo_agencia")),
        ("Nome:", r.get("nome_agencia")),
        ("Cidade/Estado:", r.get("cidade_estado")),
    ]


def pagina_consulta(tipo, termo, resultado, mensagem):
    opcoes = [
        ("cliente", "Cliente (CPF ou Nome)"),
        ("conta", "Conta (Número)"),
        ("agencia", "Agência (Código)"),
    ]
    return _pagina(
        "Busca", "busca.css",
        h.h1("Consultar Registros"),
        h.form(
            h.label("Buscar por:"),
            h.select([h.option(texto, value=valor, selected=(tipo == valor)) for valor, texto in opcoes],
                     name="tipo"),
            h.input(type="text", name="termo", value=termo,
                    placeholder="Digite o termo de busca", required=True),
            h.button("Pesquisar", type="submit"),
            action=url_for("pagina_busca"), method="GET",
        ),
        h.br(),
        h.p(h.strong(mensagem)) if mensagem else None,
        [h.h3("Resultado Encontrado"), _lista_detalhes(_detalhes_resultado(tipo, resultado))]
        if resultado else None,
    )


def pagina_operacoes_bancarias():
    return _pagina(
        "Operações", "operacoes.css",
        h.h1("Operações Bancárias"),
        _mensagens_flash(),
        h.form(
            _campo(
                "Operação:",
                h.select(
                    h.option("Depositar", value="depositar"),
                    h.option("Sacar", value="sacar"),
                    h.option("Transferir", value="transferir"),
                    name="operacao", required=True,
                ),
            ),
            _campo("Número da Conta (Origem):", h.input(type="text", name="numero_conta", required=True)),
            _campo(
                "Número da Conta de Destino (apenas para Transferência):",
                h.input(type="text", name="numero_destino", placeholder="Opcional para saque/depósito"),
            ),
            _campo(
                "Valor (R$):",
                h.input(type="text", name="valor", placeholder="Ex: 150.00", required=True),
            ),
            h.button("Executar Operação", type="submit"),
            action=url_for("pagina_operacoes"), method="POST",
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


# ===========================================================================
# Aplicação
# ===========================================================================
class BancoMisterApp:
    """Encapsula o Flask, as rotas e o acesso ao Banco."""

    BUSCAS = {
        "cliente": (
            lambda banco, termo: banco.procurar_cliente(termo),
            "Cliente não encontrado ou nome ambíguo. Informe o CPF ou o nome completo.",
        ),
        "agencia": (lambda banco, termo: banco.procurar_agencia(termo), "Agência não encontrada."),
        "conta": (lambda banco, termo: banco.procurar_conta(termo), "Conta não encontrada."),
    }

    OPERACOES = {
        "sacar": lambda banco, f: banco.sacar(f.get("numero_conta", ""), f.get("valor", "")),
        "depositar": lambda banco, f: banco.depositar(f.get("numero_conta", ""), f.get("valor", "")),
        "transferir": lambda banco, f: banco.transferir(
            f.get("numero_conta", ""), f.get("numero_destino", ""), f.get("valor", "")
        ),
    }

    def __init__(self, arquivo_dados=None):
        self.flask = Flask(__name__)
        self.flask.secret_key = "banco-mister"

        self.repositorio = RepositorioJSON(
            arquivo_dados or Path(__file__).parent / "banco_dados.json"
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

    def _registrar_rotas(self):
        rotas = [
            ("/", "inicio", self.inicio, ["GET"]),
            ("/cadastro", "pagina_cadastro", self.pagina_cadastro, ["GET"]),
            ("/cadastrar-cliente", "receber_cadastro_cliente", self.cadastrar_cliente, ["POST"]),
            ("/cadastrar-conta", "cadastrar_conta", self.cadastrar_conta, ["POST"]),
            ("/lista", "pagina_lista", self.pagina_lista, ["GET"]),
            ("/busca", "pagina_busca", self.pagina_busca, ["GET"]),
            ("/operacoes", "pagina_operacoes", self.pagina_operacoes, ["GET", "POST"]),
            ("/min_max_saldo", "pagina_extremos_saldos", self.pagina_extremos_saldos, ["GET"]),
            ("/sair", "sair", self.sair, ["POST"]),
        ]
        for caminho, endpoint, view, metodos in rotas:
            self.flask.add_url_rule(caminho, endpoint, view, methods=metodos)

    # --------------------------------------------------------------- rotas
    def inicio(self):
        banco = self._banco()
        return pagina_inicio(
            numero_agencias=1,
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
            cpf="cpf", nome="nome",
            data_nascimento="data_nascimento", numero_telefone="numero_telefone",
        )

    def cadastrar_conta(self):
        return self._cadastrar(
            lambda b: b.cadastrar_conta,
            "Conta cadastrada com sucesso!",
            termo_busca="termo_busca",
            numero_conta="numero_conta",
            tipo="tipo",
        )

    def pagina_lista(self):
        banco = self._banco()
        return pagina_listagem(
            clientes=[c.to_dict() for c in banco.clientes],
            agencias=[banco.agencia.to_dict()],
            contas=[c.to_dict() for c in banco.contas],
        )

    def pagina_busca(self):
        tipo = request.args.get("tipo", "cliente")
        termo = request.args.get("termo", "").strip()
        resultado, mensagem = None, None

        if tipo not in self.BUSCAS:
            tipo = "cliente"
            mensagem = "Selecione um tipo de busca válido."
        elif "termo" in request.args:
            if not termo:
                mensagem = "Informe um termo para realizar a busca."
            else:
                buscar, mensagem_nao_encontrado = self.BUSCAS[tipo]
                encontrado = buscar(self._banco(), termo)
                if encontrado is None:
                    mensagem = mensagem_nao_encontrado
                else:
                    resultado = encontrado.to_dict()

        return pagina_consulta(tipo, termo, resultado, mensagem)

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
