"""
Camada de Domínio (POO) com persistência integrada ao MongoDB.
Contém:
- Classe Abstrata (ABC e @abstractmethod)
- Superclasse Usuario e Subclasses AlunoBolsista, AlunoNaoBolsista e Nutricionista
- Encapsulamento com atributos protegidos/privados, @property e setters
- Geração de relatório PDF oficial encapsulada na classe Nutricionista/GestaoRefeitorio
- Operações e consultas MongoDB diretamente dentro das classes (sem estado em memória)
"""
from abc import ABC, abstractmethod
from datetime import datetime, date
from bson import ObjectId
from fpdf import FPDF
from database.conexao import ConexaoMongo
from domain.excecoes import (
    AutenticacaoError,
    HorarioInvalidoError,
    AlunoBloqueadoError,
    SolicitacaoDuplicadaError,
    ValidacaoDadosError,
)


class EntidadePersistente(ABC):
    """
    Classe abstrata base para entidades que se comunicam com o MongoDB.
    """

    def __init__(self):
        self._db = ConexaoMongo.obter_banco()

    @abstractmethod
    def salvar(self):
        """Persiste o estado atual do objeto no MongoDB."""
        pass

    @abstractmethod
    def to_dict(self) -> dict:
        """Serializa os atributos do objeto para documento BSON/JSON."""
        pass


class Usuario(EntidadePersistente, ABC):
    """
    Superclasse abstrata que representa qualquer usuário autenticado no sistema do IFPB.
    """

    def __init__(self, matricula: str, nome: str, senha: str, perfil: str):
        super().__init__()
        self._matricula = ""
        self._nome = ""
        self._senha = ""
        self._perfil = perfil

        self.matricula = matricula
        self.nome = nome
        self.senha = senha

    @property
    def matricula(self) -> str:
        return self._matricula

    @matricula.setter
    def matricula(self, valor: str):
        if not valor or not str(valor).strip():
            raise ValidacaoDadosError("A matrícula não pode ser vazia.")
        self._matricula = str(valor).strip()

    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str):
        if not valor or len(valor.strip()) < 2:
            raise ValidacaoDadosError("O nome deve ter pelo menos 2 caracteres.")
        self._nome = valor.strip()

    @property
    def senha(self) -> str:
        return self._senha

    @senha.setter
    def senha(self, valor: str):
        if not valor or len(str(valor).strip()) < 3:
            raise ValidacaoDadosError("A senha deve ter pelo menos 3 caracteres.")
        self._senha = str(valor).strip()

    @property
    def perfil(self) -> str:
        return self._perfil

    @property
    def is_admin(self) -> bool:
        return self._perfil == "nutricionista"

    @abstractmethod
    def executar_acao_diaria(self, refeitorio: "GestaoRefeitorio", **kwargs) -> str:
        """
        Método polimórfico: cada subclasse executa sua regra específica no sistema.
        """
        pass

    def salvar(self):
        """Salva ou atualiza o usuário na coleção 'usuarios' do MongoDB."""
        colecao = self._db["usuarios"]
        colecao.update_one(
            {"matricula": self._matricula},
            {"$set": self.to_dict()},
            upsert=True,
        )

    def to_dict(self) -> dict:
        return {
            "matricula": self._matricula,
            "nome": self._nome,
            "senha": self._senha,
            "perfil": self._perfil,
        }

    @classmethod
    def autenticar(cls, matricula: str, senha: str) -> "Usuario":
        """
        Verifica credenciais no MongoDB e retorna a instância polimórfica correspondente.
        """
        usuario = cls.buscar_por_matricula(matricula)
        if not usuario or usuario.senha != str(senha).strip():
            raise AutenticacaoError("Matrícula ou senha inválidos. Tente novamente.")
        return usuario

    @classmethod
    def buscar_por_matricula(cls, matricula: str):
        """
        Consulta o MongoDB e reconstrói a subclasse correta (Polimorfismo na leitura).
        """
        db = ConexaoMongo.obter_banco()
        doc = db["usuarios"].find_one({"matricula": str(matricula).strip()})
        if not doc:
            return None

        perfil = doc.get("perfil")
        senha = doc.get("senha", "1234")
        if perfil == "bolsista":
            return AlunoBolsista(
                matricula=doc["matricula"],
                nome=doc["nome"],
                senha=senha,
                ausencia_informada=doc.get("ausencia_informada", False),
            )
        elif perfil == "nao_bolsista":
            return AlunoNaoBolsista(
                matricula=doc["matricula"],
                nome=doc["nome"],
                senha=senha,
                bloqueado=doc.get("bloqueado", False),
            )
        elif perfil == "nutricionista":
            return Nutricionista(
                matricula=doc["matricula"],
                nome=doc["nome"],
                senha=senha,
                crn=doc.get("crn", "CRN-0000"),
            )
        return None


