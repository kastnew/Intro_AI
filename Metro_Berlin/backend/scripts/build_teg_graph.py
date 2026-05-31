import os
import pandas as pd
import networkx as nx
from shapely.geometry import Point, LineString
from shapely.ops import substring, transform
from shapely import wkt
import pyproj
import bisect
import pickle
from scipy.spatial import KDTree

# Định nghĩa các đường dẫn
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GTFS_DIR = os.path.join(BASE_DIR, "data", "berlin_gtfs")
GRAPH_DIR = os.path.join(BASE_DIR, "data", "graph")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "input")

# Hệ tọa độ: 4326 (Lat/Lon) <-> 25833 (Metric CRS của Berlin)
PROJECTOR_TO_METRIC = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:25833", always_xy=True).transform
PROJECTOR_TO_WGS84 = pyproj.Transformer.from_crs("EPSG:25833", "EPSG:4326", always_xy=True).transform

WALK_SPEED_MPS = 1.1
WALK_RADIUS_M = 500

def parse_time(time_str):
    if pd.isna(time_str): return 0
    h, m, s = map(int, str(time_str).split(':'))
    return h * 3600 + m * 60 + s

def build_shape_cache(shapes_df):
    print("[Tiến trình] Bắt đầu tạo Shape Cache cho các tuyến tàu...")
    shapes_df = shapes_df.sort_values(['shape_id', 'shape_pt_sequence'])
    shape_cache = {}
    for shape_id, group in shapes_df.groupby('shape_id'):
        if len(group) > 1:
            line_wgs = LineString(zip(group['shape_pt_lon'], group['shape_pt_lat']))
            shape_cache[str(shape_id)] = transform(PROJECTOR_TO_METRIC, line_wgs)
    print(f"[Tiến trình] Đã cache thành công {len(shape_cache)} quỹ đạo (shapes).")
    return shape_cache

def load_osm_walk_graph():
    print("[Tiến trình] Đang đọc file rawWalk.graphml từ OSM...")
    osm_path = os.path.join(GRAPH_DIR, "rawWalk.graphml")
    osm_G = nx.read_graphml(osm_path)
    
    print("[Tiến trình] Đang chuyển đồ thị đi bộ sang dạng vô hướng (Undirected)...")
    osm_G_undirected = osm_G.to_undirected()
    
    for u, v, d in osm_G_undirected.edges(data=True):
        d['length'] = float(d.get('length', 1.0))
        
    print("[Tiến trình] Đang chiếu hệ tọa độ (Projecting) cho các Node đi bộ sang hệ mét...")
    for n, d in osm_G_undirected.nodes(data=True):
        lon, lat = float(d['x']), float(d['y'])
        mx, my = PROJECTOR_TO_METRIC(lon, lat)
        d['mx'], d['my'] = mx, my
        
    return osm_G_undirected

