import math
from datetime import datetime
from abc import ABC, abstractmethod
from transacao import Transacao


def validar_valor_operacao(valor):
    """Valida o valor informado para operações bancárias."""
    try:
        valor = float(
            str(valor).strip().replace(",", ".")
        )
    except (TypeError, ValueError):
        raise ValueError(
            "Valor inválido! Digite apenas números."
        )

    if not math.isfinite(valor) or valor <= 0:
        raise ValueError(
            "O valor deve ser finito e maior que zero."
        )

    if round(valor, 2) != valor:
        raise ValueError(
            "Informe um valor com no máximo duas casas decimais."
        )

    return valor


def proximo_mes(mes):
    """Recebe 'AAAA-MM' e retorna o mês seguinte no mesmo formato."""
    ano, m = map(int, mes.split("-"))
    return f"{ano + m // 12}-{m % 12 + 1:02d}"


class Conta(ABC):

    @property
    @abstractmethod
    def tipo(self):
        """Retorna o tipo da conta."""
        pass

    def __init__(self, numero, agencia, saldo=0.0):
        self._numero = str(numero).strip()
        self._agencia = agencia
        self._saldo = float(saldo)
        self._transacoes = []
        self._ultimoProcessamento = datetime.now().strftime("%Y-%m")

        if not all((
            self.numero,
            self.agencia
        )):
            raise ValueError("Preencha todos os campos da conta.")

    @property
    def numero(self):
        return self._numero

    @property
    def agencia(self):
        return self._agencia

    def getSaldo(self):
        return self._saldo

    @classmethod
    def criar(cls, tipo, numero, agencia):
        if tipo == "ContaPoupanca":
            return ContaPoupanca(
                numero, agencia, taxaRendimento=ContaPoupanca.TAXA_RENDIMENTO_PADRAO
            )

        elif tipo == "ContaCorrente":
            return ContaCorrente(
                numero, agencia, tarifaMensal=ContaCorrente.TARIFA_MENSAL_PADRAO
            )

        else:
            raise ValueError("Tipo de conta inválido!")

    @classmethod
    def from_dict(cls, dados, agencia):
        """Converte os dados do dicionário em objetos """
        tipo = dados["tipo"]

        if tipo == "ContaCorrente":
            conta = ContaCorrente(
                dados["numero"],
                agencia,
                dados["saldo"],
                dados["limiteChequeEspecial"],
                dados["tarifaMensal"],
                dados["chavesPix"]
            )

        elif tipo == "ContaPoupanca":
            conta = ContaPoupanca(
                dados["numero"],
                agencia,
                dados["saldo"],
                dados["taxaRendimento"]
            )

        else:
            raise ValueError("Tipo de conta inválido.")

        conta._transacoes = [
            Transacao.from_dict(transacao)
            for transacao in dados.get("transacoes", [])
        ]
        conta._ultimoProcessamento = dados.get(
            "ultimoProcessamento", conta._ultimoProcessamento
        )

        # Aplica tarifa ou rendimento dos meses pendentes ao carregar
        try:
            conta.processarMensalidades()
        except ValueError:
            pass  # sem saldo para a tarifa: o mês continua pendente

        return conta

    def to_dict(self):
        """Converte os dados da conta em um dicionário."""
        return {
            "numero": self._numero,
            "saldo": self._saldo,
            "agencia": self._agencia.numero,
            "tipo": self.__class__.__name__,
            "transacoes": [
                transacao.to_dict()
                for transacao in self._transacoes
            ],
            "ultimoProcessamento": self._ultimoProcessamento
        }

    # ---------- Busca e listagem ----------

    @staticmethod
    def buscar_por_numero(lista_contas, numero):
        """Busca uma conta pelo número."""
        numero = str(numero).strip()

        for conta in lista_contas:
            if conta.numero == numero:
                return conta

        return None

    @staticmethod
    def listar(lista_contas, filtro=None):
        """Lista as contas, permitindo aplicar filtros."""
        if filtro is None:
            return lista_contas

        return [
            conta for conta in lista_contas
            if filtro(conta)
        ]

    def validar_destino(self, destino):
        if self.numero == destino.numero:
            raise ValueError(
                "A conta de origem e a de destino devem ser diferentes."
            )

    # ---------- Operações bancárias ----------

    @abstractmethod
    def sacar(self, valor):
        """Realiza um saque na conta a depender do tipo """
        pass

    def depositar(self, valor):
        """Realiza um depósito na conta."""
        valor = validar_valor_operacao(valor)

        self._saldo = self._saldo + valor

        self.registrarTransacao("deposito", valor)

        return f"Depósito de R$ {valor:.2f} realizado com sucesso!"

    def transferir(self, destino, valor):
        """Transfere um valor para outra conta."""

        self.validar_destino(destino)
        valor = validar_valor_operacao(valor)

        if valor > self._saldo:
            raise ValueError("Saldo insuficiente.")

        self._saldo -= valor
        destino._saldo += valor

        self.registrarTransacao("transferencia_enviada", valor)
        destino.registrarTransacao("transferencia_recebida", valor)

        return "Transferência realizada com sucesso!"

    def registrarTransacao(self, tipo, valor):
        """Registra uma operação no histórico da conta."""

        transacao = Transacao(tipo, valor)

        self._transacoes.append(transacao)

    def emitirExtrato(self):
        """Retorna o histórico de operações"""
        return self._transacoes.copy()

    # ---------- Processamento mensal ----------

    @abstractmethod
    def _aplicarMensalidade(self):
        """Aplica a tarifa ou o rendimento de um mês."""
        pass

    def processarMensalidades(self):
        """Aplica todos os meses pendentes, sem repetir os já processados."""
        mes_atual = datetime.now().strftime("%Y-%m")

        while self._ultimoProcessamento < mes_atual:
            self._aplicarMensalidade()
            self._ultimoProcessamento = proximo_mes(self._ultimoProcessamento)

    @staticmethod
    def processar_todas(lista_contas):
        """Processa todas as contas e retorna as que falharam."""
        falhas = []

        for conta in lista_contas:
            try:
                conta.processarMensalidades()
            except ValueError as erro:
                falhas.append((conta.numero, str(erro)))

        return falhas

    # ---------- Cálculos e indicadores ----------

    @staticmethod
    def somar_saldos(lista_contas):
        """Soma os saldos de todas as contas."""
        return sum(
            conta.getSaldo()
            for conta in lista_contas
        )

    @staticmethod
    def encontrar_menor_maior_saldo(lista_contas):
        """Retorna o menor e o maior saldo das contas."""
        saldos = [
            conta.getSaldo()
            for conta in lista_contas
        ]

        return {
            "menor_saldo": min(saldos, default=0.0),
            "maior_saldo": max(saldos, default=0.0)
        }

    @staticmethod
    def calcular_indicadores_saldos(lista_contas):
        """Calcula os indicadores para o dashboard."""
        saldos = [
            conta.getSaldo()
            for conta in lista_contas
        ]

        total = Conta.somar_saldos(lista_contas)

        return {
            "saldo_total": total,
            "maior_saldo": max(saldos, default=0.0),
            "saldo_medio": total / len(saldos) if saldos else 0.0
        }

    def __str__(self):
        return (
            f"Conta: {self.numero} | "
            f"Agência: {self.agencia.numero} | "
            f"Tipo: {self.tipo} | "
            f"Saldo: R$ {self.getSaldo():.2f}"
        )


