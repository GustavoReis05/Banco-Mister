import math
import unicodedata
from abc import ABC, abstractmethod


def normalizar(texto):
    texto = unicodedata.normalize(
        "NFD",
        str(texto).strip().lower()
    )

    return "".join(
        c for c in texto
        if unicodedata.category(c) != "Mn"
    )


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


class Conta(ABC):

    TIPOS_CONTA = {
        "1": "poupança",
        "2": "corrente",
    }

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
        if tipo == "ContaPoupança":
            return ContaPoupanca(numero, agencia)
        
        elif tipo == "ContaCorrente":
            return ContaCorrente(numero, agencia)

        else:
            raise ValueError("Tipo de conta inválido!")

        
    @classmethod
    def from_dict(cls, dados):
        tipo_normalizado = normalizar(dados.get("tipo", ""))
        saldo = dados.get("saldo_conta", 0.0)

        if tipo_normalizado == "poupanca":
            return ContaPoupanca(
                dados["numero_conta"],
                dados["cpf"],
                dados["agencia_cod"],
                saldo
            )
        elif tipo_normalizado == "corrente":
            return ContaCorrente(
                dados["numero_conta"],
                dados["cpf"],
                dados["agencia_cod"],
                saldo
            )
        else:
            raise ValueError("Tipo de conta inválido no banco de dados.")

    def to_dict(self):
        return {
            "numero_conta": self.numero_conta,
            "cpf": self.cpf,
            "agencia_cod": self.agencia_cod,
            "saldo_conta": self.saldo_conta,
            "tipo": self.tipo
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

    @staticmethod
    def validar_saldo_finito(saldo, mensagem):
        if not math.isfinite(saldo):
            raise ValueError(mensagem)

        return saldo

    def validar_destino(self, destino):
        if self.numero_conta == destino.numero_conta:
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

        return f"Depósito de R$ {valor:.2f} realizado com sucesso!"
    

    def transferir(self, destino, valor):
        """Transfere um valor para outra conta."""

        self.validar_destino(destino)
        valor = validar_valor_operacao(valor)

        if valor > self._saldo:
            raise ValueError("Saldo insuficiente.")

        self._saldo -= valor
        destino._saldo += valor

        return "Transferência realizada com sucesso!"
    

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
            f"Conta: {self.numero_conta} | "
            f"CPF: {self.cpf} | "
            f"Agência: {self.agencia_cod} | "
            f"Tipo: {self.tipo} | "
            f"Saldo: R$ {self.saldo_conta:.2f}"
        )


class ContaCorrente(Conta):

    def __init__(self, numero, agencia, saldo=0.0, limiteChequeEspecial=0.0, tarifaMensal=0.0, chavesPix = None):
        super().__init__(numero, agencia, saldo)

        self._limiteChqueEspecial = float(limiteChequeEspecial)
        self._tarifaMensal = float(tarifaMensal)
        self._chavesPix = chavesPix if chavesPix is not None else []
        

    @property
    def limiteChequeEspecial(self):
        return self._limiteChqueEspecial

    @property
    def tarifaMensal(self):
        return self._tarifaMensal

    @property
    def chavesPix(self):
        return self._chavesPix.copy()
    
    @property
    def tipo(self):
        return "corrente"


class ContaPoupanca(Conta):

    TAXA_ANUAL = 0.1375

    def __init__(self, numero_conta, cpf, agencia_cod, saldo_conta=0.0):
        super().__init__(numero_conta, cpf, agencia_cod, saldo_conta)

    @property
    def tipo(self):
        return "poupança"

    def aplicar_rendimento(self):
        self.saldo_conta = round(self.saldo_conta * (1 + self.TAXA_ANUAL), 2)