def build_teg():
    print("="*60)
    print("[Tiến trình] KHỞI ĐỘNG XÂY DỰNG TIME-EXPANDED GRAPH (TEG)")
    print("="*60)
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    dtypes = {'stop_id': str, 'route_id': str, 'trip_id': str, 'shape_id': str, 'stop_headsign': str}
    
    print("[Tiến trình] Đang nạp các file CSV dữ liệu GTFS...")
    stops = pd.read_csv(os.path.join(GTFS_DIR, 'stops.csv'), dtype=dtypes).set_index('stop_id')
    trips = pd.read_csv(os.path.join(GTFS_DIR, 'trips.csv'), dtype=dtypes).set_index('trip_id')
    routes = pd.read_csv(os.path.join(GTFS_DIR, 'routes.csv'), dtype=dtypes).set_index('route_id')
    stop_times = pd.read_csv(os.path.join(GTFS_DIR, 'stop_times.csv'), dtype=dtypes)
    shapes = pd.read_csv(os.path.join(GTFS_DIR, 'shapes.csv'), dtype=dtypes)

    shape_cache = build_shape_cache(shapes)
    osm_G = load_osm_walk_graph()
    
    G = nx.MultiDiGraph()
    
    print("[Tiến trình] Đang chuẩn bị và sắp xếp thời gian stop_times...")
    stop_times['arr_sec'] = stop_times['arrival_time'].apply(parse_time)
    stop_times['dep_sec'] = stop_times['departure_time'].apply(parse_time)
    stop_times = stop_times.sort_values(['trip_id', 'stop_sequence'])
    
    events_by_stop = {stop_id: [] for stop_id in stops.index}
    arrivals_by_stop = {stop_id: [] for stop_id in stops.index}
    
    print("[Tiến trình] Thực thi phép dịch (Shift) để lấy trạm tiếp theo...")
    st_shift = stop_times.copy()
    st_shift['next_stop_id'] = st_shift.groupby('trip_id')['stop_id'].shift(-1)
    st_shift['next_arr_sec'] = st_shift.groupby('trip_id')['arr_sec'].shift(-1)
    st_shift['next_seq'] = st_shift.groupby('trip_id')['stop_sequence'].shift(-1)
    
    print("[Tiến trình] MODULE 1 & 2 & 3: Đang khởi tạo Event Nodes, Dwell Edges và Ride Edges...")
    count_rides = 0
    for row in st_shift.itertuples():
        count_rides += 1
        if count_rides % 50000 == 0:
            print(f"  -> Đã xử lý {count_rides} dòng stop_times...")
            
        trip = trips.loc[row.trip_id]
        route = routes.loc[trip['route_id']]
        
        u_A = f"A_{row.trip_id}_{row.stop_sequence}"
        u_D = f"D_{row.trip_id}_{row.stop_sequence}"
        stop_lat, stop_lon = stops.loc[row.stop_id, 'stop_lat'], stops.loc[row.stop_id, 'stop_lon']
        stop_name = stops.loc[row.stop_id, 'stop_name']
        
        G.add_node(u_A, type='arrival', stop_id=row.stop_id, stop_name=stop_name, time=row.arr_sec, lat=stop_lat, lon=stop_lon)
        G.add_node(u_D, type='departure', stop_id=row.stop_id, stop_name=stop_name, time=row.dep_sec, lat=stop_lat, lon=stop_lon)
        
        events_by_stop[row.stop_id].append((row.dep_sec, u_D))
        arrivals_by_stop[row.stop_id].append(u_A)
        
        dwell_time = max(0, row.dep_sec - row.arr_sec)
        G.add_edge(u_A, u_D, type='dwell', weight=dwell_time, time=dwell_time, length=0, stop_name_u=stop_name, stop_name_v=stop_name)
        
        if pd.notna(row.next_stop_id):
            v_A = f"A_{row.trip_id}_{int(row.next_seq)}"
            ride_time = max(0, row.next_arr_sec - row.dep_sec)
            next_stop_name = stops.loc[row.next_stop_id, 'stop_name']
            
            length_m = 0.0
            geom_wkt = None
            if pd.notna(trip['shape_id']) and str(trip['shape_id']) in shape_cache:
                line_metric = shape_cache[str(trip['shape_id'])]
                pt_u = transform(PROJECTOR_TO_METRIC, Point(stop_lon, stop_lat))
                pt_v = transform(PROJECTOR_TO_METRIC, Point(stops.loc[row.next_stop_id, 'stop_lon'], stops.loc[row.next_stop_id, 'stop_lat']))
                dist_u = line_metric.project(pt_u)
                dist_v = line_metric.project(pt_v)
                
                if dist_u <= dist_v:
                    geom_segment = substring(line_metric, dist_u, dist_v)
                    length_m = geom_segment.length
                else:
                    geom_segment = LineString([pt_u, pt_v])
                    length_m = dist_u - dist_v
                geom_wkt = transform(PROJECTOR_TO_WGS84, geom_segment).wkt
            
            G.add_edge(
                u_D, v_A, 
                type='ride', route_type=route['route_type'], 
                weight=ride_time, time=ride_time, length=length_m, geometry=geom_wkt,
                stop_name_u=stop_name, stop_name_v=next_stop_name
            )

    print("[Tiến trình] MODULE 4: Đang tạo Waiting Edges (chaining các sự kiện khởi hành)...")
    for stop_id, events in events_by_stop.items():
        if not events: continue
        events.sort(key=lambda x: x[0])
        for i in range(len(events) - 1):
            time_i, node_i = events[i]
            time_next, node_next = events[i+1]
            wait_time = time_next - time_i
            if node_i != node_next: 
                sn = G.nodes[node_i]['stop_name']
                G.add_edge(node_i, node_next, type='wait', weight=wait_time, time=wait_time, length=0, stop_name_u=sn, stop_name_v=sn)

    # ---------------------------------------------------------
    # MODULE 5 - EDGE SNAPPING & SPLITTING 
    # ---------------------------------------------------------
    print("[Tiến trình] MODULE 5.1: Chuẩn bị Spatial Index cho Cạnh OSM (Edge Snapping)...")
    edge_lines = {}
    edge_midpoints = []
    edge_keys = []
    
    for u, v, k, d in osm_G.edges(keys=True, data=True):
        if 'geometry' in d:
            line_wgs = wkt.loads(d['geometry'])
            coords_metric = [PROJECTOR_TO_METRIC(lon, lat) for lon, lat in line_wgs.coords]
            line_metric = LineString(coords_metric)
        else:
            mx_u, my_u = osm_G.nodes[u]['mx'], osm_G.nodes[u]['my']
            mx_v, my_v = osm_G.nodes[v]['mx'], osm_G.nodes[v]['my']
            line_metric = LineString([(mx_u, my_u), (mx_v, my_v)])
            
        edge_lines[(u, v, k)] = line_metric
        # Lấy điểm chính giữa của cạnh để lập KDTree lọc thô
        midpoint = line_metric.interpolate(0.5, normalized=True)
        edge_midpoints.append([midpoint.x, midpoint.y])
        edge_keys.append((u, v, k))
        
    edge_kdtree = KDTree(edge_midpoints)
    
    print("[Tiến trình] MODULE 5.2: Tính toán Hình chiếu (Projecting) Trạm GTFS lên Cạnh OSM...")
    stop_snaps = {}
    snaps_by_edge = {}
    
    for stop_id, row in stops.iterrows():
        pt_metric = Point(PROJECTOR_TO_METRIC(row['stop_lon'], row['stop_lat']))
        # Lọc thô: Chọn ra 20 cạnh có điểm trung tâm gần trạm nhất
        _, idxs = edge_kdtree.query([pt_metric.x, pt_metric.y], k=20)
        
        min_dist = float('inf')
        best_edge = None
        best_p_snap = None
        best_dist_along = 0
        
        # Lọc tinh: Đo khoảng cách vuông góc tuyệt đối từ trạm tới từng đoạn thẳng (edge)
        for idx in idxs:
            e_key = edge_keys[idx]
            line_metric = edge_lines[e_key]
            
            dist_along = line_metric.project(pt_metric)
            p_snap = line_metric.interpolate(dist_along)
            dist_to_line = pt_metric.distance(p_snap)
            
            if dist_to_line < min_dist:
                min_dist = dist_to_line
                best_edge = e_key
                best_p_snap = p_snap
                best_dist_along = dist_along
                
        snap_node_id = f"snap_{stop_id}"
        stop_snaps[stop_id] = {
            'snap_node': snap_node_id,
            'ortho_dist': min_dist,
            'pt_metric': pt_metric,
            'p_snap': best_p_snap
        }
        
        if best_edge not in snaps_by_edge:
            snaps_by_edge[best_edge] = []
        snaps_by_edge[best_edge].append({
            'snap_node': snap_node_id,
            'dist_along': best_dist_along,
            'p_snap': best_p_snap
        })

    print("[Tiến trình] MODULE 5.3: Thực hiện Cắt Cạnh (Edge Splitting) tại các điểm Snap...")
    for e_key, snaps in snaps_by_edge.items():
        u, v, k = e_key
        line_metric = edge_lines[e_key]
        orig_data = osm_G.get_edge_data(u, v, k).copy()
        
        # Sắp xếp các điểm snap dọc theo chiều dài của đoạn thẳng
        snaps.sort(key=lambda x: x['dist_along'])
        osm_G.remove_edge(u, v, k)
        
        # Tạo chuỗi liên kết: Node U gốc -> Snap_1 -> Snap_2 -> ... -> Node V gốc
        chain = [{'node': u, 'dist_along': 0, 'pt': Point(osm_G.nodes[u]['mx'], osm_G.nodes[u]['my'])}]
        for s in snaps:
            # Bơm điểm Snap thành 1 Node vật lý trong đồ thị OSM
            osm_G.add_node(s['snap_node'], mx=s['p_snap'].x, my=s['p_snap'].y)
            chain.append({'node': s['snap_node'], 'dist_along': s['dist_along'], 'pt': s['p_snap']})
        chain.append({'node': v, 'dist_along': line_metric.length, 'pt': Point(osm_G.nodes[v]['mx'], osm_G.nodes[v]['my'])})
        
        for i in range(len(chain) - 1):
            n1, n2 = chain[i]['node'], chain[i+1]['node']
            d1, d2 = chain[i]['dist_along'], chain[i+1]['dist_along']
            
            # #edgecase: Nhiều trạm snap vào cùng 1 tọa độ tuyệt đối -> Bỏ qua cạnh tự loop
            if n1 == n2: continue
            
            segment_length = max(0.0, d2 - d1)
            segment_geom = substring(line_metric, d1, d2)
            
            # Đảm bảo Geometry luôn hợp lệ (Có ít nhất 2 điểm)
            if segment_geom.geom_type == 'Point' or len(segment_geom.coords) < 2:
                segment_geom = LineString([chain[i]['pt'], Point(chain[i]['pt'].x + 0.001, chain[i]['pt'].y)])
                
            geom_wgs = transform(PROJECTOR_TO_WGS84, segment_geom)
            new_data = orig_data.copy()
            new_data['length'] = segment_length
            new_data['geometry'] = geom_wgs.wkt
            osm_G.add_edge(n1, n2, **new_data)

    print("[Tiến trình] MODULE 5.4: Chạy Thuật toán Dijkstra và Ghép nối Continuous Geometry...")
    total_stops = len(stops)
    for idx_u, (u_id, u_data) in enumerate(stops.iterrows()):
        if idx_u % 100 == 0:
            print(f"     [Transfer] Đã quét {idx_u}/{total_stops} trạm...")
            
        u_snap_info = stop_snaps[u_id]
        snap_node_u = u_snap_info['snap_node']
        u_stop_name = stops.loc[u_id, 'stop_name']
        
        # Bắt đầu chạy Dijkstra từ điểm hình chiếu (P_snap) trên cạnh thay vì từ đỉnh cũ
        try:
            lengths, paths = nx.single_source_dijkstra(osm_G, snap_node_u, cutoff=WALK_RADIUS_M, weight='length')
        except:
            continue
            
        for v_id, v_data in stops.iterrows():
            if u_id == v_id: continue
            
            snap_node_v = stop_snaps[v_id]['snap_node']
            if snap_node_v in paths:
                v_stop_name = stops.loc[v_id, 'stop_name']
                # Tổng độ dài = Khoảng cách vuông góc U + Cung đường bị cắt + Khoảng cách vuông góc V
                path_osm_dist = lengths[snap_node_v]
                total_walk_dist = u_snap_info['ortho_dist'] + path_osm_dist + stop_snaps[v_id]['ortho_dist']
                walk_time_sec = total_walk_dist / WALK_SPEED_MPS
                
                osm_path_nodes = paths[snap_node_v]
                path_coords = [u_snap_info['pt_metric']] # Mở đầu bằng tọa độ tuyệt đối Trạm U
                
                # Duyệt qua các điểm trên bản đồ OSM để vá Geometry lại với nhau
                for i in range(len(osm_path_nodes) - 1):
                    curr_n = osm_path_nodes[i]
                    next_n = osm_path_nodes[i+1]
                    
                    edge_data = osm_G.get_edge_data(curr_n, next_n)
                    edge_key = min(edge_data, key=lambda k: float(edge_data[k].get('length', float('inf'))))
                    edata = edge_data[edge_key]
                    
                    if edata and 'geometry' in edata:
                        line_wgs = wkt.loads(edata['geometry'])
                        coords_metric = [PROJECTOR_TO_METRIC(lon, lat) for lon, lat in line_wgs.coords]
                        
                        curr_mx = float(osm_G.nodes[curr_n]['mx'])
                        curr_my = float(osm_G.nodes[curr_n]['my'])
                        
                        dist_to_start = (curr_mx - coords_metric[0][0])**2 + (curr_my - coords_metric[0][1])**2
                        dist_to_end = (curr_mx - coords_metric[-1][0])**2 + (curr_my - coords_metric[-1][1])**2
                        
                        # Fix Geometry Direction (Lật chiều đồ thị vô hướng)
                        if dist_to_start > dist_to_end:
                            coords_metric.reverse()
                            
                        path_coords.extend([Point(x, y) for x, y in coords_metric])
                    else:
                        path_coords.append(Point(osm_G.nodes[next_n]['mx'], osm_G.nodes[next_n]['my']))
                        
                path_coords.append(stop_snaps[v_id]['pt_metric']) # Chốt chặn tọa độ Trạm V
                
                # Loại bỏ các tọa độ nhiễu siêu ngắn (dưới 1cm) để ngăn lỗi LineString bị trùng điểm
                clean_coords = []
                for pt in path_coords:
                    if not clean_coords or pt.distance(clean_coords[-1]) > 0.01: 
                        clean_coords.append(pt)
                
                if len(clean_coords) < 2:
                    clean_coords.append(stop_snaps[v_id]['pt_metric'])
                    
                walk_line_metric = LineString(clean_coords)
                walk_geom_wkt = transform(PROJECTOR_TO_WGS84, walk_line_metric).wkt
                
                u_arrivals = arrivals_by_stop[u_id]
                v_departures = events_by_stop[v_id]
                v_dep_times = [x[0] for x in v_departures]
                
                for a_node in u_arrivals:
                    arr_time = G.nodes[a_node]['time']
                    min_dep_time = arr_time + walk_time_sec
                    
                    idx = bisect.bisect_left(v_dep_times, min_dep_time)
                    if idx < len(v_departures):
                        target_d_node = v_departures[idx][1]
                        transfer_time = v_dep_times[idx] - arr_time
                        
                        G.add_edge(
                            a_node, target_d_node, 
                            type='walk', weight=transfer_time, time=walk_time_sec, 
                            length=total_walk_dist, geometry=walk_geom_wkt,
                            stop_name_u=u_stop_name, stop_name_v=v_stop_name
                        )

    print("="*60)
    print(f"[Tiến trình] HOÀN TẤT! Đồ thị TEG có: {G.number_of_nodes()} đỉnh, {G.number_of_edges()} cạnh.")
    print("="*60)
    
    print("[Tiến trình] Đang lưu dữ liệu ra file Pickle (.pkl)...")
    nx.write_gpickle(G, os.path.join(OUTPUT_DIR, 'berlin_teg_graph.pkl')) if hasattr(nx, 'write_gpickle') else pickle.dump(G, open(os.path.join(OUTPUT_DIR, 'berlin_teg_graph.pkl'), 'wb'))
    print(f"[Tiến trình] Đã lưu file tại: {os.path.join(OUTPUT_DIR, 'berlin_teg_graph.pkl')}")
    
    return G

if __name__ == "__main__":
    build_teg()
