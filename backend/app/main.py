import math
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .dijkstra import get_route, matriz_distancias
from .graph import cargar_grafo, nodo_mas_cercano, trazado
from .schemas import MAX_ENTREGAS, ErrorResponse, GraphResponse, HealthResponse, Leg, RouteRequest, RouteResponse
from .tsp_backtracking import ruta_optima

# Si la intersección más cercana está más lejos que esto, el punto está fuera de Surco
MAX_DISTANCIA_A_CALLE_M = 500


@asynccontextmanager
async def lifespan(app: FastAPI):
    # El grafo se carga una sola vez al iniciar el servidor
    app.state.grafo = cargar_grafo()
    yield


app = FastAPI(
    title="Zum API",
    description="Orden de entregas con la menor distancia total en Santiago de Surco.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def pedido_invalido(request: Request, exc: RequestValidationError) -> JSONResponse:
    # El manejador por defecto devuelve 500 si llega inf o NaN
    if any(e["type"] == "finite_number" for e in exc.errors()):
        detalle = "Las coordenadas deben ser números finitos."
    else:
        detalle = (
            "El pedido no es válido: hacen falta un punto de partida y de 1 a "
            f"{MAX_ENTREGAS} entregas, cada una como [lon, lat]."
        )
    return JSONResponse(status_code=422, content={"detail": detalle})


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/api/graph", response_model=GraphResponse)
def grafo_vial(request: Request) -> GraphResponse:
    """Nodos y aristas del grafo, para la capa "Ver grafo"."""
    grafo = request.app.state.grafo
    return GraphResponse(
        nodes=grafo.coords,
        edges=[(u, v) for u, adyacentes in enumerate(grafo.G) for v, _ in adyacentes],
    )


@app.post(
    "/api/route",
    response_model=RouteResponse,
    responses={422: {"model": ErrorResponse, "description": "Pedido inválido o punto fuera de Surco"}},
)
def calcular_ruta(pedido: RouteRequest, request: Request) -> RouteResponse:
    """Orden de visita con la menor distancia total (no vuelve al origen)."""
    grafo = request.app.state.grafo

    # 1. Ubicar cada punto en su intersección más cercana
    nombres = ["El punto de partida"] + [f"La entrega {chr(ord('A') + i)}" for i in range(len(pedido.deliveries))]
    puntos = []
    for nombre, (lon, lat) in zip(nombres, [pedido.origin, *pedido.deliveries]):
        nodo, distancia = nodo_mas_cercano(grafo, lon, lat)
        if distancia > MAX_DISTANCIA_A_CALLE_M:
            raise HTTPException(status_code=422, detail=f"{nombre} está fuera de Surco o lejos de una calle.")
        puntos.append(nodo)

    # 2. Dijkstra desde cada punto y backtracking con poda
    inicio = time.perf_counter()
    D, paths = matriz_distancias(grafo.G, puntos)
    orden, total, estados = ruta_optima(D)
    exec_ms = (time.perf_counter() - inicio) * 1000

    # Algún par de puntos sin camino entre ellos
    if math.isinf(total):
        raise HTTPException(status_code=422, detail="No hay un camino por calles que una todos los puntos.")

    # 3. Camino por calles de cada tramo
    legs = [
        Leg(coords=trazado(grafo, get_route(paths[a], puntos[b])), distance_m=D[a][b])
        for a, b in zip(orden, orden[1:])
    ]

    return RouteResponse(
        order=orden,
        legs=legs,
        total_distance_m=total,
        exec_ms=exec_ms,
        states_explored=estados,
    )
