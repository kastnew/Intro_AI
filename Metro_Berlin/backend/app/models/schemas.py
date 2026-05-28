from pydantic import BaseModel, Field
from typing import List, Optional, Any

class RouteRequest(BaseModel):
    # Tọa độ GPS thực tế của người dùng
    start_lat: float = Field(..., description="Vĩ độ điểm xuất phát", example=52.5200)
    start_lon: float = Field(..., description="Kinh độ điểm xuất phát", example=13.4050)
    end_lat: float = Field(..., description="Vĩ độ điểm đích", example=52.5300)
    end_lon: float = Field(..., description="Kinh độ điểm đích", example=13.4150)
    
    # Thời gian khởi hành quy đổi thành giây kể từ nửa đêm
    start_time_sec: int = Field(..., description="Thời gian xuất phát (số giây tính từ 00:00:00)", example=28800)
    
    # Ràng buộc điều khiển hành trình
    max_transfers: Optional[int] = Field(5, description="Số lần chuyển trạm tối đa cho phép")
    max_wait_limit: Optional[int] = Field(3600, description="Giới hạn tổng thời gian chờ tàu và đổi tuyến (giây)")
    
    # Các tham số phục vụ tính năng khóa trạm / tuyến đường
    disabled_node_names: Optional[List[str]] = Field(default_factory=list, description="Danh sách tên các ga bị khóa không cho đi qua")
    disabled_edges: Optional[List[List[str]]] = Field(default_factory=list, description="Danh sách các đoạn giữa 2 ga liên tiếp bị khóa, ví dụ: [['Ga A', 'Ga B']]")

class RouteSummary(BaseModel):
    total_time_mins: float = Field(..., description="Tổng thời gian toàn bộ hành trình (phút)")
    total_time_secs: int = Field(..., description="Tổng thời gian toàn bộ hành trình (giây)")
    total_distance_meters: float = Field(..., description="Tổng quãng đường dịch chuyển (mét)")
    total_transfers: int = Field(..., description="Tổng số lần chuyển trạm thực tế")
    total_wait_walk_seconds: int = Field(..., description="Tổng thời gian hành khách phải chờ tàu hoặc đi bộ (giây)")

class RouteSegment(BaseModel):
    from_node: Optional[str] = Field(None, description="Mã đỉnh bắt đầu chặng trong đồ thị TEG")
    to_node: Optional[str] = Field(None, description="Mã đỉnh kết thúc chặng trong đồ thị TEG")
    type: str = Field(..., description="Loại chặng dịch chuyển: ride, walk, wait, dwell, walk_from_origin, walk_to_destination")
    route: Optional[str] = Field(None, description="Mã tuyến tàu hoặc phương tiện (nếu có)")
    distance_meters: float = Field(..., description="Quãng đường di chuyển của chặng này (mét)")
    duration_mins: float = Field(..., description="Thời gian thực hiện chặng này (phút)")
    start_time: int = Field(..., description="Thời điểm bắt đầu chặng (giây kể từ nửa đêm)")
    end_time: int = Field(..., description="Thời điểm kết thúc chặng (giây kể từ nửa đêm)")
    geometry: Optional[Any] = Field(None, description="Dữ liệu không gian (WKT / LineString)")
    from_coords: Optional[List[float]] = Field(None, description="[lat, lon] điểm bắt đầu")
    to_coords: Optional[List[float]] = Field(None, description="[lat, lon] điểm kết thúc")

class RouteResponse(BaseModel):
    status: str = "success"
    summary: RouteSummary = Field(..., description="Thông tin tổng quan của hành trình tối ưu")
    segments: List[RouteSegment] = Field(..., description="Danh sách chi tiết từng chặng phân rã theo chuỗi thời gian")