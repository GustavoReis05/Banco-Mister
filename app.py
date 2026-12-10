from pathlib import Path
from flask import Flask, flash, redirect, request, url_for, render_template
from banco import Banco, RepositorioJSON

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
        self._registrar_rotas()

    # Páginas do banco

    def _cadastrar(self, acao, mensagem_sucesso, **campos):
        """Fluxo comum dos três cadastros."""
        banco = self.banco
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
            mensagem = acao(self.banco, request.form)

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
            ("/servicos/resgate-poupanca", "resgatar_poupanca", self.resgatar_poupanca, ["POST"]),
            ("/min_max_saldo", "pagina_extremos_saldos", self.pagina_extremos_saldos, ["GET"]),
            ("/relatorios", "pagina_relatorios", self.pagina_relatorios, ["GET"]),
            ("/sair", "sair", self.sair, ["POST"]),
        ]
        for caminho, endpoint, view, metodos in rotas:
            self.flask.add_url_rule(caminho, endpoint, view, methods=metodos)

    # --------------------------------------------------------------- rotas
    def inicio(self):
        return render_template(
            "index.html",
            numero_agencias=len(self.banco.agencias),
            numero_clientes=len(self.banco.clientes),
            numero_contas=len(self.banco.contas),
            indicadores=self.banco.indicadores_saldos()
        )


    def pagina_cadastro(self):
        return render_template("cadastro.html")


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

        agencias = [
            agencia.to_dict()
            for agencia in self.banco.agencias
        ]

        return render_template(
            "lista.html",
            agencias=agencias
        )

    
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

        return render_template(
            "busca.html",
            tipo=tipo,
            termo=termo,
            resultado=resultado,
            mensagem=mensagem
        )
    

    def pagina_operacoes(self):
        if request.method == "POST":
            banco = self.banco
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

        return render_template("operacoes.html")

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

        return render_template(
            "extrato.html",
            numero_conta=numero_conta,
            conta=conta,
            titular=titular,
            mensagem=mensagem
        )

    def pagina_servicos(self):
        numero_conta = request.args.get("numero_conta", "").strip()
        meses = request.args.get("meses", "").strip()
        projecao, mensagem = None, None

        if "numero_conta" in request.args:
            try:
                projecao = self.banco.projetar_rendimento(numero_conta, meses)
            except ValueError as erro:
                mensagem = str(erro)

        return render_template(
            "servicos.html",
            numero_conta= numero_conta,
            meses = meses,
            projecao= projecao,
            mensagem= mensagem
        )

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

    def resgatar_poupanca(self):
        return self._servico(lambda b, f: b.resgatar_poupanca(f.get("numero_conta", "")))

    def pagina_extremos_saldos(self):
        return render_template(
            "min_max_saldo.html",
            extremos = self.banco.extremos_saldos(),
        )


    def pagina_relatorios(self):
        cpf = request.args.get("cpf", "").strip()

        graficos = []
        mensagem = None

        if cpf:
            cliente = self.banco.procurar_cliente(cpf)

            if cliente is None:
                mensagem = "Cliente não encontrado."

            else:
                tipos_graficos = [
                    (
                        "Distribuição do Patrimônio",
                        cliente.grafico_pizza
                    ),
                    (
                        "Movimentações Mensais",
                        cliente.grafico_barras
                    ),
                    (
                        "Evolução do Saldo",
                        cliente.grafico_linhas
                    )
                ]

                plotly_carregado = False

                for titulo, funcao in tipos_graficos:
                    try:
                        fig = funcao()

                        grafico_html = fig.to_html(
                            full_html=False,
                            include_plotlyjs=not plotly_carregado
                        )

                        plotly_carregado = True

                        graficos.append({
                            "titulo": titulo,
                            "html": grafico_html,
                            "erro": None
                        })

                    except ValueError as erro:
                        graficos.append({
                            "titulo": titulo,
                            "html": None,
                            "erro": str(erro)
                        })

        return render_template(
            "relatorios.html",
            cpf=cpf,
            graficos=graficos,
            mensagem=mensagem
        )



    def sair(self):
        self.banco.salvar()

        return render_template("encerramento.html")

    def executar(self, **kwargs):
        try:
            self.flask.run(**kwargs)
        finally:
            self.banco.salvar()


aplicacao = BancoMisterApp()
app = aplicacao.flask

if __name__ == "__main__":
    aplicacao.executar(debug=False)
