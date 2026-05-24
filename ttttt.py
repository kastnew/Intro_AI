import math

import bisect

from collections import defaultdict

from scipy.spatial import cKDTree



class GraphIndexer:

    def __init__(self, graph):

        self.G = graph

        self.stop_coords = {}

        self.stop_departures = defaultdict(list)

        self.stop_arrivals = defaultdict(list)

       

        # Danh sách trạm có sự kiện khởi hành

        self.departure_stops_list = []

        self.departure_kdtree = None

       

        # Danh sách tất cả các trạm (dùng cho tìm đích)

        self.all_stops_list = []

        self.all_kdtree = None

       

        self._build_index()



    def _build_index(self):

        """Duyệt đồ thị để xây dựng các bộ chỉ mục riêng biệt."""

        # Tập hợp các tọa độ trạm có sự kiện khởi hành

        dep_coords = {}



        for node_id, data in self.G.nodes(data=True):

            stop_id = data.get('stop_id')

            if not stop_id: continue

           

            lat, lon = data.get('lat'), data.get('lon')

            time_sec = data.get('time', 0)

            node_type = data.get('type')



            if stop_id not in self.stop_coords:

                self.stop_coords[stop_id] = (lat, lon)

           

            # Phân loại sự kiện

            if node_type == 'departure' or str(node_id).startswith('D_'):

                self.stop_departures[stop_id].append((time_sec, node_id))

                # Lưu tọa độ trạm này vào danh sách trạm có thể xuất phát

                if stop_id not in dep_coords:

                    dep_coords[stop_id] = (lat, lon)

           

            elif node_type == 'arrival' or str(node_id).startswith('A_'):

                self.stop_arrivals[stop_id].append((time_sec, node_id))



        # Sắp xếp thời gian

        for s_id in self.stop_departures: self.stop_departures[s_id].sort()

        for s_id in self.stop_arrivals: self.stop_arrivals[s_id].sort()



        # 1. Xây dựng KDTree cho xuất phát (Chỉ chứa trạm có sự kiện D)

        self.departure_stops_list = list(dep_coords.keys())

        dep_coords_list = list(dep_coords.values())

        if dep_coords_list:

            self.departure_kdtree = cKDTree(dep_coords_list)



        # 2. Xây dựng KDTree cho tất cả trạm (Dùng để tìm đích tiềm năng)

        self.all_stops_list = list(self.stop_coords.keys())

        all_coords_list = list(self.stop_coords.values())

        if all_coords_list:

            self.all_kdtree = cKDTree(all_coords_list)



    def find_nearest_starts(self, lat, lon, start_time, window=3600):

        """Tìm các chuyến khởi hành tại trạm gần nhất CÓ sự kiện D."""

        if not self.departure_kdtree: return []



        # Chỉ tìm trong số các trạm thực sự có chuyến khởi hành

        dist, idx = self.departure_kdtree.query((lat, lon))

        stop_id = self.departure_stops_list[idx]

       

        results = []

        departures = self.stop_departures.get(stop_id, [])

        idx_time = bisect.bisect_left(departures, (start_time, ""))

       

        for j in range(idx_time, len(departures)):

            time_sec, node_id = departures[j]

            if time_sec > start_time + window: break

            results.append({

                "node_id": node_id,

                "stop_id": stop_id,

                "time": time_sec,

                "dist_to_user": dist * 111320

            })

        return results



    def find_candidate_targets(self, target_lat, target_lon, radius_meters=1000):

        """Tìm trạm đích trong bán kính (Dùng all_kdtree vì trạm nào cũng có thể đến)."""

        if not self.all_kdtree: return []



        radius_deg = radius_meters / 111320

        indices = self.all_kdtree.query_ball_point((target_lat, target_lon), radius_deg)

       

        candidates = []

        for idx in indices:

            stop_id = self.all_stops_list[idx]

            # Chỉ lấy trạm nếu trạm đó thực sự có sự kiện Đến (Arrival)

            if stop_id in self.stop_arrivals:

                s_lat, s_lon = self.stop_coords[stop_id]

                walk_dist = self._haversine(s_lat, s_lon, target_lat, target_lon)

                candidates.append({

                    "stop_id": stop_id,

                    "walk_time_to_destination": int(walk_dist / 1.1),

                    "dist_meters": walk_dist

                })

        return candidates



    def _haversine(self, lat1, lon1, lat2, lon2):

        R = 6371000

        phi1, phi2 = math.radians(lat1), math.radians(lat2)

        dphi, dlambda = math.radians(lat2-lat1), math.radians(lon2-lon1)

        a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2

        return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1-a))

    def heuristic_time(self, node_id, target_lat, target_lon):

        """Hàm ước lượng thời gian từ một node đến tọa độ đích."""

        node_data = self.G.nodes[node_id]

        dist = self._haversine(node_data['lat'], node_data['lon'], target_lat, target_lon)

        # Giả định 13.88 m/s (~50km/h) để h(n) luôn lạc quan (admissible)

        return dist / 13.88
    



















    import heapq

