"""
Script utilitário para povoar o MongoDB Atlas ('sabor_campus_db')
utilizando exclusivamente as classes de domínio (POO).
Execute com: python3 popular_banco.py
"""
from datetime import datetime, timedelta
from database.conexao import ConexaoMongo
from domain.modelos import (
    AlunoBolsista,
    AlunoNaoBolsista,
    Nutricionista,
    SolicitacaoAlmoco,
    GestaoRefeitorio,
)


def povoar_dados():
    db = ConexaoMongo.obter_banco()

    # Limpa dados anteriores para evitar duplicação na demonstração
    db["usuarios"].delete_many({})
    db["solicitacoes"].delete_many({})
    db["configuracao_dia"].delete_many({})

    # Inicializa configuração padrão e cardápio da semana
    refeitorio = GestaoRefeitorio()

    # 1. Cadastrando Administradora (Nutricionista)
    nutri = Nutricionista(
        matricula="admin",
        nome="Dra. Helena Vasconcelos",
        senha="admin123",
        crn="CRN-6 4821",
    )
    nutri.salvar()

    # 2. Cadastrando Estudantes Bolsistas (alguns já liberaram vaga antes das 10h)
    bolsistas = [
        AlunoBolsista("2026101", "Lucas Almeida", "1234", ausencia_informada=False),
        AlunoBolsista("2026102", "Mariana Costa", "1234", ausencia_informada=True),
        AlunoBolsista("2026103", "Pedro Henrique", "1234", ausencia_informada=True),
        AlunoBolsista("2026104", "Fernanda Lima", "1234", ausencia_informada=False),
        AlunoBolsista("2026105", "Gabriel Santos", "1234", ausencia_informada=False),
    ]
    for b in bolsistas:
        b.salvar()

    # 3. Cadastrando Estudantes Não Bolsistas (elegíveis e bloqueados)
    nao_bolsistas = [
        AlunoNaoBolsista("2026201", "Camila Rocha", "1234", bloqueado=False),
        AlunoNaoBolsista("2026202", "Rafael Souza", "1234", bloqueado=False),
        AlunoNaoBolsista("2026203", "Beatriz Mendes", "1234", bloqueado=False),
        AlunoNaoBolsista("2026204", "João Vitor", "1234", bloqueado=True),
        AlunoNaoBolsista("2026205", "Larissa Oliveira", "1234", bloqueado=False),
        AlunoNaoBolsista("2026206", "Thiago Nogueira", "1234", bloqueado=False),
        AlunoNaoBolsista("2026207", "Amanda Ferreira", "1234", bloqueado=False),
        AlunoNaoBolsista("2026208", "Mateus Carvalho", "1234", bloqueado=True),
    ]
    for nb in nao_bolsistas:
        nb.salvar()

    # 4. Configurando o turno das 10h com 2 vagas extras da nutri + 2 liberadas por bolsistas = 4 vagas imediatas
    refeitorio.alterar_hora_sistema(10)
    refeitorio.definir_vagas_extras(2)

    agora = datetime.now()

    # 5. Criando solicitações (4 aprovados nas vagas imediatas + 3 na lista de espera)
    solicitacoes = [
        SolicitacaoAlmoco(
            matricula="2026201",
            nome_aluno="Camila Rocha",
            status="aprovado",
            timestamp=agora - timedelta(minutes=10),
        ),
        SolicitacaoAlmoco(
            matricula="2026202",
            nome_aluno="Rafael Souza",
            status="aprovado",
            timestamp=agora - timedelta(minutes=9),
        ),
        SolicitacaoAlmoco(
            matricula="2026203",
            nome_aluno="Beatriz Mendes",
            status="aprovado",
            timestamp=agora - timedelta(minutes=8),
        ),
        SolicitacaoAlmoco(
            matricula="2026205",
            nome_aluno="Larissa Oliveira",
            status="aprovado",
            timestamp=agora - timedelta(minutes=7),
        ),
        SolicitacaoAlmoco(
            matricula="2026206",
            nome_aluno="Thiago Nogueira",
            status="espera",
            timestamp=agora - timedelta(minutes=5),
        ),
        SolicitacaoAlmoco(
            matricula="2026207",
            nome_aluno="Amanda Ferreira",
            status="espera",
            timestamp=agora - timedelta(minutes=3),
        ),
    ]
    for s in solicitacoes:
        s.salvar()

    refeitorio.registrar_log("Banco de dados povoado com sucesso via classes POO!")
    print("✅ MongoDB Atlas povoado com sucesso!")
    print("   - Admin: matricula 'admin' | senha 'admin123'")
    print("   - Bolsistas: 2026101 a 2026105 | senha '1234'")
    print("   - Não Bolsistas: 2026201 a 2026208 | senha '1234'")


if __name__ == "__main__":
    povoar_dados()