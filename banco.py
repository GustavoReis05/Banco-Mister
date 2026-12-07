"""Camada de serviço: guarda as coleções, aplica regras e persiste em JSON."""
import json
import re
import uuid
from pathlib import Path
from agencia import Agencia
from cliente import Cliente
from conta import Conta, ContaCorrente, ContaPoupanca, validar_valor_operacao
 
 
class RepositorioJSON:
    """Responsável apenas por ler e gravar o arquivo."""
 
    def __init__(self, caminho):
        self.caminho = Path(caminho)
 
    def carregar(self):
        if not self.caminho.exists():
            raise FileNotFoundError("Arquivo de dados do banco não encontrado.")

        with self.caminho.open("r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)

        if not isinstance(dados, list):
            raise ValueError("O banco de dados deve conter uma lista de agências.")

        return dados
 
    def salvar(self, dados):
        with self.caminho.open("w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, indent=4, ensure_ascii=False)
 
 
class Banco:
    LIMITE_CHAVES_PIX = 5
    MAXIMO_MESES_PROJECAO = 1200

    def __init__(self, repositorio):
        self._repositorio = repositorio
        dados = repositorio.carregar()

        self.agencias = []
        self.clientes = []
        self.contas = []

        for dados_agencia in dados:
            agencia = Agencia.from_dict(dados_agencia)
            self.agencias.append(agencia)

            for dados_cliente in dados_agencia["clientes"]:
                cliente = Cliente.from_dict(dados_cliente)

                agencia.adicionarCliente(cliente)
                self.clientes.append(cliente)

                for dados_conta in dados_cliente["contas"]:
                    conta = Conta.from_dict(dados_conta, agencia)

                    cliente.adicionarConta(conta)
                    self.contas.append(conta)


    def salvar(self):
        """Salva todas as agências, clientes e contas no JSON."""

        dados = [agencia.to_dict() for agencia in self.agencias]

        self._repositorio.salvar(dados)


    def cliente_existe(self, cpf):
        """Verifica se um cliente já existe"""

        if not cpf:
            return None

        for cliente in self.clientes:
            if Cliente.somente_digitos(cliente.cpf) == cpf:
                return True
            
        return False


    def procurar_cliente(self, cpf):
        """Verifica se um cliente já existe nos cadastros atraves do cpf e retorna o cliente"""

        cpf = Cliente.somente_digitos(cpf)

        for cliente in self.clientes:
            if Cliente.somente_digitos(cliente.cpf) == cpf:
                return cliente

        return None


    def procurar_clientes(self, termo):
        """Procura os clientes atraves do nome e retorna uma lista de clientes e contas desse cliente encontrados"""
        termo = str(termo).strip().lower()

        if not termo:
            return []

        encontrados = []

        for cliente in self.clientes:
            if termo in cliente.nome.lower():

                contas = []

                for conta in cliente.getContas():
                    contas.append({
                        "numero": conta.numero,
                        "tipo": conta.tipo,
                        "saldo": conta.getSaldo()
                    })

                encontrados.append({
                    "nome": cliente.nome,
                    "cpf": cliente.cpf,
                    "contas": contas
                })

        return encontrados

    
 
    def procurar_agencia(self, numero):
        """Busca uma agência pelo seu número."""

        numero = str(numero).strip()

        for agencia in self.agencias:
            if agencia.numero == numero:
                return agencia

        return None 


    
    def procurar_conta(self, numero):
        """Busca uma conta pelo número."""

        numero = str(numero).strip()

        for conta in self.contas:
            if conta.numero == numero:
                return conta

        return None

    
 
    def _conta_para(self, numero):
        conta = self.procurar_conta(numero)

        if conta is None:
            raise ValueError("Conta não encontrada!")

        return conta
 
    
    
    
    # CADASTROS


    def cadastrar_cliente(self, nome, cpf, telefone, email, numero_agencia):
        """cadastro de cliente e o associa a uma agencia"""

        agencia = self.procurar_agencia(numero_agencia)

        if agencia is None:
            raise ValueError("Agencia não encontrada")

        novo = Cliente.criar(nome, cpf, telefone, email)

        if any(Cliente.somente_digitos(c.cpf) == Cliente.somente_digitos(novo.cpf) 
               for c in self.clientes
            ):
                raise ValueError("Já existe um cliente cadastrado com esse CPF")    

        agencia.adicionarCliente(novo)
        self.clientes.append(novo)

        return novo

    
    def cadastrar_conta(self, termo_busca, numero_conta, tipo, numero_agencia):
        """Cadastra uma conta e a associa ao cliente e à agência."""

        cliente = self.procurar_cliente(termo_busca)

        if cliente is None:
            raise ValueError("Cliente não encontrado.")

        agencia = self.procurar_agencia(numero_agencia)

        if agencia is None:
            raise ValueError("Agência não encontrada.")

        if cliente not in agencia.getClientes():
            raise ValueError("Cliente não pertence a esta agência.")

        if self.procurar_conta(numero_conta) is not None:
            raise ValueError("Já existe uma conta com esse número.")

        nova = Conta.criar(tipo, numero_conta, agencia)

        cliente.adicionarConta(nova)
        self.contas.append(nova)

        return nova
 
    
    # OPERAÇÕES


    def sacar(self, numero_conta, valor):
        conta = self._conta_para(numero_conta)
        valor = validar_valor_operacao(valor)
        conta.sacar(valor)
        return f"Saque de R$ {valor:.2f} realizado com sucesso!"
 
    def depositar(self, numero_conta, valor):
        conta = self._conta_para(numero_conta)
        valor = validar_valor_operacao(valor)
        conta.depositar(valor)
        return f"Depósito de R$ {valor:.2f} realizado com sucesso!"

 
    def transferir(self, numero_origem, numero_destino, valor):
        origem = self._conta_para(numero_origem)
        destino = self.procurar_conta(numero_destino)

        if destino is None:
            raise ValueError("Conta de destino não encontrada!")

        origem.validar_destino(destino)
        valor = validar_valor_operacao(valor)
        origem.transferir(destino, valor)

        return "Transferência realizada com sucesso!"
 
    # ------------------------------------------------------------- serviços
    def atualizar_cliente(self, termo_busca, nome="", telefone="", email=""):
        """Atualiza nome, telefone e/ou e-mail. Campos em branco são mantidos."""
        cliente = self.procurar_cliente(termo_busca)

        if cliente is None:
            raise ValueError(
                "Cliente não encontrado ou nome ambíguo. Informe o CPF ou o nome completo."
            )

        nome, telefone, email = (str(v).strip() or None for v in (nome, telefone, email))

        if nome is None and telefone is None and email is None:
            raise ValueError("Informe ao menos um dado para atualizar.")

        cliente.atualizarCadastro(nome, telefone, email)

        return "Cadastro atualizado com sucesso!"

    def encerrar_conta(self, numero_conta):
        """Encerra uma conta com saldo zero, removendo-a do cliente e do banco."""
        conta = self._conta_para(numero_conta)

        if round(conta.getSaldo(), 2) != 0:
            raise ValueError(
                "Só é possível encerrar contas com saldo zero. "
                f"Saldo atual: R$ {conta.getSaldo():.2f}."
            )

        for cliente in self.clientes:
            if cliente.removerConta(conta.numero):
                break

        self.contas.remove(conta)

        return f"Conta {conta.numero} encerrada com sucesso!"

    @staticmethod
    def _normalizar_chave_pix(tipo, chave):
        """Valida a chave conforme o tipo e devolve a forma que será guardada."""
        chave = str(chave).strip()

        if tipo == "cpf":
            if not Cliente.validar_cpf(chave):
                raise ValueError("CPF inválido.")
            return Cliente.somente_digitos(chave)

        if tipo == "email":
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", chave):
                raise ValueError("E-mail inválido.")
            return chave.lower()

        if tipo == "telefone":
            digitos = Cliente.somente_digitos(chave)
            if len(digitos) not in (10, 11):
                raise ValueError("Telefone inválido. Informe o DDD e o número.")
            return digitos

        if tipo == "aleatoria":
            return str(uuid.uuid4())

        raise ValueError("Tipo de chave Pix inválido.")

    def cadastrar_chave_pix(self, numero_conta, tipo_chave, chave=""):
        """Cadastra uma chave Pix (única no banco) em uma conta corrente."""
        conta = self._conta_para(numero_conta)

        if not isinstance(conta, ContaCorrente):
            raise ValueError("Chaves Pix só podem ser cadastradas em conta corrente.")

        if len(conta.chavesPix) >= self.LIMITE_CHAVES_PIX:
            raise ValueError(
                f"Limite de {self.LIMITE_CHAVES_PIX} chaves Pix por conta atingido."
            )

        chave = self._normalizar_chave_pix(tipo_chave, chave)

        if any(isinstance(c, ContaCorrente) and chave in c.chavesPix for c in self.contas):
            raise ValueError("Chave Pix já cadastrada.")

        conta.cadastrarChavePix(chave)

        return f"Chave Pix cadastrada com sucesso: {chave}"

    def cobrar_tarifa_mensal(self):
        """Cobra a tarifa mensal de todas as contas correntes que tenham tarifa."""
        cobradas, total, sem_saldo = 0, 0.0, []

        for conta in self.contas:
            if not isinstance(conta, ContaCorrente) or conta.tarifaMensal <= 0:
                continue

            try:
                conta.cobrarTarifaMensal()
            except ValueError:
                sem_saldo.append(conta.numero)
            else:
                cobradas += 1
                total += conta.tarifaMensal

        if not cobradas and not sem_saldo:
            raise ValueError("Nenhuma conta corrente com tarifa mensal para cobrar.")

        mensagem = f"Tarifa mensal cobrada de {cobradas} conta(s): R$ {total:.2f} no total."

        if sem_saldo:
            mensagem += f" Sem saldo nem limite suficientes: {', '.join(sem_saldo)}."

        return mensagem

    def aplicar_rendimentos(self):
        """Aplica o rendimento em todas as poupanças com saldo e taxa."""
        aplicados, total = 0, 0.0

        for conta in self.contas:
            if (
                isinstance(conta, ContaPoupanca)
                and conta.taxaRendimento > 0
                and conta.getSaldo() > 0
            ):
                total += conta.aplicarRendimento()
                aplicados += 1

        if not aplicados:
            raise ValueError("Nenhuma poupança com saldo e taxa de rendimento para aplicar.")

        return (
            f"Rendimento aplicado em {aplicados} poupança(s): "
            f"R$ {total:.2f} creditados no total."
        )

    def projetar_rendimento(self, numero_conta, meses):
        """Projeta o saldo de uma poupança após N meses (não altera a conta)."""
        conta = self._conta_para(numero_conta)

        if not isinstance(conta, ContaPoupanca):
            raise ValueError("A projeção de rendimentos só está disponível para conta poupança.")

        try:
            meses = int(str(meses).strip())
        except ValueError:
            raise ValueError("Informe a quantidade de meses com um número inteiro.")

        if not 0 <= meses <= self.MAXIMO_MESES_PROJECAO:
            raise ValueError(f"Informe de 0 a {self.MAXIMO_MESES_PROJECAO} meses.")

        saldo_projetado = conta.consultarProjecaoRendimento(meses)

        return {
            "numero_conta": conta.numero,
            "meses": meses,
            "taxa": conta.taxaRendimento,
            "saldo_atual": conta.getSaldo(),
            "saldo_projetado": saldo_projetado,
            "rendimento": saldo_projetado - conta.getSaldo(),
        }

    def resgatar_poupanca(self, numero_conta):
        """Resgata todo o saldo de uma conta poupança."""
        conta = self._conta_para(numero_conta)

        if not isinstance(conta, ContaPoupanca):
            raise ValueError("O resgate total só está disponível para conta poupança.")

        valor = conta.resgateTotal()

        return f"Resgate total de R$ {valor:.2f} realizado com sucesso!"

    # ---------------------------------------------------------- indicadores
    def _saldos(self):
        """Retorna uma lista com os saldos de todas as contas."""
        return [conta.getSaldo() for conta in self.contas]
 
    def indicadores_saldos(self):
        """Valores do dashboard: saldo_total, maior_saldo e saldo_medio."""
        saldos = self._saldos()
        total = sum(saldos, 0.0)
        return {
            "saldo_total": total,
            "maior_saldo": max(saldos, default=0.0),
            "saldo_medio": total / len(saldos) if saldos else 0.0,
        }
 
    def extremos_saldos(self):
        """Menor e maior saldo (números, não contas), como no conta.py."""
        saldos = self._saldos()
        return {
            "menor_saldo": min(saldos, default=0.0),
            "maior_saldo": max(saldos, default=0.0),
        }
 
