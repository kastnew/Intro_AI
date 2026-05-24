# import pickle
# import os
# import time
# from app.algorithms.indexer import GraphIndexer

# class GraphManager:
#     def __init__(self):
#         self.graph = None
#         self.indexer = None

#     def load_graph(self, file_path: str):
#         """
#         Nạp đồ thị từ file .pkl và khởi tạo các bộ chỉ mục (Spatial & Time index).
#         """
#         if not os.path.exists(file_path):
#             raise FileNotFoundError(f"Không tìm thấy file đồ thị tại: {file_path}")

#         start_time = time.time()
#         print(f"--- Đang nạp đồ thị TEG (dung lượng file: {os.path.getsize(file_path) / (1024**2):.2f} MB) ---")
        
#         # Nạp đồ thị vào RAM 
#         with open(file_path, 'rb') as f:
#             self.graph = pickle.load(f)
        
#         end_time = time.time()
#         print(f"Nạp xong đồ thị trong {end_time - start_time:.2f} giây.")
#         print(f"Số lượng Đỉnh: {self.graph.number_of_nodes():,}")
#         print(f"Số lượng Cạnh: {self.graph.number_of_edges():,}")

#         # Khởi tạo Indexer để tìm trạm gần nhất và chuyến tàu nhanh nhất
#         print("Đang xây dựng bộ chỉ mục không gian (KDTree)...")
#         self.indexer = GraphIndexer(self.graph)
#         print("Hệ thống đã sẵn sàng xử lý các truy vấn định tuyến.")

# # Tạo một instance duy nhất để dùng chung trong toàn bộ app
# graph_manager = GraphManager()

import pickle
import os
import time
from app.algorithms.indexer import GraphIndexer

class GraphManager:
    def __init__(self):
        self.graph = None
        self.indexer = None
        # Cache lưu danh sách trạm vật lý duy nhất sau khi lọc
        self.cached_stations = []

    def load_graph(self, file_path: str):
        """
        Nạp đồ thị từ file .pkl và khởi tạo các bộ chỉ mục (Spatial & Time index).
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Không tìm thấy file đồ thị tại: {file_path}")

        start_time = time.time()
        print(f"--- Đang nạp đồ thị TEG (dung lượng file: {os.path.getsize(file_path) / (1024**2):.2f} MB) ---")
        
        # Nạp đồ thị vào RAM 
        with open(file_path, 'rb') as f:
            self.graph = pickle.load(f)
        
        end_time = time.time()
        print(f"Nạp xong đồ thị trong {end_time - start_time:.2f} giây.")
        print(f"Số lượng Đỉnh (TEG): {self.graph.number_of_nodes():,}")
        print(f"Số lượng Cạnh (TEG): {self.graph.number_of_edges():,}")

        # Khởi tạo Indexer để tìm trạm gần nhất và chuyến tàu nhanh nhất
        print("Đang xây dựng bộ chỉ mục không gian (KDTree)...")
        self.indexer = GraphIndexer(self.graph)
        
        # Trích xuất dữ liệu các trạm vật lý dựa trên cấu trúc node thực tế của bạn
        print("Đang gom nhóm và trích xuất danh sách trạm vật lý...")
        self._build_stations_cache()
        
        print("Hệ thống đã sẵn sàng xử lý các truy vấn định tuyến.")

    def _build_stations_cache(self):
        """
        Gom nhóm chuẩn xác: Trích xuất trực tiếp dữ liệu từ cấu trúc node_id 
        (do NetworkX lưu thông tin JSON trực tiếp vào định danh đỉnh).
        """
        if not self.graph:
            return

        unique_stations = {}
        
        for node_obj, data in self.graph.nodes(data=True):
            # Khắc phục lỗi NetworkX rỗng data: Nếu node_obj là dict, ta đọc trực tiếp từ node_obj
            # Nếu node_obj là string/int và data có dữ liệu, ta đọc từ data
            node_data = node_obj if isinstance(node_obj, dict) else data
            
            stop_id = node_data.get('stop_id')
            lat = node_data.get('lat')
            lon = node_data.get('lon')
            
            # Kiểm tra dữ liệu hợp lệ
            if stop_id and lat is not None and lon is not None:
                # Trích xuất mã số nhà ga từ chuỗi "de:11000:900100003::3" -> "Station 900100003"
                parts = str(stop_id).split(':')
                clean_name = f"Station {parts[2]}" if len(parts) >= 3 else f"Station {stop_id}"
                
                station_key = str(stop_id)
                
                if station_key not in unique_stations:
                    unique_stations[station_key] = {
                        "station_id": station_key,
                        "lat": float(lat),
                        "lon": float(lon),
                        "name": clean_name
                    }
        
        self.cached_stations = list(unique_stations.values())
        print(f"-> THÀNH CÔNG: Đã lọc được {len(self.cached_stations):,} điểm trạm gốc từ đồ thị.")

    def get_all_stations(self):
        """
        API Router sẽ gọi hàm này để lấy danh sách trạm đã được tối ưu.
        """
        return self.cached_stations