class AlunoBolsista(Usuario):
    """
    Subclasse para discentes bolsistas com refeição garantida.
    Pode cancelar a refeição (informar ausência) antes das 10h para liberar vaga.
    """

    def __init__(
        self,
        matricula: str,
        nome: str,
        senha: str = "1234",
        ausencia_informada: bool = False,
    ):
        super().__init__(matricula, nome, senha, perfil="bolsista")
        self._ausencia_informada = bool(ausencia_informada)

    @property
    def ausencia_informada(self) -> bool:
        return self._ausencia_informada

    @ausencia_informada.setter
    def ausencia_informada(self, valor: bool):
        self._ausencia_informada = bool(valor)

    def executar_acao_diaria(self, refeitorio: "GestaoRefeitorio", **kwargs) -> str:
        """
        Regra de Negócio: Bolsista cancela sua refeição (avisa ausência) apenas ANTES das 10h.
        """
        hora_atual = refeitorio.obter_hora_sistema()
        if hora_atual >= 10:
            raise HorarioInvalidoError(
                f"Prazo encerrado! O cancelamento da refeição só é permitido antes das 10h (Horário atual: {hora_atual:02d}h)."
            )

        if self._ausencia_informada:
            raise SolicitacaoDuplicadaError(
                "Você já cancelou sua refeição de hoje. Sua vaga já foi disponibilizada!"
            )

        self.ausencia_informada = True
        self.salvar()
        return f"Refeição cancelada com sucesso, {self.nome}! Sua vaga foi liberada para outro discente."

    def to_dict(self) -> dict:
        dados = super().to_dict()
        dados["ausencia_informada"] = self._ausencia_informada
        return dados


class AlunoNaoBolsista(Usuario):
    """
    Subclasse para discentes não bolsistas que solicitam refeição a partir das 10h
    informando a data desejada da refeição.
    """

    def __init__(
        self,
        matricula: str,
        nome: str,
        senha: str = "1234",
        bloqueado: bool = False,
    ):
        super().__init__(matricula, nome, senha, perfil="nao_bolsista")
        self._bloqueado = bool(bloqueado)

    @property
    def bloqueado(self) -> bool:
        return self._bloqueado

    @bloqueado.setter
    def bloqueado(self, valor: bool):
        self._bloqueado = bool(valor)

    def executar_acao_diaria(self, refeitorio: "GestaoRefeitorio", **kwargs) -> str:
        """
        Regra de Negócio:
        - Só abre a partir das 10h.
        - Aluno bloqueado não pode solicitar.
        - Exige a data da refeição desejada.
        - Não pode solicitar duas vezes para a mesma data.
        """
        hora_atual = refeitorio.obter_hora_sistema()
        if hora_atual < 10:
            raise HorarioInvalidoError(
                f"As solicitações abrem às 10h em ponto! (Horário atual do sistema: {hora_atual:02d}h)."
            )

        if self._bloqueado:
            raise AlunoBloqueadoError(
                f"Acesso negado: sua matrícula ({self.matricula}) possui bloqueio ativo no refeitório."
            )

        data_refeicao = str(kwargs.get("data_refeicao", "")).strip()
        if not data_refeicao:
            raise ValidacaoDadosError("Informe a data desejada para a refeição.")

        colecao_pedidos = self._db["solicitacoes"]
        existente = colecao_pedidos.find_one(
            {
                "matricula": self.matricula,
                "data_refeicao": data_refeicao,
                "status": {"$in": ["aprovado", "espera"]},
            }
        )
        if existente:
            raise SolicitacaoDuplicadaError(
                f"Você já possui uma solicitação ativa para a data {data_refeicao}."
            )

        vagas_totais = refeitorio.calcular_vagas_disponiveis()
        aprovados_atuais = colecao_pedidos.count_documents({"status": "aprovado"})

        status_inicial = "aprovado" if aprovados_atuais < vagas_totais else "espera"

        nova_solicitacao = SolicitacaoAlmoco(
            matricula=self.matricula,
            nome_aluno=self.nome,
            data_refeicao=data_refeicao,
            status=status_inicial,
        )
        nova_solicitacao.salvar()

        if status_inicial == "aprovado":
            return f"Parabéns, {self.nome}! Você garantiu uma Ficha de Almoço para {data_refeicao}."
        else:
            return f"Solicitação registrada para {data_refeicao}, {self.nome}! Como as vagas imediatas acabaram, você entrou na Lista de Espera."

    def to_dict(self) -> dict:
        dados = super().to_dict()
        dados["bloqueado"] = self._bloqueado
        return dados