class ContaCorrente(Conta):

    TARIFA_MENSAL_PADRAO = 15.0  # valor das contas novas

    def __init__(self, numero, agencia, saldo=0.0, limiteChequeEspecial=0.0, tarifaMensal=0.0, chavesPix=None):
        super().__init__(numero, agencia, saldo)

        self._limiteChequeEspecial = float(limiteChequeEspecial)
        self._tarifaMensal = float(tarifaMensal)
        self._chavesPix = list(chavesPix) if chavesPix is not None else []

    @property
    def limiteChequeEspecial(self):
        return self._limiteChequeEspecial

    @property
    def tarifaMensal(self):
        return self._tarifaMensal

    @property
    def chavesPix(self):
        return self._chavesPix.copy()

    @property
    def tipo(self):
        return "corrente"

    def to_dict(self):
        """Converte os dados da conta corrente em um dicionário."""

        dados = super().to_dict()

        dados["limiteChequeEspecial"] = self._limiteChequeEspecial
        dados["tarifaMensal"] = self._tarifaMensal
        dados["chavesPix"] = self._chavesPix.copy()

        return dados

    def sacar(self, valor):
        """Implementação do saque levando em consideração o cheque especial"""
        valor = validar_valor_operacao(valor)
        # Primeiro é verificado se o valor em saldo e o limite especial permitem que o saque seja realizado
        if valor > self._saldo + self._limiteChequeEspecial:
            raise ValueError("Saldo e limite do cheque especial insuficientes.")

        self._saldo -= valor

        self.registrarTransacao("saque", valor)

        return True

    def cobrarTarifaMensal(self):
        """Descontar o valor da tarifa mensal diretamente do saldo da conta"""
        # Primeiro é verificado se o valor em saldo e o limite especial permitem que o desconto da tarifa seja realizado
        if self._tarifaMensal > self._saldo + self._limiteChequeEspecial:
            raise ValueError("Saldo e limite do cheque especial insuficientes.")

        self._saldo -= self._tarifaMensal

        self.registrarTransacao("tarifa_mensal", self._tarifaMensal)

        return True

    def _aplicarMensalidade(self):
        if self._tarifaMensal > 0:
            self.cobrarTarifaMensal()

    def cadastrarChavePix(self, chave):
        chave = str(chave).strip()

        if not chave:
            raise ValueError("Informe uma chave válida")

        if chave in self._chavesPix:
            raise ValueError("Chave Pix já cadastrada")

        self._chavesPix.append(chave)

        return True


