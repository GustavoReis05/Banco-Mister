from cliente import Cliente


class Agencia:

    def __init__(self, numero, nome, endereco):
        self._numero = str(numero).strip()
        self._nome = str(nome).strip()
        self._endereco = str(endereco).strip()
        self._clientes = []

        if not all((
            self._numero,
            self._nome,
            self._endereco
        )):
            raise ValueError("Dados da agência inválidos.")

    # Propriedades 

    @property
    def numero(self):
        return self._numero

    @property
    def nome(self):
        return self._nome

    @property
    def endereco(self):
        return self._endereco

    # Metodo de cadastro do cliente 

    def adicionarCliente(self, cliente):
        if not isinstance(cliente, Cliente):
            raise TypeError("Informe um objeto Cliente.")

        if any(
            c.cpf == cliente.cpf
            for c in self._clientes
        ):
            raise ValueError(
                "Cliente já cadastrado nesta agência."
            )

        self._clientes.append(cliente)

    def getClientes(self):
        return self._clientes.copy()

    # Manupuação do JSON

    # Converte os dados de um objeto para dicionário 
    def to_dict(self):
        return {
            "numero": self._numero,
            "nome": self._nome,
            "endereco": self._endereco,
            "clientes": [
                cliente.to_dict()
                for cliente in self._clientes
            ]
        }

    # Recria os objetos a partir dos dados de um dicionário 
    @classmethod
    def from_dict(cls, dados):
        return cls(
            dados["numero"],
            dados["nome"],
            dados["endereco"]
        )

    # Representação do objeto

    def __str__(self):
        return (
            f"Número: {self._numero} | "
            f"Nome: {self._nome} | "
            f"Endereço: {self._endereco} | "
            f"Clientes: {len(self._clientes)}"
        )