class Nutricionista(Usuario):
    """
    Subclasse administradora (admin / servidor) com autonomia para abrir vagas extras,
    gerir a fila de espera, bloquear discentes, cadastrar novos funcionários e gerar PDF.
    """

    def __init__(
        self,
        matricula: str,
        nome: str,
        senha: str = "admin123",
        crn: str = "CRN-0000",
    ):
        super().__init__(matricula, nome, senha, perfil="nutricionista")
        self._crn = crn

    @property
    def crn(self) -> str:
        return self._crn

    def executar_acao_diaria(self, refeitorio: "GestaoRefeitorio", **kwargs) -> str:
        """
        Define a quantidade adicional de vagas extras informadas pela nutrição.
        """
        vagas_extras = int(kwargs.get("vagas_extras", 0))
        if vagas_extras < 0:
            raise ValidacaoDadosError("A quantidade de vagas extras não pode ser negativa.")

        refeitorio.definir_vagas_extras(vagas_extras)
        return f"Vagas extras atualizadas para {vagas_extras} refeições adicionais!"

    def promover_da_espera(
        self,
        refeitorio: "GestaoRefeitorio",
        id_espera: str,
        id_recusar: str = None,
    ) -> str:
        """
        Autonomia da Nutrição para promover estudante da lista de espera.
        """
        colecao = self._db["solicitacoes"]
        aluno_espera = colecao.find_one({"_id": ObjectId(id_espera), "status": "espera"})
        if not aluno_espera:
            raise ValidacaoDadosError("Discente da lista de espera não encontrado.")

        if id_recusar:
            aluno_vaga = colecao.find_one(
                {"_id": ObjectId(id_recusar), "status": "aprovado"}
            )
            if not aluno_vaga:
                raise ValidacaoDadosError("Solicitação aprovada selecionada para troca não encontrada.")

            colecao.update_one(
                {"_id": ObjectId(id_recusar)},
                {
                    "$set": {
                        "status": "recusado",
                        "observacao_nutri": f"Substituído por {self.nome}",
                    }
                },
            )
            colecao.update_one(
                {"_id": ObjectId(id_espera)},
                {
                    "$set": {
                        "status": "aprovado",
                        "promovido_por_prioridade": True,
                        "observacao_nutri": f"Promovido por {self.nome}",
                    }
                },
            )
            return (
                f"Troca realizada! {aluno_espera['nome_aluno']} foi promovido(a) para Ficha Garantida "
                f"no lugar de {aluno_vaga['nome_aluno']}."
            )

        vagas_totais = refeitorio.calcular_vagas_disponiveis()
        aprovados_atuais = colecao.count_documents({"status": "aprovado"})
        if aprovados_atuais >= vagas_totais:
            raise ValidacaoDadosError(
                "Todas as vagas já estão ocupadas! Selecione um discente com ficha para substituir ou aumente as vagas extras."
            )

        colecao.update_one(
            {"_id": ObjectId(id_espera)},
            {
                "$set": {
                    "status": "aprovado",
                    "promovido_por_prioridade": True,
                    "observacao_nutri": f"Aprovado diretamente por {self.nome}",
                }
            },
        )
        return f"{aluno_espera['nome_aluno']} foi aprovado(a) diretamente da Lista de Espera!"

    def gerar_pdf_lista_refeicoes(self, refeitorio: "GestaoRefeitorio") -> bytes:
        """
        Gera automaticamente o PDF oficial da lista de beneficiários do almoço (IFPB)
        consultando diretamente o MongoDB.
        """
        painel = refeitorio.obter_painel_completo()
        bolsistas_ativos = [
            b for b in painel["bolsistas"] if not b.get("ausencia_informada", False)
        ]
        aprovados_nao_bolsistas = painel["aprovados"]

        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)

        # Cabeçalho Institucional
        pdf.set_fill_color(25, 81, 40)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(
            0,
            12,
            "INSTITUTO FEDERAL DA PARAIBA (IFPB) - REFEITORIO ESTUDANTIL",
            ln=True,
            align="C",
            fill=True,
        )

        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "", 10)
        data_emissao = datetime.now().strftime("%d/%m/%Y as %H:%M")
        pdf.ln(4)
        pdf.cell(0, 6, f"Lista Oficial de Distribuicao de Almocos | Emitido em: {data_emissao}", ln=True)
        pdf.cell(0, 6, f"Responsavel Tecnico: {self.nome} ({self.crn})", ln=True)
        pdf.cell(
            0,
            6,
            f"Resumo de Vagas: {painel['vagas_bolsistas']} liberadas por bolsistas + {painel['vagas_extras']} extras = {painel['vagas_totais']} fichas",
            ln=True,
        )
        pdf.ln(6)

        # Seção 1: Bolsistas Confirmados
        pdf.set_fill_color(234, 246, 236)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, f"1. DISCENTES BOLSISTAS CONFIRMADOS ({len(bolsistas_ativos)})", ln=True, fill=True)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(40, 7, "Matricula", border=1)
        pdf.cell(105, 7, "Nome do Discente", border=1)
        pdf.cell(45, 7, "Assinatura / Check-in", border=1, ln=True)

        pdf.set_font("Helvetica", "", 9)
        for b in bolsistas_ativos:
            pdf.cell(40, 7, str(b["matricula"]), border=1)
            pdf.cell(105, 7, str(b["nome"]).encode("latin-1", "replace").decode("latin-1"), border=1)
            pdf.cell(45, 7, "[   ] Entregue", border=1, ln=True)

        pdf.ln(6)

        # Seção 2: Não Bolsistas Aprovados
        pdf.set_fill_color(234, 246, 236)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(
            0,
            8,
            f"2. DISCENTES NAO BOLSISTAS APROVADOS ({len(aprovados_nao_bolsistas)})",
            ln=True,
            fill=True,
        )
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(35, 7, "Matricula", border=1)
        pdf.cell(85, 7, "Nome do Discente", border=1)
        pdf.cell(35, 7, "Data Refeicao", border=1)
        pdf.cell(35, 7, "Assinatura", border=1, ln=True)

        pdf.set_font("Helvetica", "", 9)
        if aprovados_nao_bolsistas:
            for ap in aprovados_nao_bolsistas:
                data_ref = ap.get("data_refeicao", date.today().strftime("%Y-%m-%d"))
                pdf.cell(35, 7, str(ap["matricula"]), border=1)
                pdf.cell(85, 7, str(ap["nome_aluno"]).encode("latin-1", "replace").decode("latin-1"), border=1)
                pdf.cell(35, 7, str(data_ref), border=1)
                pdf.cell(35, 7, "[   ] Entregue", border=1, ln=True)
        else:
            pdf.cell(190, 7, "Nenhum discente nao bolsista aprovado ate o momento.", border=1, ln=True)

        return bytes(pdf.output())

    def to_dict(self) -> dict:
        dados = super().to_dict()
        dados["crn"] = self._crn
        return dados


