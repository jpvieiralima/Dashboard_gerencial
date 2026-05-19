from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Float,
    ForeignKey, Text, JSON, create_engine, Index
)
from sqlalchemy.orm import DeclarativeBase, relationship
from datetime import datetime


class Base(DeclarativeBase):
    pass


class Atendente(Base):
    __tablename__ = "atendentes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    codigo_integracao = Column(String, nullable=True)
    nome = Column(String, nullable=False)
    login = Column(String, nullable=True)
    email = Column(String, nullable=True)
    telefone = Column(String, nullable=True)
    celular = Column(String, nullable=True)
    ramal = Column(String, nullable=True)
    ativo = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    chamados = relationship("Chamado", back_populates="atendente")


class Cliente(Base):
    __tablename__ = "clientes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    codigo_integracao = Column(String, nullable=True)
    nome = Column(String, nullable=False)
    ativo = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    chamados = relationship("Chamado", back_populates="cliente")
    filiais = relationship("Filial", back_populates="cliente")


class Filial(Base):
    __tablename__ = "filiais"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    descricao = Column(String, nullable=False)
    cnpj = Column(String, nullable=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    cliente = relationship("Cliente", back_populates="filiais")
    chamados = relationship("Chamado", back_populates="filial")


class Categoria(Base):
    __tablename__ = "categorias"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    descricao = Column(String, nullable=False)
    descricao_completa = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    chamados = relationship("Chamado", back_populates="categoria")


class Prioridade(Base):
    __tablename__ = "prioridades"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    descricao = Column(String, nullable=False)
    sla_horas = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    chamados = relationship("Chamado", back_populates="prioridade")


class TipoChamado(Base):
    __tablename__ = "tipos_chamado"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    descricao = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    chamados = relationship("Chamado", back_populates="tipo_chamado")


class Chamado(Base):
    __tablename__ = "chamados"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    id_externo = Column(String, nullable=True)
    titulo = Column(String, nullable=False)
    descricao = Column(Text, nullable=True)
    status_codigo = Column(Integer, nullable=True)
    status_descricao = Column(String, nullable=True)
    atendente_id = Column(Integer, ForeignKey("atendentes.id"), nullable=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    filial_id = Column(Integer, ForeignKey("filiais.id"), nullable=True)
    categoria_id = Column(Integer, ForeignKey("categorias.id"), nullable=True)
    prioridade_id = Column(Integer, ForeignKey("prioridades.id"), nullable=True)
    tipo_chamado_id = Column(Integer, ForeignKey("tipos_chamado.id"), nullable=True)
    data_abertura = Column(DateTime, nullable=True)
    data_termino_previsto = Column(DateTime, nullable=True)
    data_encerramento = Column(DateTime, nullable=True)
    encerrado = Column(Boolean, default=False)
    cancelado = Column(Boolean, default=False)
    reaberto = Column(Boolean, default=False)
    primeiro_atendimento_resolveu = Column(Boolean, default=False)
    tma_minutos = Column(Integer, nullable=True)
    tme_minutos = Column(Integer, nullable=True)
    sla_horas_uteis = Column(Float, nullable=True)
    sla_percentual = Column(Float, nullable=True)
    sla_status = Column(String, nullable=True)
    sla_violado = Column(Boolean, default=False)
    # ── SLA progressivo ──────────────────────────────────────────────────────
    sla_segundos_acumulados = Column(
        Float, nullable=True, default=0.0,
        comment="Total de segundos úteis acumulados enquanto status estava ativo"
    )
    sla_status_anterior = Column(
        String, nullable=True,
        comment="Status do chamado na última sincronização (para detectar mudanças)"
    )
    sla_ultima_sync = Column(
        DateTime, nullable=True,
        comment="Timestamp da última vez que o SLA foi atualizado"
    )
    # ── Suspensões (fonte: API Softdesk hr_total_suspensao_*) ─────────────────
    suspensao_usuario_segundos = Column(
        Integer, nullable=True, default=0,
        comment="Segundos totais de suspensão aguardando o solicitante"
    )
    suspensao_fornecedor_segundos = Column(
        Integer, nullable=True, default=0,
        comment="Segundos totais de suspensão aguardando fornecedor"
    )
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    synced_at = Column(DateTime, default=datetime.utcnow)
    atendente = relationship("Atendente", back_populates="chamados")
    cliente = relationship("Cliente", back_populates="chamados")
    filial = relationship("Filial", back_populates="chamados")
    categoria = relationship("Categoria", back_populates="chamados")
    prioridade = relationship("Prioridade", back_populates="chamados")
    tipo_chamado = relationship("TipoChamado", back_populates="chamados")
    atividades = relationship("Atividade", back_populates="chamado")
    status_historicos = relationship("StatusHistorico", back_populates="chamado", order_by="StatusHistorico.data_hora")

    __table_args__ = (
        Index('ix_chamados_codigo', 'codigo'),
        Index('ix_chamados_data_abertura', 'data_abertura'),
        Index('ix_chamados_atendente_status', 'atendente_id', 'status_descricao'),
        Index('ix_chamados_cliente_id', 'cliente_id'),
        Index('ix_chamados_sla_status', 'sla_status'),
        Index('ix_chamados_encerrado', 'encerrado'),
    )


class Atividade(Base):
    __tablename__ = "atividades"
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(Integer, unique=True, nullable=False)
    chamado_id = Column(Integer, ForeignKey("chamados.id"), nullable=False)
    descricao = Column(Text, nullable=True)
    natureza = Column(String, nullable=True)
    natureza_codigo = Column(Integer, nullable=True)
    data = Column(DateTime, nullable=True)
    hora_inicio = Column(String, nullable=True)
    hora_fim = Column(String, nullable=True)
    tempo = Column(String, nullable=True)
    exibir_usuario = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    chamado = relationship("Chamado", back_populates="atividades")


class StatusHistorico(Base):
    """Registra cada mudança de status de um chamado para cálculo preciso de SLA."""
    __tablename__ = "status_historico"
    id = Column(Integer, primary_key=True, autoincrement=True)
    chamado_id = Column(Integer, ForeignKey("chamados.id"), nullable=False, index=True)
    status_de = Column(String, nullable=True, comment="Status anterior (None = abertura)")
    status_para = Column(String, nullable=False, comment="Novo status")
    data_hora = Column(DateTime, nullable=False, comment="Quando ocorreu a mudança")
    fonte = Column(
        String, nullable=False, default="sync",
        comment="Origem: 'sync' (detectado na sync), 'seed' (estimado na importação)"
    )
    created_at = Column(DateTime, default=datetime.utcnow)
    chamado = relationship("Chamado", back_populates="status_historicos")


class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    nome = Column(String, nullable=True)
    role = Column(String, default="VIEWER")
    ativo = Column(Boolean, default=True)
    must_change_pw = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SyncState(Base):
    __tablename__ = "sync_state"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ultimo_codigo = Column(Integer, default=0)
    ultima_execucao = Column(DateTime, nullable=True)
    total_chamados = Column(Integer, default=0)
    status = Column(String, default="idle")
    erro = Column(Text, nullable=True)


class Feriado(Base):
    __tablename__ = "feriados"
    id = Column(Integer, primary_key=True, autoincrement=True)
    data = Column(DateTime, unique=True, nullable=False)
    descricao = Column(String, nullable=False)
    nacional = Column(Boolean, default=True)
