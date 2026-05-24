import heapq

class AStarRouter:
    def __init__(self, graph, indexer):
        """
        graph: Đồ thị MultiDiGraph (TEG)
        indexer: Đối tượng GraphIndexer đã build xong kdtree
        """
        self.G = graph
        self.indexer = indexer

    def find_path(self, start_nodes, target_lat, target_lon, candidate_targets, 
                  max_transfers=5, max_wait_limit=3600, 
                  disabled_node_names=None, disabled_edges=None):
        
        # Chuyển tên đỉnh cấm về dạng set để tìm kiếm nhanh O(1)
        disabled_node_names = set(disabled_node_names) if disabled_node_names else set()
        
        # Chuyển danh sách cạnh cấm về dạng set của tuple: {("Ga A", "Ga B")}
        forbidden_edges = set()
        if disabled_edges:
            for edge in disabled_edges:
                if len(edge) == 2:
                    forbidden_edges.add((edge[0], edge[1]))

        target_map = {c['stop_id']: c['walk_time_to_destination'] for c in candidate_targets}
        
        open_set = [] 
        came_from = {}
        best_scores = {}  # best_scores[node_id] = list of dict
        start_origin_map = {} 

        # 1. Khởi tạo điểm xuất phát
        for start_info in start_nodes:
            node_id = start_info['node_id']
            g_score = start_info['time'] 
            h_score = self.indexer.heuristic_time(node_id, target_lat, target_lon)
            init_wait = 0 
            
            best_scores[node_id] = [{
                'g_score': g_score,
                'last_route': "",
                'transfers': 0,
                'wait': init_wait
            }]
            
            state_key = (node_id, "", init_wait, 0)
            came_from[state_key] = {'parent_state': None}
            
            start_origin_map[node_id] = start_info
            heapq.heappush(open_set, (g_score + h_score, 0, g_score, init_wait, node_id, ""))

        target_reached_state = None
        final_walk_time = 0

        while open_set:
            current_f, transfers, current_g, current_wait, current, last_route = heapq.heappop(open_set)
            current_state_key = (current, last_route, current_wait, transfers)
            
            # 🛑 1. CHẶN TRÊN: Nếu trạng thái này đã vượt quá số lần chuyển tuyến -> Loại ngay
            if transfers > max_transfers:
                continue

            curr_data = self.G.nodes[current]
            curr_stop = curr_data.get('stop_id')
            
            # ĐÃ SỬA LỖI: Sử dụng curr_data thay vì biến chưa định nghĩa current_node_data
            current_node_name = curr_data.get('name') or curr_data.get('stop_name') or ""

            # --- ĐIỀU KIỆN DỪNG ---
            if curr_stop in target_map and curr_data.get('type') == 'arrival':
                target_reached_state = current_state_key
                final_walk_time = target_map[curr_stop]
                break


            for neighbor in self.G.successors(current):
                neighbor_data = self.G.nodes[neighbor]
                neighbor_node_name = neighbor_data.get('name') or neighbor_data.get('stop_name') or ""
                
                # 🛑 2.1 KIỂM TRA CHẶN ĐỈNH THEO TÊN
                if neighbor_node_name in disabled_node_names:
                    continue
                
                # 🛑 2.2 KIỂM TRA CHẶN CẠNH THEO CẶP TÊN GA
                if (current_node_name, neighbor_node_name) in forbidden_edges:
                    continue

                for key, edge_data in self.G[current][neighbor].items():
                    edge_type = edge_data.get('type')
                    
                    raw_route = edge_data.get('route_id') or edge_data.get('route_type')
                    route_id = str(raw_route) if raw_route is not None else ""
                    
                    # --- LOGIC CHUYỂN TUYẾN CHUẨN ---
                    new_transfers = transfers
                    new_route = last_route
                    
                    if edge_type == 'ride':
                        new_route = route_id
                    elif edge_type == 'walk':
                        new_transfers += 1
                        new_route = ""  
                    
                    # 🛑 2.3 CHẶN DƯỚI: Kiểm tra lượt chuyển tuyến của chặng kế tiếp
                    if new_transfers > max_transfers:
                        continue

                    # Chi phí thời gian
                    travel_time = neighbor_data['time'] - curr_data['time']
                    
                    # Tính toán thời gian chờ
                    new_wait = current_wait
                    if edge_type == 'wait' or edge_type == 'dwell':
                        new_wait += travel_time

                    if new_wait > max_wait_limit:
                        continue

                    new_g = current_g + travel_time
                    
                    # 🛠️ KIỂM TRA TỐI ƯU Pareto nghiêm ngặt trước khi PUSH vào Heap cho nút NEIGHBOR
                    should_skip = False
                    if neighbor in best_scores:
                        for past in best_scores[neighbor]:
                            if past['g_score'] <= new_g and past['transfers'] <= new_transfers:
                                should_skip = True
                                break
                    
                    if should_skip:
                        continue

                    # Cập nhật thông tin vào bộ lưu trữ dạng cấu trúc Node
                    if neighbor not in best_scores:
                        best_scores[neighbor] = []
                    
                    best_scores[neighbor].append({
                        'g_score': new_g,
                        'last_route': new_route,
                        'transfers': new_transfers,
                        'wait': new_wait
                    })

                    neighbor_state_key = (neighbor, new_route, new_wait, new_transfers)
                    
                    came_from[neighbor_state_key] = {
                        'parent_state': current_state_key,
                        'type': edge_type,
                        'route': new_route if edge_type == 'ride' else last_route,
                        'transfers': new_transfers,
                        'distance': edge_data.get('length', 0),
                        'geometry': edge_data.get('geometry')
                    }
                    
                    h_score = self.indexer.heuristic_time(neighbor, target_lat, target_lon)
                    heapq.heappush(open_set, (new_g + h_score, new_transfers, new_g, new_wait, neighbor, new_route))

        if not target_reached_state:
            return None

        return self._reconstruct_path(came_from, target_reached_state, final_walk_time, start_origin_map)

    def _reconstruct_path(self, came_from, last_state, walk_to_dest_sec, start_origin_map):
        path = []
        curr_state = last_state
        last_node = last_state[0]
        
        if walk_to_dest_sec > 0:
            arr_time = self.G.nodes[last_node]['time']
            dist_to_dest = walk_to_dest_sec * 1.1 
            path.append({
                'type': 'walk_to_destination',
                'duration_mins': max(1, walk_to_dest_sec // 60),
                'distance_meters': round(dist_to_dest, 2),
                'start_time': arr_time,                      
                'end_time': arr_time + walk_to_dest_sec,     
                'route': None,
                'geometry': None
            })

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
                'distance_meters': round(data.get('distance', 0), 2),
                'duration_mins': max(0, (end_t - start_t) // 60),
                'start_time': start_t,     
                'end_time': end_t,         
                'geometry': data.get('geometry')
            })
            curr_state = parent_state
            
        first_node = curr_state[0]
        if first_node in start_origin_map:
            start_info = start_origin_map[first_node]
            walk_from_origin_sec = start_info.get('walk_time_from_origin', 0)
            
            if walk_from_origin_sec > 0:
                dep_time = self.G.nodes[first_node]['time']
                path.append({
                    'type': 'walk_from_origin',
                    'duration_mins': max(1, walk_from_origin_sec // 60),
                    'distance_meters': round(walk_from_origin_sec * 1.1, 2),
                    'start_time': dep_time - walk_from_origin_sec,
                    'end_time': dep_time,
                    'route': None,
                    'geometry': None
                })

        path.reverse()
        return path



# import heapq

# class AStarRouter:
#     def __init__(self, graph, indexer):
#         """
#         graph: Đồ thị MultiDiGraph (TEG)
#         indexer: Đối tượng GraphIndexer đã build xong kdtree
#         """
#         self.G = graph
#         self.indexer = indexer

#     def find_path(self, start_nodes, target_lat, target_lon, candidate_targets, 
#                   max_transfers=5, max_wait_limit=3600, 
#                   disabled_node_names=None, disabled_edges=None):
        
#         # Chuyển tên đỉnh cấm về dạng set để tìm kiếm nhanh O(1)
#         disabled_node_names = set(disabled_node_names) if disabled_node_names else set()
        
#         # Chuyển danh sách cạnh cấm về dạng set của tuple: {("Ga A", "Ga B"), ("Ga C", "Ga D")}
#         forbidden_edges = set()
#         if disabled_edges:
#             for edge in disabled_edges:
#                 if len(edge) == 2:
#                     forbidden_edges.add((edge[0], edge[1]))

#         # target_map = {stop_id: walk_time}
#         target_map = {c['stop_id']: c['walk_time_to_destination'] for c in candidate_targets}
        
#         # open_set: (f_score, transfers, g_score, total_wait, node_id, last_route_id)
#         # Sắp xếp theo: Thời gian đến sớm nhất -> Số lần chuyển tuyến ít nhất
#         open_set = [] 
#         came_from = {}
#         best_scores = {}
        
#         start_origin_map = {} 

#         # 1. Khởi tạo điểm xuất phát
#         for start_info in start_nodes:
#             node_id = start_info['node_id']
#             g_score = start_info['time'] 
            
#             h_score = self.indexer.heuristic_time(node_id, target_lat, target_lon)
            
#             # Khởi tạo tổng thời gian chờ ban đầu tại ga xuất phát bằng 0
#             init_wait = 0 
#             state = (node_id, "", init_wait)
            
#             best_scores[state] = g_score
#             came_from[state] = {'parent_state': None}
            
#             start_origin_map[node_id] = start_info
            
#             # Thêm init_wait vào tuple lưu trong open_set
#             heapq.heappush(open_set, (g_score + h_score, 0, g_score, init_wait, node_id, ""))

#         target_reached_state = None
#         final_walk_time = 0

#         while open_set:
#             current_f, transfers, current_g, current_wait, current, last_route = heapq.heappop(open_set)
#             current_state = (current, last_route, current_wait)
            
#             # Lấy thông tin của đỉnh hiện tại (Gốc của cạnh)
#             current_node_data = self.G.nodes[current]
#             current_node_name = current_node_data.get('name') or current_node_data.get('stop_name') or ""

#             curr_data = self.G.nodes[current]
#             curr_stop = curr_data.get('stop_id')

#             # --- ĐIỀU KIỆN DỪNG ---
#             if curr_stop in target_map and curr_data.get('type') == 'arrival':
#                 target_reached_state = current_state
#                 final_walk_time = target_map[curr_stop]
#                 break

#             if current_g > best_scores.get(current_state, float('inf')):
#                 continue

#             for neighbor in self.G.successors(current):

#                 neighbor_data = self.G.nodes[neighbor]
#                 # Lấy tên của đỉnh kế tiếp (Đích của cạnh)
#                 neighbor_node_name = neighbor_data.get('name') or neighbor_data.get('stop_name') or ""
                
#                 # 🛑 2.1 KIỂM TRA CHẶN ĐỈNH THEO TÊN
#                 # Nếu tên của đỉnh tiếp theo nằm trong danh sách cấm -> Bỏ qua
#                 if neighbor_node_name in disabled_node_names:
#                     continue

#                 # 🛑 2.2 KIỂM TRA CHẶN CẠNH THEO CẶP (TÊN ĐẦU -> TÊN CUỐI)
#                 # Nếu cặp (Tên đỉnh hiện tại, Tên đỉnh kế tiếp) nằm trong danh sách cạnh cấm -> Bỏ qua
#                 if (current_node_name, neighbor_node_name) in forbidden_edges:
#                     continue

#                 edge_data = next(iter(self.G[current][neighbor].values()))
#                 edge_type = edge_data.get('type')
                
#                 raw_route = edge_data.get('route_id') or edge_data.get('route_type')
#                 route_id = str(raw_route) if raw_route is not None else ""
                
#                # --- LOGIC CHUYỂN TUYẾN: CHỈ TÍNH KHI ĐI VÀO CẠNH WALK ---
#                 new_transfers = transfers
#                 new_route = last_route
                
#                 # 1. Cập nhật tuyến đang đi nếu là cạnh ride
#                 if edge_type == 'ride':
#                     new_route = route_id
                
#                 # 2. CHỈ tăng số lần chuyển tuyến khi hành khách phải đi bộ đổi ga (cạnh walk)
#                 elif edge_type == 'walk':
#                     new_transfers += 1
#                     new_route = ""  # Reset tuyến sau khi đi bộ sang ga mới
                
#                 # 3. Chặn nếu vượt quá số lần chuyển tuyến cho phép
#                 if new_transfers > max_transfers:
#                     continue

#                 # --- CHI PHÍ THỜI GIAN (G-SCORE) ---
#                 travel_time = self.G.nodes[neighbor]['time'] - self.G.nodes[current]['time']
                
#                 # --- TÍNH TOÁN & KIỂM TRA THỜI GIAN CHỜ TÀU (WAIT TIME) ---
#                 new_wait = current_wait
#                 # Nếu đi qua cạnh chờ (wait) hoặc cạnh đỗ bến (dwell), tích lũy thời gian chờ vào hành trình
#                 if edge_type == 'wait' or edge_type == 'dwell':
#                     new_wait += travel_time

#                 # ĐIỀU KIỆN CHẶN: Nếu tổng thời gian chờ vượt quá giới hạn (mặc định 3600s = 1 tiếng), bỏ qua đỉnh này
#                 if new_wait > max_wait_limit:
#                     continue

#                 new_g = current_g + travel_time
                
#                 neighbor_state = (neighbor, new_route, new_wait)
                
#                 if new_g < best_scores.get(neighbor_state, float('inf')):
#                     best_scores[neighbor_state] = new_g
                    
#                     came_from[neighbor_state] = {
#                         'parent_state': current_state,
#                         'type': edge_type,
#                         'route': new_route if edge_type == 'ride' else last_route,
#                         'transfers': new_transfers,
#                         'distance': edge_data.get('length', 0),
#                         'geometry': edge_data.get('geometry')
#                     }
                    
#                     h_score = self.indexer.heuristic_time(neighbor, target_lat, target_lon)
#                     # Đẩy trạng thái mới kèm tổng thời gian chờ mới vào hàng đợi ưu tiên
#                     heapq.heappush(open_set, (new_g + h_score, new_transfers, new_g, new_wait, neighbor, new_route))

#         if not target_reached_state:
#             return None

#         return self._reconstruct_path(came_from, target_reached_state, final_walk_time, start_origin_map)

#     def _reconstruct_path(self, came_from, last_state, walk_to_dest_sec, start_origin_map):
#         path = []
#         curr_state = last_state
#         last_node = last_state[0]
        
#         # 1. Chặng đi bộ cuối cùng
#         if walk_to_dest_sec > 0:
#             arr_time = self.G.nodes[last_node]['time']
#             dist_to_dest = walk_to_dest_sec * 1.1 
#             path.append({
#                 'type': 'walk_to_destination',
#                 'duration_mins': max(1, walk_to_dest_sec // 60),
#                 'distance_meters': round(dist_to_dest, 2),
#                 'start_time': arr_time,                      
#                 'end_time': arr_time + walk_to_dest_sec,     
#                 'route': None,
#                 'geometry': None
#             })

#         # 2. Truy vết qua State
#         while curr_state in came_from:
#             data = came_from[curr_state]
#             parent_state = data['parent_state']
            
#             if parent_state is None: 
#                 break
                
#             curr_node = curr_state[0]
#             parent_node = parent_state[0]
            
#             start_t = self.G.nodes[parent_node]['time']
#             end_t = self.G.nodes[curr_node]['time']
            
#             path.append({
#                 'from_node': parent_node,
#                 'to_node': curr_node,
#                 'type': data['type'],
#                 'route': data['route'],
#                 'distance_meters': round(data.get('distance', 0), 2),
#                 'duration_mins': max(0, (end_t - start_t) // 60),
#                 'start_time': start_t,     
#                 'end_time': end_t,         
#                 'geometry': data.get('geometry')
#             })
#             curr_state = parent_state
            
#         # 3. Chặng đi bộ đầu tiên (Walk from Origin)
#         first_node = curr_state[0]
#         if first_node in start_origin_map:
#             start_info = start_origin_map[first_node]
#             walk_from_origin_sec = start_info.get('walk_time_from_origin', 0)
            
#             if walk_from_origin_sec > 0:
#                 dep_time = self.G.nodes[first_node]['time']
#                 path.append({
#                     'type': 'walk_from_origin',
#                     'duration_mins': max(1, walk_from_origin_sec // 60),
#                     'distance_meters': round(walk_from_origin_sec * 1.1, 2),
#                     'start_time': dep_time - walk_from_origin_sec,
#                     'end_time': dep_time,
#                     'route': None,
#                     'geometry': None
#                 })

#         path.reverse()
#         return path

