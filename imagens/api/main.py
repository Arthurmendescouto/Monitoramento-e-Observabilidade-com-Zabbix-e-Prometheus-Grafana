import asyncio
import json
import os
import random
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from time import perf_counter

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, ConfigDict, Field

REQUISICOES = Counter(
    "http_requests_total", "Requisições HTTP da API.", ("rota", "metodo", "status")
)
DURACAO = Histogram(
    "http_request_duration_seconds",
    "Duração das requisições HTTP da API em segundos.",
    ("rota",),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1, 2, 3, 5, 10),
)
PEDIDOS = Counter("pedidos_criados_total", "Pedidos confirmados no banco.")
VALOR = Counter("pedidos_valor_reais_total", "Valor dos pedidos confirmados em reais.")
CONEXOES = Gauge("db_pool_conexoes_em_uso", "Conexões emprestadas pelo pool.")

OPERACOES_DA_LOJA = {("GET", "/produtos"), ("POST", "/pedidos")}
METODOS_HTTP = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


class NovoPedido(BaseModel):
    produto_id: int = Field(strict=True, gt=0, le=2_147_483_647)
    quantidade: int = Field(strict=True, ge=1, le=100)


class Caos(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latencia_ms: int = Field(default=0, strict=True, ge=0, le=5000)
    taxa_erro: float = Field(default=0.0, ge=0, le=1)


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    pool = ConnectionPool(
        kwargs={
            "host": os.environ["DB_HOST"],
            "dbname": os.environ["POSTGRES_DB"],
            "user": os.environ["POSTGRES_USER"],
            "password": os.environ["POSTGRES_PASSWORD"],
            "connect_timeout": 2,
            "row_factory": dict_row,
        },
        min_size=1,
        max_size=8,
        timeout=3,
        reconnect_timeout=10,
        check=ConnectionPool.check_connection,
        open=False,
    )
    app.state.pool = pool
    app.state.caos = Caos()
    with pool:
        yield


app = FastAPI(title="Loja Café Planalto", lifespan=ciclo_de_vida)


@contextmanager
def conectar(request: Request):
    with request.app.state.pool.connection() as conexao, CONEXOES.track_inprogress():
        yield conexao


@app.middleware("http")
async def observar(request: Request, call_next):
    inicio = perf_counter()
    status = 500
    caminho = request.scope["path"]
    metodo = request.method if request.method in METODOS_HTTP else "OUTRO"
    operacao_da_loja = (metodo, caminho) in OPERACOES_DA_LOJA
    try:
        if operacao_da_loja:
            caos = request.app.state.caos
            if caos.latencia_ms:
                await asyncio.sleep(caos.latencia_ms / 1000)
            if caos.taxa_erro and random.random() < caos.taxa_erro:
                status = 500
                request.state.erro = "erro_simulado"
                return JSONResponse(
                    status_code=status, content={"detail": "Erro simulado no laboratório"}
                )
        resposta = await call_next(request)
        status = resposta.status_code
        return resposta
    except Exception as erro:
        request.state.erro = type(erro).__name__
        raise
    finally:
        duracao = perf_counter() - inicio
        rota = getattr(request.scope.get("route"), "path", None)
        rota = rota or (caminho if operacao_da_loja else "desconhecida")
        REQUISICOES.labels(rota, metodo, str(status)).inc()
        DURACAO.labels(rota).observe(duracao)
        registro = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "nivel": "ERROR" if status >= 500 else "WARNING" if status >= 400 else "INFO",
            "rota": rota,
            "metodo": metodo,
            "status": status,
            "duracao_ms": round(duracao * 1000, 2),
        }
        erro = getattr(request.state, "erro", None)
        if erro is not None:
            registro["erro"] = erro
        print(json.dumps(registro, ensure_ascii=False), flush=True)


@app.get("/metrics", include_in_schema=False)
def metricas():
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.post("/admin/caos")
async def configurar_caos(request: Request, alteracao: Caos):
    valores = request.app.state.caos.model_dump()
    valores.update(alteracao.model_dump(exclude_unset=True))
    request.app.state.caos = Caos(**valores)
    return request.app.state.caos


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(PoolTimeout)
def banco_indisponivel(request: Request, erro: psycopg.OperationalError):
    request.state.erro = f"postgresql:{type(erro).__name__}"
    return JSONResponse(
        status_code=503,
        content={"detail": "Banco de dados indisponível"},
    )


@app.get("/health")
def verificar_saude(request: Request):
    with conectar(request) as conexao:
        conexao.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@app.get("/produtos")
def listar_produtos(request: Request):
    with conectar(request) as conexao:
        return conexao.execute(
            "SELECT id, nome, preco_centavos FROM produtos ORDER BY id"
        ).fetchall()


@app.post("/pedidos", status_code=201)
def criar_pedido(request: Request, pedido: NovoPedido):
    with conectar(request) as conexao:
        registro = conexao.execute(
            """
            INSERT INTO pedidos (produto_id, quantidade, preco_unitario_centavos)
            SELECT id, %s, preco_centavos
            FROM produtos
            WHERE id = %s
            RETURNING id, produto_id, quantidade, preco_unitario_centavos
            """,
            (pedido.quantidade, pedido.produto_id),
        ).fetchone()

    if registro is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")

    registro["total_centavos"] = (
        registro["quantidade"] * registro["preco_unitario_centavos"]
    )
    PEDIDOS.inc()
    VALOR.inc(registro["total_centavos"] / 100)
    return registro
