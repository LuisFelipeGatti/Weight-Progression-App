import os

from flask import Flask, abort, flash, redirect, render_template, request, url_for
from flask_login import (LoginManager, current_user, login_required,
                         login_user, logout_user)
from flask_wtf.csrf import CSRFProtect

from models import Musculo, Usuario, db

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "chave-dev-trocar-em-producao")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///treinos.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Faça login para acessar esta página."
login_manager.login_message_category = "info"


@login_manager.user_loader
def carregar_usuario(usuario_id):
    return db.session.get(Usuario, int(usuario_id))


with app.app_context():
    db.create_all()


# ---------- Funções auxiliares ----------

def obter_musculo_do_usuario(musculo_id):
    """Busca o músculo e garante que pertence ao usuário logado."""
    musculo = db.session.get(Musculo, musculo_id)
    if musculo is None or musculo.usuario_id != current_user.id:
        abort(404)
    return musculo


# ---------- Páginas principais ----------

@app.route("/")
@login_required
def inicio():
    return render_template("inicio.html", musculos=current_user.musculos)


@app.route("/musculos/novo", methods=["POST"])
@login_required
def novo_musculo():
    nome = request.form.get("nome", "").strip()
    nomes_existentes = {m.nome.lower() for m in current_user.musculos}

    if not nome:
        flash("Informe o nome do grupo muscular.", "erro")
    elif len(nome) > 50:
        flash("O nome deve ter no máximo 50 caracteres.", "erro")
    elif nome.lower() in nomes_existentes:
        flash(f'Você já tem o grupo "{nome}".', "erro")
    else:
        proxima_ordem = max((m.ordem for m in current_user.musculos), default=-1) + 1
        db.session.add(Musculo(nome=nome, ordem=proxima_ordem, usuario_id=current_user.id))
        db.session.commit()
        flash(f'Grupo "{nome}" adicionado.', "sucesso")

    return redirect(url_for("inicio"))


@app.route("/musculos/<int:musculo_id>")
@login_required
def ver_musculo(musculo_id):
    musculo = obter_musculo_do_usuario(musculo_id)
    return render_template("musculo.html", musculo=musculo)


# ---------- Autenticação ----------

@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if current_user.is_authenticated:
        return redirect(url_for("inicio"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        confirmacao = request.form.get("confirmacao", "")

        erro = None
        if not nome or not email or not senha:
            erro = "Preencha todos os campos."
        elif len(senha) < 6:
            erro = "A senha deve ter pelo menos 6 caracteres."
        elif senha != confirmacao:
            erro = "As senhas não conferem."
        elif Usuario.query.filter_by(email=email).first():
            erro = "Este e-mail já está cadastrado."

        if erro:
            flash(erro, "erro")
            return render_template("cadastro.html")

        usuario = Usuario(nome=nome, email=email)
        usuario.definir_senha(senha)
        usuario.criar_musculos_padrao()
        db.session.add(usuario)
        db.session.commit()

        login_user(usuario)
        flash(f"Conta criada. Bem-vindo(a), {nome}!", "sucesso")
        return redirect(url_for("inicio"))

    return render_template("cadastro.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("inicio"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        lembrar = request.form.get("lembrar") == "on"

        usuario = Usuario.query.filter_by(email=email).first()
        if usuario is None or not usuario.verificar_senha(senha):
            flash("E-mail ou senha incorretos.", "erro")
            return render_template("login.html")

        login_user(usuario, remember=lembrar)
        return redirect(url_for("inicio"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)