class ContaPoupanca(Conta):

    TAXA_RENDIMENTO_PADRAO = 0.005  # 0,5% ao mês, nas contas novas

    def __init__(self, numero, agencia, saldo=0.0, taxaRendimento=0.0):
        super().__init__(numero, agencia, saldo)

        self._taxaRendimento = float(taxaRendimento)

    def to_dict(self):
        """Converte os dados da conta poupança em um dicionário."""

        dados = super().to_dict()

        dados["taxaRendimento"] = self._taxaRendimento

        return dados

    @property
    def tipo(self):
        return "poupança"

    @property
    def taxaRendimento(self):
        return self._taxaRendimento

    def sacar(self, valor):
        """Implementação do saque dentro da conta poupança"""

        valor = validar_valor_operacao(valor)

        if valor > self._saldo:
            raise ValueError("Saldo insuficiente!")

        self._saldo -= valor

        self.registrarTransacao("saque", valor)

        return True

    def aplicarRendimento(self):
        """Aplica o rendimento ao saldo da poupança."""

        rendimento = round(self._saldo * self.taxaRendimento, 2)

        self._saldo = round(self._saldo + rendimento, 2)

        self.registrarTransacao("rendimento", rendimento)

        return rendimento

    def _aplicarMensalidade(self):
        if self._saldo > 0:
            self.aplicarRendimento()

    def consultarProjecaoRendimento(self, meses):
        """Projeta o valor do rendimento para um numero determinado de meses"""
        if meses < 0:
            raise ValueError("A quantidade de meses não pode ser negativa")

        saldo_projetato = self._saldo * (1 + self._taxaRendimento) ** meses

        return saldo_projetato

    def resgateTotal(self):
        """Faz o resgate de todo o valor presente na poupança"""

        valorResgatado = self._saldo

        if valorResgatado <= 0:
            raise ValueError("Não há saldo disponivel")

        self._saldo = 0.0

        self.registrarTransacao("resgate total", valorResgatado)

        return valorResgatado
