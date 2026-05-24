# from pydantic import BaseModel, Field

# class RouteRequest(BaseModel):
#     start_lat: float = Field(..., description="Vĩ độ điểm xuất phát")
#     start_lon: float = Field(..., description="Kinh độ điểm xuất phát")
#     target_lat: float = Field(..., description="Vĩ độ điểm đến")
#     target_lon: float = Field(..., description="Kinh độ điểm đến")
    
#     # Định dạng HH:MM:SS. Mặc định là 08:00 sáng nếu người dùng không truyền lên
#     departure_time: str = Field(default="08:00:00", description="Thời gian khởi hành dự kiến (HH:MM:SS)")
from pydantic import BaseModel, Field
from typing import List

class RouteRequest(BaseModel):
    start_lat: float = Field(..., description="Vĩ độ điểm xuất phát")
    start_lon: float = Field(..., description="Kinh độ điểm xuất phát")
    target_lat: float = Field(..., description="Vĩ độ điểm đến")
    target_lon: float = Field(..., description="Kinh độ điểm đến")
    
    # Định dạng HH:MM:SS. Mặc định là 08:00 sáng nếu người dùng không truyền lên
    departure_time: str = Field(default="08:00:00", description="Thời gian khởi hành dự kiến (HH:MM:SS)")

# ==========================================
# CÁC MODEL MỚI PHỤC VỤ CHỨC NĂNG HIỂN THỊ ĐỈNH
# ==========================================

class StationNode(BaseModel):
    """Cấu trúc dữ liệu của 1 đỉnh (Trạm) trên bản đồ"""
    station_id: str = Field(..., description="Mã định danh gốc của trạm (stop_id)")
    name: str = Field(..., description="Tên nhà ga hoặc mã trạm")
    lat: float = Field(..., description="Vĩ độ (Latitude)")
    lon: float = Field(..., description="Kinh độ (Longitude)")

class StationsResponse(BaseModel):
    """Cấu trúc dữ liệu trả về cho API GET /stations"""
    total_stations: int = Field(..., description="Tổng số lượng trạm trả về")
    stations: List[StationNode] = Field(..., description="Danh sách các trạm vật lý")