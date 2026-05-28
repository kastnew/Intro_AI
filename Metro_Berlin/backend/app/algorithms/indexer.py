import math
import bisect
from collections import defaultdict
from scipy.spatial import cKDTree
from typing import List, Dict, Tuple, Any, Optional

class GraphIndexer:
    def __init__(self, graph: Any, walk_speed_mps: float = 1.1, max_train_speed_mps: float = 13.88):
        """
        Khởi tạo bộ chỉ mục không gian cho đồ thị TEG.
        walk_speed_mps: Vận tốc đi bộ (m/s). Mặc định 1.1 m/s (~4km/h)
        max_train_speed_mps: Vận tốc tối đa của tàu (m/s) dùng cho Heuristic. Mặc định 13.88 m/s (~50km/h)
        """
        self.G = graph
        self.walk_speed = walk_speed_mps
        self.max_train_speed = max_train_speed_mps
        
        self.stop_coords: Dict[str, Tuple[float, float]] = {}
        self.stop_departures: Dict[str, List[Tuple[float, str]]] = defaultdict(list)
        self.stop_arrivals: Dict[str, List[Tuple[float, str]]] = defaultdict(list)
        
        self.departure_stops_list: List[str] = []
        self.departure_kdtree: Optional[cKDTree] = None
        
        self.all_stops_list: List[str] = []
        self.all_kdtree: Optional[cKDTree] = None
        
        self._build_index()

    def _build_index(self) -> None:
        """Duyệt đồ thị 1 lần để xây dựng các bộ chỉ mục không gian & thời gian (O(V))."""
        dep_coords: Dict[str, Tuple[float, float]] = {} 

        for node_id, data in self.G.nodes(data=True):
            stop_id = data.get('stop_id')
            if not stop_id: continue
            
            lat, lon = data.get('lat'), data.get('lon')
            time_sec = data.get('time', 0)
            node_type = data.get('type')

            if stop_id not in self.stop_coords:
                self.stop_coords[stop_id] = (lat, lon)
            
            if node_type == 'departure':
                self.stop_departures[stop_id].append((time_sec, node_id))
                dep_coords[stop_id] = (lat, lon)
            elif node_type == 'arrival':
                self.stop_arrivals[stop_id].append((time_sec, node_id))
                
        # Sắp xếp lịch khởi hành tại mỗi trạm theo thời gian để dùng binary search
        for stop_id in self.stop_departures:
            self.stop_departures[stop_id].sort()
            
        # Build KDTree cho điểm xuất phát (chỉ chứa các trạm có chuyến đi)
        if dep_coords:
            self.departure_stops_list = list(dep_coords.keys())
            coords_list = [dep_coords[sid] for sid in self.departure_stops_list]
            self.departure_kdtree = cKDTree(coords_list)
            
        # Build KDTree cho tất cả các trạm (để map điểm đích)
        if self.stop_coords:
            self.all_stops_list = list(self.stop_coords.keys())
            all_coords = [self.stop_coords[sid] for sid in self.all_stops_list]
            self.all_kdtree = cKDTree(all_coords)

    def _get_safe_radius_deg(self, lat: float, radius_meters: int) -> float:
        """
        ĐÃ VÁ LỖI: Tính bán kính tìm kiếm (độ) an toàn, bù đắp độ co hẹp của kinh độ theo vĩ độ.
        Đảm bảo cKDTree không bỏ sót các ga ở phía Đông/Tây khi người dùng ở vĩ độ cao (như Berlin).
        """
        lat_rad = math.radians(lat)
        meters_per_deg_lon = 111320.0 * math.cos(lat_rad)
        # Lấy hệ số co hẹp nhỏ nhất để nới rộng vòng tròn tìm kiếm trên không gian Euclidean
        safe_meters_per_deg = min(111320.0, meters_per_deg_lon) 
        return radius_meters / safe_meters_per_deg

    def get_start_nodes(self, lat: float, lon: float, start_time_sec: int, radius_meters: int = 1500) -> List[Dict]:
        if not self.departure_kdtree: return []
        
        # Dùng bán kính an toàn để lấy tập ứng viên
        radius_deg = self._get_safe_radius_deg(lat, radius_meters)
        indices = self.departure_kdtree.query_ball_point((lat, lon), radius_deg)
        
        start_nodes = []
        for idx in indices:
            stop_id = self.departure_stops_list[idx]
            s_lat, s_lon = self.stop_coords[stop_id]
            
            # Lọc lại tập ứng viên một cách chính xác tuyệt đối bằng Haversine bề mặt cầu
            walk_dist = self._haversine(s_lat, s_lon, lat, lon)
            if walk_dist > radius_meters:
                continue
                
            walk_time = int(walk_dist / self.walk_speed)
            arrival_at_station = start_time_sec + walk_time
            
            dep_list = self.stop_departures[stop_id]
            # O(log N) Tìm chuyến tàu sớm nhất có thể bắt được sau khi đi bộ tới
            idx_time = bisect.bisect_left(dep_list, (arrival_at_station, ""))
            if idx_time < len(dep_list):
                time_sec, node_id = dep_list[idx_time]
                start_nodes.append({
                    "node_id": node_id,
                    "time": time_sec,
                    "walk_time_from_origin": walk_time,
                    "dist_meters": walk_dist
                })
        return start_nodes

    def get_target_candidates(self, target_lat: float, target_lon: float, radius_meters: int = 1500) -> List[Dict]:
        if not self.all_kdtree: return []

        radius_deg = self._get_safe_radius_deg(target_lat, radius_meters)
        indices = self.all_kdtree.query_ball_point((target_lat, target_lon), radius_deg)
        
        candidates = []
        for idx in indices:
            stop_id = self.all_stops_list[idx]
            if stop_id in self.stop_arrivals:
                s_lat, s_lon = self.stop_coords[stop_id]
                
                # Lọc chính xác bằng Haversine bề mặt cầu
                walk_dist = self._haversine(s_lat, s_lon, target_lat, target_lon)
                if walk_dist > radius_meters:
                    continue
                    
                candidates.append({
                    "stop_id": stop_id,
                    "walk_time_to_destination": int(walk_dist / self.walk_speed),
                    "dist_meters": walk_dist
                })
        return candidates

    def _haversine(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Tính khoảng cách không gian cong bề mặt Trái Đất [cite: 334-338]"""
        R = 6371000
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi, dlambda = math.radians(lat2-lat1), math.radians(lon2-lon1)
        a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
        return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
    def heuristic_time(self, node_id: str, target_lat: float, target_lon: float) -> float:
        """Hàm Heuristic h(n) đo thời gian bay chim (chim bay) tối thiểu"""
        data = self.G.nodes[node_id]
        lat, lon = data.get('lat'), data.get('lon')
        dist = self._haversine(lat, lon, target_lat, target_lon)
        return dist / self.max_train_speed