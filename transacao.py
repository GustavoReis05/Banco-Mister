from datetime import datetime

class Transacao:
    def __init__(self, tipo, valor, data=None):
        self.tipo = tipo
        self.valor = float(valor)
        self.data = data or datetime.now().isoformat()

    def to_dict(self):
        return {
            "tipo": self.tipo,
            "valor": self.valor,
            "data": self.data
        }

    @classmethod
    def from_dict(cls, dados):
        return cls(
            dados["tipo"],
            dados["valor"],
            dados["data"]
        )
