import os

from flask import (Flask, abort, flash, redirect, render_template, request, url_for, send_from_directory)
from flask_login import (LoginManager, current_user, login_required,
                         login_user, logout_user)
from flask_wtf.csrf import CSRFProtect

from models import Exercicio, HistoricoCarga, Musculo, Registro, Usuario, db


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

def obter_exercicio_do_usuario(exercicio_id):
    """Busca o exercício e garante que pertence ao usuário logado."""
    exercicio = db.session.get(Exercicio, exercicio_id)
    if exercicio is None or exercicio.musculo.usuario_id != current_user.id:
        abort(404)
    return exercicio

def validar_nome(nome, maximo, existentes, rotulo):
    """Retorna uma mensagem de erro, ou None se o nome for válido."""
    if not nome:
        return f"Informe o nome do {rotulo}."
    if len(nome) > maximo:
        return f"O nome deve ter no máximo {maximo} caracteres."
    if nome.lower() in existentes:
        return f'Já existe um {rotulo} chamado "{nome}".'
    return None

def formatar_nome(texto):
    """'SUPINO   reto' -> 'Supino Reto'."""
    return " ".join(palavra.capitalize() for palavra in texto.split())


@app.template_filter("kg")
def formatar_kg(valor):
    """Formata a carga no padrão brasileiro: 42.5 -> '42,5 kg'; 40.0 -> '40 kg'."""
    if valor is None:
        return "—"
    texto = f"{valor:.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",") + " kg"

@app.template_filter("carga")
def formatar_carga(valor, por_lado=False):
    """40 -> '40 kg'; com por_lado=True -> '40 kg - 40 kg (cada lado)'."""
    texto = formatar_kg(valor)
    if por_lado and valor is not None:
        return f"{texto} - {texto} (cada lado)"
    return texto

def obter_registro_do_usuario(registro_id):
    registro = db.session.get(Registro, registro_id)
    if registro is None or registro.exercicio.musculo.usuario_id != current_user.id:
        abort(404)
    return registro


def obter_historico_do_usuario(historico_id):
    item = db.session.get(HistoricoCarga, historico_id)
    if item is None or item.registro.exercicio.musculo.usuario_id != current_user.id:
        abort(404)
    return item


def ler_repeticoes(texto):
    """Converte o texto em número de repetições (1 a 100) ou retorna None."""
    try:
        repeticoes = int(texto)
    except (TypeError, ValueError):
        return None
    return repeticoes if 1 <= repeticoes <= 100 else None


def ler_carga(texto):
    """Converte '42,5' ou '42.5' em 42.5 (0 a 1000 kg) ou retorna None."""
    try:
        carga = float(str(texto).replace(",", ".").strip())
    except ValueError:
        return None
    if not (0 <= carga <= 1000):
        return None
    return round(carga, 2)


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

@app.route("/musculos/<int:musculo_id>/renomear", methods=["POST"])
@login_required
def renomear_musculo(musculo_id):
    musculo = obter_musculo_do_usuario(musculo_id)
    nome = request.form.get("nome", "").strip()
    outros = {m.nome.lower() for m in current_user.musculos if m.id != musculo.id}

    erro = validar_nome(nome, 50, outros, "grupo muscular")
    if erro:
        flash(erro, "erro")
    else:
        musculo.nome = nome
        db.session.commit()
        flash("Grupo muscular renomeado.", "sucesso")
    return redirect(url_for("ver_musculo", musculo_id=musculo.id))


@app.route("/musculos/<int:musculo_id>/excluir", methods=["POST"])
@login_required
def excluir_musculo(musculo_id):
    musculo = obter_musculo_do_usuario(musculo_id)
    nome = musculo.nome
    db.session.delete(musculo)
    db.session.commit()
    flash(f'Grupo "{nome}" excluído.', "info")
    return redirect(url_for("inicio"))


@app.route("/musculos/<int:musculo_id>/exercicios/novo", methods=["POST"])
@login_required
def novo_exercicio(musculo_id):
    musculo = obter_musculo_do_usuario(musculo_id)
    nome = formatar_nome(request.form.get("nome", ""))
    observacao = request.form.get("observacao", "").strip()
    existentes = {e.nome.lower() for e in musculo.exercicios}

    erro = validar_nome(nome, 100, existentes, "exercício")
    if not erro and len(observacao) > 255:
        erro = "A observação deve ter no máximo 255 caracteres."

    if erro:
        flash(erro, "erro")
    else:
        db.session.add(Exercicio(nome=nome, observacao=observacao or None,
                                 musculo_id=musculo.id))
        db.session.commit()
        flash(f'Exercício "{nome}" adicionado.', "sucesso")
    return redirect(url_for("ver_musculo", musculo_id=musculo.id))


@app.route("/exercicios/<int:exercicio_id>")
@login_required
def ver_exercicio(exercicio_id):
    exercicio = obter_exercicio_do_usuario(exercicio_id)
    return render_template("exercicio.html", exercicio=exercicio)


