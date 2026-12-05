# Genera el grafo vial de Surco con OSMnx (3854 nodos y 9008 aristas).
# Si se vuelve a correr, baja datos nuevos de OpenStreetMap.

import osmnx as ox

LUGAR = "Santiago de Surco, Lima, Peru"


# 1. Descargar la red vial
G = ox.graph_from_place(LUGAR, network_type="drive")

# 2. Componente fuertemente conexa más grande
G = ox.truncate.largest_component(G, strongly=True)
print("Nodos:", G.number_of_nodes())
print("Aristas:", G.number_of_edges())

# 3. Guardar el grafo y exportar los CSV
ox.save_graphml(G, "surco_fc.graphml")
nodos, aristas = ox.graph_to_gdfs(G)
nodos.drop(columns="geometry").to_csv("nodos.csv")
aristas.to_csv("aristas.csv")  # geometry guarda la curva de cada calle
print("Archivos guardados: surco_fc.graphml, nodos.csv y aristas.csv")
