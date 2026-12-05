# Grafo vial de Surco como lista de adyacencia ponderada (peso = metros).

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

CARPETA_DATASET = Path(__file__).resolve().parents[2] / "dataset"


@dataclass
class Grafo:
    labels: list[int]                         # índice -> osmid
    w2i: dict[int, int]                       # osmid -> índice
    coords: list[tuple[float, float]]         # índice -> (lon, lat)
    G: list[list[tuple[int, float]]]          # G[u] = [(v, metros), ...]
    # (u, v) -> puntos de la calle, solo para las aristas que no son rectas
    geometrias: dict[tuple[int, int], list[tuple[float, float]]] = field(default_factory=dict)

    @property
    def num_nodos(self) -> int:
        return len(self.G)

    @property
    def num_aristas(self) -> int:
        return sum(len(adyacentes) for adyacentes in self.G)


# 1. Leer los CSV y construir la lista de adyacencia ponderada
def cargar_grafo(carpeta: Path = CARPETA_DATASET) -> Grafo:
    """Lee nodos.csv y aristas.csv y arma el grafo."""
    labels = []
    w2i = dict()
    coords = []
    with open(carpeta / "nodos.csv", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            osmid = int(fila["osmid"])
            w2i[osmid] = len(labels)
            labels.append(osmid)
            coords.append((float(fila["x"]), float(fila["y"])))

    G = [[] for _ in labels]
    geometrias = dict()
    menor = dict()  # (u, v) -> longitud de la arista paralela más corta
    with open(carpeta / "aristas.csv", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            u = w2i[int(fila["u"])]
            v = w2i[int(fila["v"])]
            metros = float(fila["length"])
            G[u].append((v, metros))

            # Entre aristas paralelas se dibuja la que usa Dijkstra: la más corta
            if metros < menor.get((u, v), math.inf):
                menor[u, v] = metros
                if fila["geometry"]:
                    geometrias[u, v] = leer_linestring(fila["geometry"])
                else:
                    geometrias.pop((u, v), None)

    return Grafo(labels, w2i, coords, G, geometrias)


def leer_linestring(texto: str) -> list[tuple[float, float]]:
    """Convierte "LINESTRING (lon lat, lon lat, ...)" en una lista de puntos."""
    interior = texto[texto.index("(") + 1 : texto.rindex(")")]
    return [tuple(map(float, par.split())) for par in interior.split(",")]


# Puntos para dibujar un camino siguiendo la forma de cada calle
def trazado(grafo: Grafo, camino: list[int]) -> list[tuple[float, float]]:
    puntos = [grafo.coords[camino[0]]]
    for u, v in zip(camino, camino[1:]):
        forma = grafo.geometrias.get((u, v))
        # El primer punto de la forma es u, que ya está en la lista
        puntos.extend(forma[1:] if forma else [grafo.coords[v]])
    return puntos


# 2. Distancia en metros entre dos puntos (haversine)
def haversine(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


# 3. Nodo del grafo más cercano a un punto marcado en el mapa
def nodo_mas_cercano(grafo: Grafo, lon: float, lat: float) -> tuple[int, float]:
    """Búsqueda lineal, O(V). Devuelve (nodo, distancia en metros)."""
    mejor, mejor_d = -1, math.inf
    for i, (x, y) in enumerate(grafo.coords):
        d = haversine(lon, lat, x, y)
        if d < mejor_d:
            mejor, mejor_d = i, d
    return mejor, mejor_d