@app.route("/exercicios/<int:exercicio_id>/editar", methods=["POST"])
@login_required
def editar_exercicio(exercicio_id):
    exercicio = obter_exercicio_do_usuario(exercicio_id)
    nome = formatar_nome(request.form.get("nome", ""))
    observacao = request.form.get("observacao", "").strip()
    outros = {e.nome.lower() for e in exercicio.musculo.exercicios if e.id != exercicio.id}

    erro = validar_nome(nome, 100, outros, "exercício")
    if not erro and len(observacao) > 255:
        erro = "A observação deve ter no máximo 255 caracteres."

    if erro:
        flash(erro, "erro")
    else:
        exercicio.nome = nome
        exercicio.observacao = observacao or None
        db.session.commit()
        flash("Exercício atualizado.", "sucesso")
    return redirect(url_for("ver_exercicio", exercicio_id=exercicio.id))


@app.route("/exercicios/<int:exercicio_id>/excluir", methods=["POST"])
@login_required
def excluir_exercicio(exercicio_id):
    exercicio = obter_exercicio_do_usuario(exercicio_id)
    musculo_id = exercicio.musculo_id
    nome = exercicio.nome
    db.session.delete(exercicio)
    db.session.commit()
    flash(f'Exercício "{nome}" excluído.', "info")
    return redirect(url_for("ver_musculo", musculo_id=musculo_id))


@app.route("/exercicios/<int:exercicio_id>/registros/novo", methods=["POST"])
@login_required
def novo_registro(exercicio_id):
    exercicio = obter_exercicio_do_usuario(exercicio_id)
    repeticoes = ler_repeticoes(request.form.get("repeticoes", ""))
    carga = ler_carga(request.form.get("carga", ""))

    if repeticoes is None:
        flash("Informe um número de repetições entre 1 e 100.", "erro")
    elif carga is None:
        flash("Informe uma carga válida (de 0 a 1000 kg).", "erro")
    elif any(r.repeticoes == repeticoes for r in exercicio.registros):
        flash(f"Já existe um registro de {repeticoes} repetições. Atualize a carga nele.", "erro")
    else:
        por_lado = request.form.get("tipo_carga") == "lado"
        registro = Registro(repeticoes=repeticoes, exercicio_id=exercicio.id, por_lado=por_lado)
        registro.historico.append(HistoricoCarga(carga=carga))
        db.session.add(registro)
        db.session.commit()
        flash(f"Registro de {repeticoes} repetições criado.", "sucesso")
    return redirect(url_for("ver_exercicio", exercicio_id=exercicio.id))


@app.route("/registros/<int:registro_id>/atualizar", methods=["POST"])
@login_required
def atualizar_carga(registro_id):
    registro = obter_registro_do_usuario(registro_id)
    carga = ler_carga(request.form.get("carga", ""))
    anterior = registro.carga_atual

    if carga is None:
        flash("Informe uma carga válida (de 0 a 1000 kg).", "erro")
    elif carga == anterior:
        flash("A carga informada é igual à atual.", "info")
    else:
        registro.historico.append(HistoricoCarga(carga=carga))
        db.session.commit()
        if carga > anterior:
            flash(f"Progressão registrada: {formatar_carga(anterior, registro.por_lado)} → "
                  f"{formatar_carga(carga, registro.por_lado)}!", "sucesso")
        else:
            flash(f"Carga atualizada: {formatar_carga(anterior, registro.por_lado)} → "
                  f"{formatar_carga(carga, registro.por_lado)}.", "info")
    return redirect(url_for("ver_exercicio", exercicio_id=registro.exercicio_id))


@app.route("/registros/<int:registro_id>/excluir", methods=["POST"])
@login_required
def excluir_registro(registro_id):
    registro = obter_registro_do_usuario(registro_id)
    exercicio_id = registro.exercicio_id
    db.session.delete(registro)
    db.session.commit()
    flash("Registro excluído.", "info")
    return redirect(url_for("ver_exercicio", exercicio_id=exercicio_id))


@app.route("/historico/<int:historico_id>/excluir", methods=["POST"])
@login_required
def excluir_historico(historico_id):
    item = obter_historico_do_usuario(historico_id)
    registro = item.registro

    if len(registro.historico) <= 1:
        flash("Este é o único valor do registro. Para removê-lo, exclua o registro.", "erro")
    else:
        db.session.delete(item)
        db.session.commit()
        flash("Valor removido do histórico.", "info")
    return redirect(url_for("ver_exercicio", exercicio_id=registro.exercicio_id))


# ---------- PWA ----------

@app.route("/sw.js")
def service_worker():
    resposta = send_from_directory("static", "sw.js", mimetype="application/javascript")
    resposta.headers["Cache-Control"] = "no-cache"
    return resposta


@app.route("/offline")
def offline():
    return render_template("offline.html")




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