class SolicitacaoAlmoco(EntidadePersistente):
    """
    Representa o pedido de almoço de um discente não bolsista no MongoDB,
    incluindo a data desejada para a refeição.
    """

    def __init__(
        self,
        matricula: str,
        nome_aluno: str,
        data_refeicao: str = "",
        status: str = "espera",
        promovido_por_prioridade: bool = False,
        observacao_nutri: str = "",
        timestamp: datetime = None,
        doc_id=None,
    ):
        super().__init__()
        self._id = doc_id
        self._matricula = matricula
        self._nome_aluno = nome_aluno
        self._data_refeicao = data_refeicao or date.today().strftime("%Y-%m-%d")
        self._status = status
        self._promovido_por_prioridade = promovido_por_prioridade
        self._observacao_nutri = observacao_nutri
        self._timestamp = timestamp or datetime.now()

    def salvar(self):
        colecao = self._db["solicitacoes"]
        if self._id:
            colecao.update_one({"_id": ObjectId(self._id)}, {"$set": self.to_dict()})
        else:
            res = colecao.insert_one(self.to_dict())
            self._id = res.inserted_id

    def to_dict(self) -> dict:
        return {
            "matricula": self._matricula,
            "nome_aluno": self._nome_aluno,
            "data_refeicao": self._data_refeicao,
            "status": self._status,
            "promovido_por_prioridade": self._promovido_por_prioridade,
            "observacao_nutri": self._observacao_nutri,
            "timestamp": self._timestamp,
        }


