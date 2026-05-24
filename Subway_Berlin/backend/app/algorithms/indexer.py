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

    def find_nearest_starts(self, lat, lon, start_time, max_walk_meters=1000, window=3600):
        """
        Tìm kiếm tối đa 5 ga trong bán kính 1km.
        Lọc các chuyến tàu có thời gian khởi hành (time_sec) thỏa mản:
        - Khởi hành >= Thời gian chọn + Thời gian đi bộ đến ga
        - Khởi hành <= Thời gian chọn + 1 giờ (3600 giây)
        """
        if not self.departure_kdtree: 
            return []

        # Bước 1: Quét trước 15 trạm gần nhất theo tọa độ phẳng bằng KDTree để làm ứng viên
        k_search = min(15, len(self.departure_stops_list))
        dists, indices = self.departure_kdtree.query((lat, lon), k=k_search)
        
        if k_search == 1:
            indices = [indices]

        results = []
        valid_stops_count = 0

        # Bước 2: Duyệt qua các trạm ứng viên
        for idx in indices:
            # Nếu đã tìm đủ 5 ga hợp lệ nằm trong bán kính thực tế thì dừng lại
            if valid_stops_count >= 5:
                break

            stop_id = self.departure_stops_list[idx]
            s_lat, s_lon = self.stop_coords[stop_id]
            
            # Tính khoảng cách thực tế bằng Haversine (đơn vị: mét)
            walk_dist = self._haversine(lat, lon, s_lat, s_lon)
            
            # Điều kiện lọc bán kính thực tế 1km
            if walk_dist > max_walk_meters:
                continue
            
            # Ghi nhận thêm 1 ga hợp lệ nằm trong bán kính 1km
            valid_stops_count += 1
            
            # Tính thời gian đi bộ ra ga (vận tốc 1.1 m/s)
            walk_time_sec = int(walk_dist / 1.1)
            
            # ĐIỀU KIỆN 2: Thời gian tàu chạy phải >= Thời gian người đó chọn + Thời gian đi bộ ra ga
            earliest_board_time = start_time + walk_time_sec
            
            departures = self.stop_departures.get(stop_id, [])
            
            # Dùng tìm kiếm nhị phân để nhảy nhanh tới chuyến tàu thỏa mãn Điều kiện 2
            idx_time = bisect.bisect_left(departures, (earliest_board_time, ""))
            
            # Thu thập các chuyến tàu của ga này
            for j in range(idx_time, len(departures)):
                time_sec, node_id = departures[j]
                
                # ĐIỀU KIỆN 1: Thời gian tàu chạy phải <= Thời gian người đó chọn + 3600 giây (1 tiếng)
                if time_sec > start_time + window: 
                    break  # Vì danh sách đã sort theo thời gian, các chuyến sau chắc chắn sẽ quá giờ nên break luôn
                
                results.append({
                    "node_id": node_id,
                    "stop_id": stop_id,
                    "time": time_sec,
                    "walk_time_from_origin": walk_time_sec,
                    "dist_to_user": round(walk_dist, 2)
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