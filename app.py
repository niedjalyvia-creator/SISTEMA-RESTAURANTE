"""
Camada de Apresentação / Controlador Web (Flask).
Inclui autenticação por perfil:
- Administradora (Nutricionista) -> Painel Administrativo
- Estudante (Bolsista / Não Bolsista) -> Portal do Estudante restrito ao seu perfil
"""
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session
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


def login_obrigatorio(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "matricula" not in session:
            flash("Faça login para acessar o sistema do refeitório.", "erro")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_obrigatorio(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "matricula" not in session:
            return redirect(url_for("login"))
        if session.get("perfil") != "nutricionista":
            flash("Acesso restrito ao perfil Administrativo (Nutricionista).", "erro")
            return redirect(url_for("area_estudante"))
        return f(*args, **kwargs)
    return decorated


@app.route("/")
def index():
    if "matricula" not in session:
        return redirect(url_for("login"))
    if session.get("perfil") == "nutricionista":
        return redirect(url_for("area_nutricionista"))
    return redirect(url_for("area_estudante"))


@app.route("/login", methods=["GET", "POST"])
def login():
    refeitorio = GestaoRefeitorio()

    if request.method == "POST":
        matricula = request.form.get("matricula")
        senha = request.form.get("senha")

        try:
            usuario = Usuario.autenticar(matricula, senha)
            session["matricula"] = usuario.matricula
            session["nome"] = usuario.nome
            session["perfil"] = usuario.perfil

            flash(f"Bem-vindo(a), {usuario.nome}!", "sucesso")
            if usuario.is_admin:
                return redirect(url_for("area_nutricionista"))
            return redirect(url_for("area_estudante"))
        except ErroRefeitorio as e:
            flash(str(e), "erro")

    dados = refeitorio.obter_painel_completo()
    return render_template("login.html", **dados)


@app.route("/logout")
def logout():
    session.clear()
    flash("Você saiu da sua conta com segurança.", "sucesso")
    return redirect(url_for("login"))


@app.route("/estudante")
@login_obrigatorio
def area_estudante():
    if session.get("perfil") == "nutricionista":
        return redirect(url_for("area_nutricionista"))

    refeitorio = GestaoRefeitorio()
    dados = refeitorio.obter_dados_aluno(session["matricula"])
    return render_template("estudante.html", **dados)


@app.route("/nutricionista")
@admin_obrigatorio
def area_nutricionista():
    refeitorio = GestaoRefeitorio()
    dados = refeitorio.obter_painel_completo()
    return render_template("nutricionista.html", **dados)


@app.route("/acao/estudante", methods=["POST"])
@login_obrigatorio
def acao_estudante():
    """
    Executa polimorficamente a ação diária do estudante logado (Bolsista ou Não Bolsista).
    """
    if session.get("perfil") == "nutricionista":
        return redirect(url_for("area_nutricionista"))

    refeitorio = GestaoRefeitorio()
    try:
        usuario = Usuario.buscar_por_matricula(session["matricula"])
        mensagem = usuario.executar_acao_diaria(refeitorio)
        flash(mensagem, "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_estudante"))


@app.route("/acao/nutri/cadastrar_aluno", methods=["POST"])
@admin_obrigatorio
def cadastrar_aluno():
    """Apenas a nutricionista (admin) cadastra novos usuários no MongoDB."""
    refeitorio = GestaoRefeitorio()
    matricula = request.form.get("matricula")
    nome = request.form.get("nome")
    senha = request.form.get("senha", "1234")
    tipo = request.form.get("tipo")

    try:
        if tipo == "bolsista":
            aluno = AlunoBolsista(matricula=matricula, nome=nome, senha=senha)
        else:
            aluno = AlunoNaoBolsista(matricula=matricula, nome=nome, senha=senha)
        aluno.salvar()
        refeitorio.registrar_log(f"Admin cadastrou estudante: {aluno.nome} ({aluno.perfil}).")
        flash(f"Estudante {aluno.nome} cadastrado com sucesso!", "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_nutricionista"))


@app.route("/acao/nutri/vagas", methods=["POST"])
@admin_obrigatorio
def nutri_definir_vagas():
    refeitorio = GestaoRefeitorio()
    vagas_extras = request.form.get("vagas_extras", 0)

    try:
        nutri = Usuario.buscar_por_matricula(session["matricula"])
        mensagem = nutri.executar_acao_diaria(refeitorio, vagas_extras=vagas_extras)
        flash(mensagem, "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_nutricionista"))


@app.route("/acao/nutri/promover", methods=["POST"])
@admin_obrigatorio
def nutri_promover():
    refeitorio = GestaoRefeitorio()
    id_espera = request.form.get("id_espera")
    id_recusar = request.form.get("id_recusar") or None

    try:
        nutri = Usuario.buscar_por_matricula(session["matricula"])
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
@admin_obrigatorio
def nutri_alternar_bloqueio():
    refeitorio = GestaoRefeitorio()
    matricula = request.form.get("matricula")

    try:
        aluno = Usuario.buscar_por_matricula(matricula)
        if isinstance(aluno, AlunoNaoBolsista):
            aluno.bloqueado = not aluno.bloqueado
            aluno.salvar()
            estado = "bloqueado" if aluno.bloqueado else "desbloqueado"
            refeitorio.registrar_log(f"Admin alterou status de {aluno.nome} para {estado}.")
            flash(f"Estudante {aluno.nome} foi {estado}.", "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(url_for("area_nutricionista"))


@app.route("/sistema/hora", methods=["POST"])
@login_obrigatorio
def alterar_hora():
    refeitorio = GestaoRefeitorio()
    nova_hora = int(request.form.get("hora_simulada", 10))
    try:
        refeitorio.alterar_hora_sistema(nova_hora)
        flash(f"Relógio do refeitório alterado para {nova_hora:02d}:00!", "sucesso")
    except ErroRefeitorio as e:
        flash(str(e), "erro")

    return redirect(request.referrer or url_for("index"))


@app.route("/sistema/reset", methods=["POST"])
@admin_obrigatorio
def resetar_sistema():
    refeitorio = GestaoRefeitorio()
    refeitorio.resetar_dia()
    flash("Ciclo do dia reiniciado para 09:00!", "sucesso")
    return redirect(url_for("area_nutricionista"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