class GestaoRefeitorio:
    """
    Classe agregadora que coordena o estado diário do refeitório diretamente no MongoDB.
    """

    def __init__(self):
        self._db = ConexaoMongo.obter_banco()
        self._inicializar_configuracao_padrao()

    def _inicializar_configuracao_padrao(self):
        config = self._db["configuracao_dia"].find_one({"_id": "hoje"})
        if not config:
            self._db["configuracao_dia"].insert_one(
                {
                    "_id": "hoje",
                    "hora_simulada": 10,
                    "vagas_extras_nutri": 2,
                    "refeicoes_semana": [
                        {
                            "dia": "Segunda-feira",
                            "prato": "Frango Grelhado ao Molho de Ervas",
                            "acompanhamentos": "Arroz integral, feijão carioca, salada tropical e suco de acerola",
                            "sobremesa": "Melancia",
                        },
                        {
                            "dia": "Terça-feira",
                            "prato": "Carne de Panela com Legumes",
                            "acompanhamentos": "Arroz branco, feijão preto, farofa de cenoura e suco de caju",
                            "sobremesa": "Doce de banana",
                        },
                        {
                            "dia": "Quarta-feira (Hoje)",
                            "prato": "Filé de Peixe Assado / Opção Vegetariana: Grão-de-bico",
                            "acompanhamentos": "Arroz com brócolis, feijão macassar, vinagrete e suco de goiaba",
                            "sobremesa": "Laranja",
                        },
                        {
                            "dia": "Quinta-feira",
                            "prato": "Strogonoff de Carne",
                            "acompanhamentos": "Arroz branco, batata palha assada, salada verde e suco de maracujá",
                            "sobremesa": "Gelatina",
                        },
                        {
                            "dia": "Sexta-feira",
                            "prato": "Feijoada Leve do Campus",
                            "acompanhamentos": "Arroz branco, couve refogada, laranja e suco de limão",
                            "sobremesa": "Cocada",
                        },
                    ],
                }
            )

        if self._db["usuarios"].count_documents({}) == 0:
            usuarios_demo = [
                AlunoBolsista("2026101", "Lucas Almeida", "1234", False),
                AlunoBolsista("2026102", "Mariana Costa", "1234", False),
                AlunoNaoBolsista("2026201", "Camila Rocha", "1234", False),
                AlunoNaoBolsista("2026202", "Rafael Souza", "1234", False),
                AlunoNaoBolsista("2026203", "Beatriz Lima", "1234", False),
                AlunoNaoBolsista("2026204", "João Vitor", "1234", True),
                Nutricionista("admin", "Dra. Helena Vasconcelos", "admin123", "CRN-6 4821"),
            ]
            for u in usuarios_demo:
                u.salvar()

    def obter_hora_sistema(self) -> int:
        config = self._db["configuracao_dia"].find_one({"_id": "hoje"})
        return int(config.get("hora_simulada", 10))

    def alterar_hora_sistema(self, nova_hora: int):
        if nova_hora < 0 or nova_hora > 23:
            raise ValidacaoDadosError("Hora inválida. Informe um valor entre 0 e 23.")
        self._db["configuracao_dia"].update_one(
            {"_id": "hoje"}, {"$set": {"hora_simulada": int(nova_hora)}}
        )

    def definir_vagas_extras(self, quantidade: int):
        self._db["configuracao_dia"].update_one(
            {"_id": "hoje"}, {"$set": {"vagas_extras_nutri": int(quantidade)}}
        )

    def obter_vagas_extras(self) -> int:
        config = self._db["configuracao_dia"].find_one({"_id": "hoje"})
        return int(config.get("vagas_extras_nutri", 0))

    def contar_vagas_liberadas_bolsistas(self) -> int:
        return self._db["usuarios"].count_documents(
            {"perfil": "bolsista", "ausencia_informada": True}
        )

    def calcular_vagas_disponiveis(self) -> int:
        return self.contar_vagas_liberadas_bolsistas() + self.obter_vagas_extras()

    def obter_dados_aluno(self, matricula: str) -> dict:
        painel = self.obter_painel_completo()
        usuario = Usuario.buscar_por_matricula(matricula)
        solicitacao_aluno = self._db["solicitacoes"].find_one(
            {"matricula": matricula}, sort=[("timestamp", -1)]
        )

        posicao_espera = None
        if solicitacao_aluno and solicitacao_aluno.get("status") == "espera":
            for idx, item in enumerate(painel["espera"], start=1):
                if item["matricula"] == matricula:
                    posicao_espera = idx
                    break

        painel["usuario_logado"] = usuario
        painel["solicitacao_aluno"] = solicitacao_aluno
        painel["posicao_espera"] = posicao_espera
        painel["data_hoje"] = date.today().strftime("%Y-%m-%d")
        return painel

    def obter_painel_completo(self) -> dict:
        config = self._db["configuracao_dia"].find_one({"_id": "hoje"})
        bolsistas = list(self._db["usuarios"].find({"perfil": "bolsista"}))
        nao_bolsistas = list(self._db["usuarios"].find({"perfil": "nao_bolsista"}))
        servidores = list(self._db["usuarios"].find({"perfil": "nutricionista"}))

        aprovados = list(
            self._db["solicitacoes"].find({"status": "aprovado"}).sort("timestamp", 1)
        )
        espera = list(
            self._db["solicitacoes"].find({"status": "espera"}).sort("timestamp", 1)
        )
        recusados = list(
            self._db["solicitacoes"].find({"status": "recusado"}).sort("timestamp", -1)
        )

        for lista in (aprovados, espera, recusados):
            for item in lista:
                item["id_str"] = str(item["_id"])

        vagas_bolsistas = self.contar_vagas_liberadas_bolsistas()
        vagas_extras = self.obter_vagas_extras()
        vagas_totais = vagas_bolsistas + vagas_extras

        return {
            "hora_simulada": config.get("hora_simulada", 10),
            "vagas_bolsistas": vagas_bolsistas,
            "vagas_extras": vagas_extras,
            "vagas_totais": vagas_totais,
            "vagas_restantes": max(0, vagas_totais - len(aprovados)),
            "refeicoes_semana": config.get("refeicoes_semana", []),
            "bolsistas": bolsistas,
            "nao_bolsistas": nao_bolsistas,
            "servidores": servidores,
            "aprovados": aprovados,
            "espera": espera,
            "recusados": recusados,
        }

    def resetar_dia(self):
        self._db["usuarios"].update_many(
            {"perfil": "bolsista"}, {"$set": {"ausencia_informada": False}}
        )
        self._db["solicitacoes"].delete_many({})
        self._db["configuracao_dia"].update_one(
            {"_id": "hoje"},
            {"$set": {"hora_simulada": 9, "vagas_extras_nutri": 1}},
        )
