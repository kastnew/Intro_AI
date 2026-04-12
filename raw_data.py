import pandas as pd
import networkx as nx
import osmnx as ox

DIR = "INTRO-AI-PROJECT/berlin_gtfs/"

stops = pd.read_csv(DIR + "stops.txt", dtype=str)
trips = pd.read_csv(DIR + "trips.txt", dtype=str)
routes = pd.read_csv(DIR + "routes.txt", dtype=str)
stop_times = pd.read_csv(DIR + "stop_times.txt", dtype=str)

routes_filtered = routes[routes["route_type"].isin(["0", "1", "2"])]
trips_filtered = trips[trips["route_id"].isin(routes_filtered["route_id"])]
print("DONE1")
stop_times_filtered = stop_times[stop_times["trip_id"].isin(trips_filtered["trip_id"])]
print("DONE2")

active_stop_ids = stop_times_filtered["stop_id"].unique()
print("DONE3")

stops_active = stops[stops["stop_id"].isin(active_stop_ids)]
print("DONE4")

G = nx.load("INTRO-AI-PROJECT/data/berlin.graphml")

print("DONE5")

stop_nodes = {}

for _, row in stops_active.iterrows():
    try:
        node = ox.distance.nearest_nodes(
            G,
            X=float(row["stop_lon"]),
            Y=float(row["stop_lat"])
        )
        stop_nodes[row["stop_id"]] = node
    except:
        continue

print("DONE6")

G_active = nx.Graph()

for trip_id, group in stop_times_filtered.groupby("trip_id"):
    group = group.sort_values("stop_sequence")

    stops_list = group["stop_id"].tolist()

    for i in range(len(stops_list) - 1):
        s1 = stops_list[i]
        s2 = stops_list[i+1]

        if s1 in stop_nodes and s2 in stop_nodes:
            n1 = stop_nodes[s1]
            n2 = stop_nodes[s2]

            try:
                path = nx.shortest_path(G, n1, n2, weight="length")
                nx.add_path(G_active, path)
            except:
                continue
print("DONE7")
ox.plot(G_active)