import os

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import (LoginManager, current_user, login_required,
                         login_user, logout_user)
from flask_wtf.csrf import CSRFProtect

from models import Usuario, db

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


# ---------- Páginas principais ----------

@app.route("/")
@login_required
def inicio():
    return render_template("inicio.html", musculos=current_user.musculos)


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


