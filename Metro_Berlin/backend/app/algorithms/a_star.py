import heapq
import itertools
from typing import List, Dict, Optional, Set, Tuple, Any

class AStarRouter:
    def __init__(self, graph: Any, indexer: Any):
        """
        graph: Đồ thị MultiDiGraph (TEG)
        indexer: Đối tượng GraphIndexer đã build xong kdtree
        """
        self.G = graph
        self.indexer = indexer

    def find_path(self, start_nodes: List[Dict], target_lat: float, target_lon: float, 
                  candidate_targets: List[Dict], max_transfers: int = 5, 
                  max_wait_limit: int = 3600, disabled_node_names: Optional[List[str]] = None, 
                  disabled_edges: Optional[List[Tuple[str, str]]] = None):
        
        # 1. Chuẩn hóa dữ liệu đầu vào O(1) Look-up
        disabled_nodes: Set[str] = set(disabled_node_names or [])
        forbidden_edges: Set[Tuple[str, str]] = set((e[0], e[1]) for e in (disabled_edges or []) if len(e) == 2)
        target_map: Dict[str, float] = {c['stop_id']: c['walk_time_to_destination'] for c in candidate_targets}
        
        open_set = [] 
        tie_breaker = itertools.count()  # Bộ đếm sinh ID duy nhất tránh lỗi TypeError khi so sánh string/None
        
        came_from = {}
        best_scores = {}  # Lưu trữ danh sách trạng thái Pareto tại mỗi đỉnh
        start_origin_map = {} 

        # 2. Khởi tạo các điểm xuất phát
        for start_info in start_nodes:
            node_id = start_info['node_id']
            g_score = start_info['time'] 
            h_score = self.indexer.heuristic_time(node_id, target_lat, target_lon)
            init_wait = 0 
            
            best_scores[node_id] = [{
                'g_score': g_score,
                'transfers': 0,
                'wait': init_wait
            }]
            
            state_key = (node_id, "", init_wait, 0)
            came_from[state_key] = {'parent_state': None}
            start_origin_map[node_id] = start_info
            
            # Cấu trúc Tuple an toàn: (f, counter, transfers, g, wait, node_id, last_route)
            heapq.heappush(open_set, (g_score + h_score, next(tie_breaker), 0, g_score, init_wait, node_id, ""))

        target_reached_state = None
        final_walk_time = 0

        # 3. Vòng lặp tìm kiếm chính
        while open_set:
            current_f, _, transfers, current_g, current_wait, current, last_route = heapq.heappop(open_set)
            current_state_key = (current, last_route, current_wait, transfers)
            
            if transfers > max_transfers:
                continue

            curr_data = self.G.nodes[current]
            curr_stop = curr_data.get('stop_id')
            current_node_name = curr_data.get('name') or curr_data.get('stop_name') or ""

            # --- ĐIỀU KIỆN DỪNG SỚM (Early Exit) ---
            if curr_stop in target_map and curr_data.get('type') == 'arrival':
                target_reached_state = current_state_key
                final_walk_time = target_map[curr_stop]
                break

            # --- KIỂM TRA PARETO ĐỈNH HIỆN TẠI ---
            # Nếu có trạng thái cũ tốt hơn (cùng hoặc ít thời gian hơn, chuyển tuyến ít hơn) -> Bỏ qua
            if any(past['g_score'] <= current_g and past['transfers'] <= transfers 
                   for past in best_scores.get(current, []) if past != {'g_score': current_g, 'transfers': transfers, 'wait': current_wait}):
                continue

            # 4. Duyệt các lân cận (Neighbors)
            for neighbor in self.G.successors(current):
                neighbor_data = self.G.nodes[neighbor]
                neighbor_node_name = neighbor_data.get('name') or neighbor_data.get('stop_name') or ""
                
                # Chặn đỉnh/cạnh
                if neighbor_node_name in disabled_nodes or (current_node_name, neighbor_node_name) in forbidden_edges:
                    continue

                for key, edge_data in self.G[current][neighbor].items():
                    edge_type = edge_data.get('type')
                    route_id = str(edge_data.get('route_id') or edge_data.get('route_type') or "")
                    
                    new_transfers = transfers
                    new_route = last_route
                    
                    # Logic cập nhật tuyến và số lần chuyển tàu
                    if edge_type == 'ride':
                        new_route = route_id
                    elif edge_type == 'walk':
                        new_transfers += 1
                        new_route = ""  
                    
                    if new_transfers > max_transfers:
                        continue

                    # Tính chi phí thời gian
                    travel_time = neighbor_data['time'] - curr_data['time']
                    new_wait = current_wait
                    
                    if edge_type in ('wait', 'dwell'):
                        new_wait += travel_time

                    if new_wait > max_wait_limit:
                        continue

                    new_g = current_g + travel_time
                    
                    # --- KIỂM TRA PARETO CHO NEIGHBOR TRƯỚC KHI PUSH ---
                    if neighbor not in best_scores:
                        best_scores[neighbor] = []
                        
                    is_dominated = any(past['g_score'] <= new_g and past['transfers'] <= new_transfers 
                                       for past in best_scores[neighbor])
                    
                    if not is_dominated:
                        best_scores[neighbor].append({
                            'g_score': new_g,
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
                        heapq.heappush(open_set, (new_g + h_score, next(tie_breaker), new_transfers, new_g, new_wait, neighbor, new_route))

        if not target_reached_state:
            return None

        return self._reconstruct_path(came_from, target_reached_state, final_walk_time, start_origin_map)

    def _reconstruct_path(self, came_from: Dict, last_state: Tuple, walk_to_dest_sec: float, start_origin_map: Dict) -> List[Dict]:
        """Phục hồi và format lại mảng lộ trình đi."""
        path = []
        curr_state = last_state
        
        if walk_to_dest_sec > 0:
            arr_time = self.G.nodes[last_state[0]]['time']
            path.append({
                'type': 'walk_to_destination',
                'duration_mins': max(1, walk_to_dest_sec // 60),
                'distance_meters': round(walk_to_dest_sec * 1.1, 2),
                'start_time': arr_time,                      
                'end_time': arr_time + walk_to_dest_sec,     
                'route': None,
                'geometry': None
            })

        while curr_state in came_from and came_from[curr_state]['parent_state'] is not None:
            data = came_from[curr_state]
            parent_state = data['parent_state']
            
            curr_node, parent_node = curr_state[0], parent_state[0]
            start_t, end_t = self.G.nodes[parent_node]['time'], self.G.nodes[curr_node]['time']
            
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
            walk_from_origin_sec = start_origin_map[first_node].get('walk_time_from_origin', 0)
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