class AStarRouter:
    def __init__(self, graph, indexer):
        """
        graph: Đồ thị MultiDiGraph (TEG)
        indexer: Đối tượng GraphIndexer đã build xong kdtree
        """
        self.G = graph
        self.indexer = indexer

    def find_path(self, start_nodes, target_lat, target_lon, candidate_targets, max_transfers=5):
        # target_map = {stop_id: walk_time}
        target_map = {c['stop_id']: c['walk_time_to_destination'] for c in candidate_targets}
        
        # open_set: (f_score, transfers, g_score, node_id, last_route_id)
        # Sắp xếp theo: Thời gian đến sớm nhất -> Số lần chuyển tuyến ít nhất
        open_set = [] 
        came_from = {}
        best_scores = {}

        # 1. Khởi tạo điểm xuất phát
        for start_info in start_nodes:
            node_id = start_info['node_id']
            g_score = start_info['time'] 
            
            h_score = self.indexer.heuristic_time(node_id, target_lat, target_lon)
            
            state = (node_id, "")
            best_scores[state] = g_score
            # Khởi tạo came_from với state làm key
            came_from[state] = {'parent_state': None}
            
            # Thêm transfers vào vị trí thứ 2 để ưu tiên
            heapq.heappush(open_set, (g_score + h_score, 0, g_score, node_id, ""))

        target_reached_state = None
        final_walk_time = 0

        while open_set:
            current_f, transfers, current_g, current, last_route = heapq.heappop(open_set)
            current_state = (current, last_route)

            curr_data = self.G.nodes[current]
            curr_stop = curr_data.get('stop_id')

            # --- ĐIỀU KIỆN DỪNG ---
            if curr_stop in target_map and curr_data.get('type') == 'arrival':
                target_reached_state = current_state
                final_walk_time = target_map[curr_stop]
                break

            if current_g > best_scores.get(current_state, float('inf')):
                continue

            for neighbor in self.G.successors(current):
                edge_data = self.G[current][neighbor][0]
                edge_type = edge_data.get('type')
                
                raw_route = edge_data.get('route_id') or edge_data.get('route_type')
                route_id = str(raw_route) if raw_route is not None else ""
                
                # --- LOGIC CHUYỂN TUYẾN ---
                new_transfers = transfers
                new_route = last_route
                
                if edge_type == 'ride':
                    if last_route != "" and last_route != route_id:
                        new_transfers += 1
                    new_route = route_id
                elif edge_type == 'walk':
                    new_route = ""
                
                if new_transfers > max_transfers:
                    continue

                # --- CHI PHÍ THỜI GIAN (G-SCORE) ---
                travel_time = self.G.nodes[neighbor]['time'] - self.G.nodes[current]['time']
                new_g = current_g + travel_time
                
                neighbor_state = (neighbor, new_route)
                
                if new_g < best_scores.get(neighbor_state, float('inf')):
                    best_scores[neighbor_state] = new_g
                    
                    came_from[neighbor_state] = {
                        'parent_state': current_state,
                        'type': edge_type,
                        'route': new_route if edge_type == 'ride' else last_route,
                        'transfers': new_transfers,
                        'distance': edge_data.get('length', 0),
                        'geometry': edge_data.get('geometry') # <--- BẠN PHẢI THÊM DÒNG NÀY ĐỂ VẼ BẢN ĐỒ
                    }
                    
                    h_score = self.indexer.heuristic_time(neighbor, target_lat, target_lon)
                    heapq.heappush(open_set, (new_g + h_score, new_transfers, new_g, neighbor, new_route))

        if not target_reached_state:
            return None

        return self._reconstruct_path(came_from, target_reached_state, final_walk_time)

    def _reconstruct_path(self, came_from, last_state, walk_to_dest_sec):
        path = []
        curr_state = last_state
        last_node = last_state[0]
        
        # 1. Chặng đi bộ cuối cùng
        if walk_to_dest_sec > 0:
            arr_time = self.G.nodes[last_node]['time']
            dist_to_dest = walk_to_dest_sec * 1.1 
            path.append({
                'type': 'walk_to_destination',
                'duration_mins': max(1, walk_to_dest_sec // 60),
                'distance_meters': dist_to_dest,
                'start_time': arr_time,                      # Thêm start_time
                'end_time': arr_time + walk_to_dest_sec,     # Thêm end_time (thay cho arrival_time cũ)
                'route': None,
                'geometry': None
            })

        # 2. Truy vết qua State
        while curr_state in came_from:
            data = came_from[curr_state]
            parent_state = data['parent_state']
            
            if parent_state is None: 
                break
                
            curr_node = curr_state[0]
            parent_node = parent_state[0]
            
            start_t = self.G.nodes[parent_node]['time']
            end_t = self.G.nodes[curr_node]['time']
            
            path.append({
                'from_node': parent_node,
                'to_node': curr_node,
                'type': data['type'],
                'route': data['route'],
                'distance_meters': data.get('distance', 0),
                'duration_mins': max(0, (end_t - start_t) // 60),
                'start_time': start_t,     # Thêm start_time
                'end_time': end_t,         # Thêm end_time (thay cho arrival_time cũ)
                'geometry': data.get('geometry')
            })
            curr_state = parent_state
            
        path.reverse()
        return path