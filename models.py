from datetime import date, datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

MUSCULOS_PADRAO = [
    "Peito", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraço", "Trapézio",
    "Quadríceps", "Posterior de coxa", "Glúteos", "Panturrilha", "Abdômen",
]


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    senha_hash = db.Column(db.String(256), nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    musculos = db.relationship(
        "Musculo", backref="usuario", cascade="all, delete-orphan",
        order_by="Musculo.ordem",
    )

    def definir_senha(self, senha):
        self.senha_hash = generate_password_hash(senha)

    def verificar_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

    def criar_musculos_padrao(self):
        for posicao, nome in enumerate(MUSCULOS_PADRAO):
            self.musculos.append(Musculo(nome=nome, ordem=posicao))


class Musculo(db.Model):
    __tablename__ = "musculos"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)
    ordem = db.Column(db.Integer, default=0, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)

    exercicios = db.relationship(
        "Exercicio", backref="musculo", cascade="all, delete-orphan",
        order_by="Exercicio.nome",
    )


class Exercicio(db.Model):
    __tablename__ = "exercicios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    observacao = db.Column(db.String(255))
    musculo_id = db.Column(db.Integer, db.ForeignKey("musculos.id"), nullable=False)

    registros = db.relationship(
        "Registro", backref="exercicio", cascade="all, delete-orphan",
        order_by="Registro.repeticoes",
    )


class Registro(db.Model):
    __tablename__ = "registros"
    __table_args__ = (
        db.UniqueConstraint("exercicio_id", "repeticoes", name="uq_exercicio_repeticoes"),
    )

    id = db.Column(db.Integer, primary_key=True)
    repeticoes = db.Column(db.Integer, nullable=False)
    exercicio_id = db.Column(db.Integer, db.ForeignKey("exercicios.id"), nullable=False)
    por_lado = db.Column(db.Boolean, default=False, nullable=False)

    historico = db.relationship(
        "HistoricoCarga", backref="registro", cascade="all, delete-orphan",
        order_by=lambda: (HistoricoCarga.data.desc(), HistoricoCarga.id.desc()),
    )

    @property
    def carga_atual(self):
        """Carga mais recente registrada (ou None, se ainda não houver)."""
        return self.historico[0].carga if self.historico else None

    @property
    def carga_anterior(self):
        """Carga registrada antes da atual, para mostrar a evolução."""
        return self.historico[1].carga if len(self.historico) > 1 else None


class HistoricoCarga(db.Model):
    __tablename__ = "historico_cargas"

    id = db.Column(db.Integer, primary_key=True)
    carga = db.Column(db.Float, nullable=False)
    data = db.Column(db.Date, default=date.today, nullable=False)
    registro_id = db.Column(db.Integer, db.ForeignKey("registros.id"), nullable=False)

