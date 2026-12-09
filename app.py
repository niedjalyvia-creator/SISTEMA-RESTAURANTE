"""
Camada de Apresentação / Controlador Web (Flask).
Estritamente separada das regras de negócio e das consultas MongoDB,
que ficam encapsuladas nas classes de domínio (domain/modelos.py).
"""
from flask import Flask, render_template, request, redirect, url_for, flash
from domain.modelos import (
    GestaoRefeitorio,
    Usuario,
    AlunoBolsista,
    AlunoNaoBolsista,
    Nutricionista,
)
from domain.excecoes import ErroRefeitorio

app = Flask(__name__)
app.secret_key = "sabor_campus_hackathon_secret"


@app.route("/")
def index():
    """Redireciona para a área do estudante por padrão."""
    return redirect(url_for("area_estudante"))


@app.route("/estudante")
def area_estudante():
    """Renderiza o Portal do Estudante com a pista visual rumo à ficha."""
    refeitorio = GestaoRefeitorio()
    dados = refeitorio.obter_painel_completo()
    return render_template("estudante.html", **dados)


@app.route("/nutricionista")
def area_nutricionista():
    """Renderiza o Painel Administrativo da Nutricionista."""
    refeitorio = GestaoRefeitorio()
    dados = refeitorio.obter_painel_completo()
    return render_template("nutricionista.html", **dados)


@app.route("/acao/estudante", methods=["POST"])
def acao_estudante():
    """
    Executa polimorficamente a ação diária do estudante (Bolsista ou Não Bolsista).
    """
    refeitorio = GestaoRefeitorio()
    matricula = request.form.get("matricula")

    try:
        usuario = Usuario.buscar_por_matricula(matricula)
        if not usuario:
            flash("Estudante não encontrado no banco de dados.", "erro")
            return redirect(url_for("area_estudante"))

        mensagem = usuario.executar_acao_diaria(refeitorio)
        flash(mensagem, "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro inesperado: {str(e)}", "erro")

    return redirect(url_for("area_estudante"))


@app.route("/acao/cadastrar_aluno", methods=["POST"])
def cadastrar_aluno():
    """Cadastra um novo estudante (Bolsista ou Não Bolsista) no MongoDB via POO."""
    refeitorio = GestaoRefeitorio()
    matricula = request.form.get("matricula")
    nome = request.form.get("nome")
    tipo = request.form.get("tipo")
    bloqueado = request.form.get("bloqueado") == "on"

    try:
        if tipo == "bolsista":
            aluno = AlunoBolsista(matricula=matricula, nome=nome)
        else:
            aluno = AlunoNaoBolsista(
                matricula=matricula,
                nome=nome,
                bloqueado=bloqueado,
            )
        aluno.salvar()
        refeitorio.registrar_log(f"Novo cadastro: {aluno.nome} ({aluno.perfil}).")
        flash(f"Estudante {aluno.nome} cadastrado com sucesso!", "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(request.referrer or url_for("area_estudante"))


@app.route("/acao/nutri/vagas", methods=["POST"])
def nutri_definir_vagas():
    """Permite à nutricionista configurar as vagas extras do dia."""
    refeitorio = GestaoRefeitorio()
    vagas_extras = request.form.get("vagas_extras", 0)

    try:
        nutri = Usuario.buscar_por_matricula("NUTRI01")
        if not isinstance(nutri, Nutricionista):
            nutri = Nutricionista("NUTRI01", "Dra. Helena Vasconcelos")
        mensagem = nutri.executar_acao_diaria(refeitorio, vagas_extras=vagas_extras)
        flash(mensagem, "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_nutricionista"))


@app.route("/acao/nutri/promover", methods=["POST"])
def nutri_promover():
    """Permite à nutricionista aprovar/trocar solicitações da lista de espera."""
    refeitorio = GestaoRefeitorio()
    id_espera = request.form.get("id_espera")
    id_recusar = request.form.get("id_recusar") or None

    try:
        nutri = Usuario.buscar_por_matricula("NUTRI01")
        mensagem = nutri.promover_da_espera(
            refeitorio=refeitorio,
            id_espera=id_espera,
            id_recusar=id_recusar,
        )
        flash(mensagem, "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_nutricionista"))


@app.route("/acao/nutri/bloqueio", methods=["POST"])
def nutri_alternar_bloqueio():
    """Alterna o status de bloqueio de um estudante não bolsista."""
    refeitorio = GestaoRefeitorio()
    matricula = request.form.get("matricula")

    try:
        aluno = Usuario.buscar_por_matricula(matricula)
        if isinstance(aluno, AlunoNaoBolsista):
            aluno.bloqueado = not aluno.bloqueado
            aluno.salvar()
            estado = "bloqueado" if aluno.bloqueado else "desbloqueado"
            refeitorio.registrar_log(f"Nutricionista alterou status de {aluno.nome} para {estado}.")
            flash(f"Estudante {aluno.nome} foi {estado}.", "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_nutricionista"))


@app.route("/sistema/hora", methods=["POST"])
def alterar_hora():
    """Controlador de horário simulado para demonstrar facilmente a regra das 10h."""
    refeitorio = GestaoRefeitorio()
    nova_hora = int(request.form.get("hora_simulada", 10))
    try:
        refeitorio.alterar_hora_sistema(nova_hora)
        flash(f"Relógio do refeitório alterado para {nova_hora:02d}:00!", "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(request.referrer or url_for("area_estudante"))


@app.route("/sistema/reset", methods=["POST"])
def resetar_sistema():
    """Reinicia os dados do dia para nova simulação."""
    refeitorio = GestaoRefeitorio()
    refeitorio.resetar_dia()
    flash("Ciclo do dia reiniciado para 09:00!", "sucesso")
    return redirect(request.referrer or url_for("area_estudante"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
