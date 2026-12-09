import plotly.express as px
import pandas as pd


class Cliente:
    """ Classe que represnta os clientes do banco.
        Armazena os dados pessoais, permite excluir e atualizar e permite gerenciar as contas possuidas pelo cliente
    """ 
    def __init__(self, nome, cpf, telefone, email):

        self._nome = str(nome).strip()
        self._cpf = self.formatar_cpf(cpf)
        self._telefone = str(telefone).strip()
        self._email = str(email).strip()
        self._contas = []


        if not all((
            self._nome,
            self._cpf,
            self._telefone,
            self._email
        )):
            raise ValueError("Preencha todos os campos do cliente.")

        if not self.validar_cpf(cpf):
            raise ValueError("CPF inválido.")


    # Propriedades da classe cliente
    # 

    @property
    def nome(self):
        return self._nome

    @property
    def cpf(self):
        return self._cpf

    @property
    def telefone(self):
        return self._telefone

    @property
    def email(self):
        return self._email
    

    # Converte os dados do objeto para dicionário 
    def to_dict(self):
        return {
            "nome": self._nome,
            "cpf": self._cpf,
            "telefone": self._telefone,
            "email": self._email,
            # Converte os objetos conta do cliente para um dicionário e adiciona em uma nova lista
            "contas": [
                conta.to_dict()
                for conta in self._contas
            ]
        }


    # Converte os dados do dicionário para objetos
    @classmethod
    def from_dict(cls, dados):
        return cls(
            dados["nome"],
            dados["cpf"],
            dados["telefone"],
            dados["email"]
        )

    # Retorna as contas associadas ao cliente
    def getContas(self):
        return self._contas.copy()



    def dados_graficos_pizza(self):
        """Coleta os dados para os graficos de pizza"""
        dados = []

        for conta in self.getContas():
            dados.append({
                "conta": f"{conta.numero} - {conta.tipo}",
                "saldo": conta.getSaldo()
            })

        return dados

    def grafico_pizza(self):
        """Gera o grafico utilizando os dados coletados anteriormente"""
        dados = self.dados_graficos_pizza()

        dados = [
            conta for conta in dados
            if conta["saldo"] > 0
        ]

        if not dados:
            raise ValueError(
                "O cliente não possui saldo positivo para gerar o gráfico."
            )

        fig = px.pie(
            dados,
            names="conta",
            values="saldo",
            title=f"Distribuição do Patrimônio - {self.nome}",
            hole=0.3
        )

        return fig

    def dados_grafico_barras(self):
        movimentacoes = {}

        for conta in self.getContas():
            for transacao in conta.emitirExtrato():
                mes = transacao.data[:7]
                tipo = transacao.tipo.lower()

                if mes not in movimentacoes:
                    movimentacoes[mes] = {
                        "mes": mes,
                        "entradas": 0.0,
                        "saidas": 0.0
                    }

                
                if tipo in (
                    "deposito",
                    "pix_recebido",
                    "rendimento",
                    "transferencia_recebida"
                ):
                    movimentacoes[mes]["entradas"] += transacao.valor

                elif tipo in (
                    "saque",
                    "pix_enviado",
                    "pagamento",
                    "transferencia_enviada",
                    "tarifa_mensal",
                    "resgate total"
                ):
                    movimentacoes[mes]["saidas"] += transacao.valor


        return [
            movimentacoes[mes]
            for mes in sorted(movimentacoes)
        ]


    def grafico_barras(self):
        dados = self.dados_grafico_barras()

        if not dados:
            raise ValueError(
                "O cliente não possui movimentações para gerar o gráfico."
            )

        df = pd.DataFrame(dados)

        df = df.melt(
            id_vars="mes",
            value_vars=["entradas", "saidas"],
            var_name="tipo",
            value_name="valor"
        )

        fig = px.bar(
            df,
            x="mes",
            y="valor",
            color="tipo",
            barmode="group",
            title=f"Movimentações Mensais - {self.nome}",
            labels={
                "mes": "Mês",
                "valor": "Valor (R$)",
                "tipo": "Movimentação"
            }
        )

        return fig

    
    def dados_grafico_linhas(self):
        movimentacoes = []
        saldo_atual = 0.0

        entradas = (
            "DEPOSITO",
            "PIX_RECEBIDO",
            "RENDIMENTO",
            "TRANSFERENCIA_RECEBIDA"
        )

        saidas = (
            "SAQUE",
            "PIX_ENVIADO",
            "PAGAMENTO",
            "TARIFA_MENSAL",
            "TRANSFERENCIA_ENVIADA",
            "RESGATE TOTAL"
        )

        for conta in self.getContas():
            saldo_atual += conta.getSaldo()

            for transacao in conta.emitirExtrato():
                tipo = transacao.tipo.upper()

                if tipo in entradas:
                    variacao = transacao.valor
                elif tipo in saidas:
                    variacao = -transacao.valor
                else:
                    continue

                movimentacoes.append({
                    "data": transacao.data,
                    "tipo": tipo,
                    "valor": transacao.valor,
                    "variacao": variacao
                })

        movimentacoes.sort(key=lambda item: item["data"])

        saldo_inicial = saldo_atual - sum(
            item["variacao"] for item in movimentacoes
        )

        saldo = saldo_inicial

        for item in movimentacoes:
            saldo += item["variacao"]
            item["saldo"] = round(saldo, 2)

        return movimentacoes



    def grafico_linhas(self):
        dados = self.dados_grafico_linhas()

        if not dados:
            raise ValueError(
                "O cliente não possui movimentações para gerar o gráfico."
            )

        fig = px.line(
            dados,
            x="data",
            y="saldo",
            markers=True,
            title=f"Evolução do Saldo - {self.nome}",
            labels={
                "data": "Data",
                "saldo": "Saldo (R$)"
            },
            hover_data=["tipo", "valor"]
        )

        return fig




    @classmethod
    def criar(cls, nome, cpf, telefone, email):
        return cls(nome, cpf, telefone, email)

    """ Associa uma nova conta à lista de contas do cliente"""
    def adicionarConta(self, conta):
        self._contas.append(conta)



    
    def removerConta(self, numeroConta):
        """Remove uma conta da lista de contas do cliente."""
        numeroConta = str(numeroConta).strip()

        for conta in self._contas:
            if conta.numero == numeroConta:
                self._contas.remove(conta)
                return True

        return False



    def atualizarCadastro(self, nome = None, telefone = None, email = None):
        """ Atualiza os dados cadastrados do cliente. 
            Defines os dados como none, se o usuário informar um desses dados, o dado anterior é substituido pelo novo dado"""
        if nome is not None:
            self._nome = nome

        if telefone is not None:
            self._telefone = telefone

        if email is not None:
            self._email = email

    
    def corresponde_exato(self, termo):
        """Verifica se o termo pesquisado (nome ou cpf), é exatamente igual a algum termo já cadastrado"""
        termo = str(termo).strip().lower()

        cpf_informado = self.somente_digitos(termo)
        cpf_cliente = self.somente_digitos(self.cpf)

        if cpf_informado == cpf_cliente:
            return True

        if termo == self.nome.lower():
            return True

        return False


    def corresponde_parcial(self, termo):
        """Verifica se o termo pesquisado (nome), esta contido em algum dos nomes cadastrados"""
        termo = str(termo).strip().lower()

        if not termo:
            return False

        if termo in self.nome.lower():
            return True

        return False
    

    
    @staticmethod
    def somente_digitos(texto):
        """Remove tudo que não for número."""
        return "".join(filter(str.isdigit, str(texto)))

    @staticmethod
    def formatar_cpf(cpf):
        """Formata o CPF."""
        n = Cliente.somente_digitos(cpf)

        if len(n) != 11:
            return str(cpf).strip()

        return f"{n[:3]}.{n[3:6]}.{n[6:9]}-{n[9:]}"

    @staticmethod
    def digito_verificador(numeros, posicao):
        """Calcula os dígitos verificadores do CPF."""
        pesos = range(posicao + 1, 1, -1)

        soma = sum(
            int(n) * peso
            for n, peso in zip(numeros[:posicao], pesos)
        )

        return (soma * 10 % 11) % 10

    @staticmethod
    def validar_cpf(cpf):
        """Verifica se o CPF é válido."""

        cpf = str(cpf).strip()

        if not all(ch in set("0123456789.-") for ch in cpf):
            return False

        numeros = Cliente.somente_digitos(cpf)

        if len(numeros) != 11 or numeros == numeros[0] * 11:
            return False

        return all(
            Cliente.digito_verificador(numeros, p) == int(numeros[p])
            for p in (9, 10)
        )


    @staticmethod
    def listar(lista_clientes, filtro=None):
        """Lista os clientes, permitindo aplicar filtros."""

        if filtro is None:
            return lista_clientes

        return [
            cliente for cliente in lista_clientes
            if filtro(cliente)
        ]


    """Representação do cliente"""
    def __str__(self):
        return (
            f"Nome: {self.nome} | "
            f"CPF: {self.cpf} | "
            f"Telefone: {self.telefone}"
            f"Email: {self.email}"
        )