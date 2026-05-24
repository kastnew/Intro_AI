# from fastapi import APIRouter, HTTPException
# from pydantic import BaseModel
# from app.core.graph_manager import graph_manager
# from app.algorithms.a_star import AStarRouter

# router = APIRouter()

# # Schema nhận dữ liệu từ Frontend
# class RouteRequest(BaseModel):
#     start_lat: float
#     start_lon: float
#     target_lat: float
#     target_lon: float
#     departure_time: str

# @router.post("/find-path")
# async def find_optimal_path(request: RouteRequest):
#     if not graph_manager.graph:
#         raise HTTPException(status_code=503, detail="Đồ thị chưa được nạp. Vui lòng đợi.")

#     # 1. Chuyển đổi giờ khởi hành sang giây
#     try:
#         h, m, s = map(int, request.departure_time.split(':'))
#         current_time_sec = h * 3600 + m * 60 + s
#     except ValueError:
#         raise HTTPException(status_code=400, detail="Sai định dạng thời gian. Dùng HH:MM:SS")

#     # 2. Tìm điểm xuất phát (HÀM MỚI CỦA BẠN)
#     start_nodes = graph_manager.indexer.find_nearest_starts(
#         request.start_lat, request.start_lon, current_time_sec
#     )
#     if not start_nodes:
#         raise HTTPException(status_code=404, detail="Không có chuyến tàu nào khởi hành gần bạn lúc này.")

#     # 3. Tìm các trạm đích tiềm năng bán kính 1.5km (HÀM MỚI CỦA BẠN)
#     candidate_targets = graph_manager.indexer.find_candidate_targets(
#         request.target_lat, request.target_lon, radius_meters=1500
#     )
#     if not candidate_targets:
#         raise HTTPException(status_code=404, detail="Khu vực đích đến quá xa bất kỳ trạm tàu nào.")

#     # 4. Chạy thuật toán A* siêu việt (HÀM MỚI CỦA BẠN)
#     router_engine = AStarRouter(graph_manager.graph, graph_manager.indexer)
#     path_details = router_engine.find_path(
#         start_nodes=start_nodes,
#         target_lat=request.target_lat,
#         target_lon=request.target_lon,
#         candidate_targets=candidate_targets
#     )

#     if not path_details:
#         raise HTTPException(status_code=404, detail="Không tìm thấy tuyến đường khả thi.")

#     # 5. Đóng gói kết quả cho Frontend
#     arrival_time_sec = int(path_details[-1].get('arrival_time', 0))
#     total_travel_time_sec = arrival_time_sec - current_time_sec

#     return {
#         "status": "success",
#         "summary": {
#             "departure_time": request.departure_time,
#             "travel_time_minutes": round(total_travel_time_sec / 60, 1),
#             "total_steps": len(path_details)
#         },
#         "path": path_details
#     }
from fastapi import APIRouter, HTTPException
from app.core.graph_manager import graph_manager
from app.algorithms.a_star import AStarRouter

# IMPORT các schemas đã định nghĩa từ models/schemas.py
from app.models.schemas import RouteRequest, StationsResponse

router = APIRouter()

# ==========================================
# ENDPOINT MỚI: LẤY DANH SÁCH ĐỈNH (TRẠM)
# ==========================================
@router.get("/stations", response_model=StationsResponse)
async def get_stations():
    """
    Trả về danh sách tất cả các trạm gốc (duy nhất) để hiển thị lên bản đồ Frontend.
    """
    if not graph_manager.graph:
        raise HTTPException(status_code=503, detail="Đồ thị chưa được nạp. Vui lòng đợi.")
    
    stations_list = graph_manager.get_all_stations()
    
    if not stations_list:
        raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu trạm.")
        
    return {
        "total_stations": len(stations_list),
        "stations": stations_list
    }

# ==========================================
# ENDPOINT CŨ: TÌM ĐƯỜNG ĐI
# ==========================================
@router.post("/find-path")
async def find_optimal_path(request: RouteRequest):
    if not graph_manager.graph:
        raise HTTPException(status_code=503, detail="Đồ thị chưa được nạp. Vui lòng đợi.")

    # 1. Chuyển đổi giờ khởi hành sang giây
    try:
        h, m, s = map(int, request.departure_time.split(':'))
        current_time_sec = h * 3600 + m * 60 + s
    except ValueError:
        raise HTTPException(status_code=400, detail="Sai định dạng thời gian. Dùng HH:MM:SS")

    # 2. Tìm điểm xuất phát
    start_nodes = graph_manager.indexer.find_nearest_starts(
        request.start_lat, request.start_lon, current_time_sec
    )
    if not start_nodes:
        raise HTTPException(status_code=404, detail="Không có chuyến tàu nào khởi hành gần bạn lúc này.")

    # 3. Tìm các trạm đích tiềm năng bán kính 1.5km
    candidate_targets = graph_manager.indexer.find_candidate_targets(
        request.target_lat, request.target_lon, radius_meters=1500
    )
    if not candidate_targets:
        raise HTTPException(status_code=404, detail="Khu vực đích đến quá xa bất kỳ trạm tàu nào.")

    # 4. Chạy thuật toán A* siêu việt
    router_engine = AStarRouter(graph_manager.graph, graph_manager.indexer)
    path_details = router_engine.find_path(
        start_nodes=start_nodes,
        target_lat=request.target_lat,
        target_lon=request.target_lon,
        candidate_targets=candidate_targets
    )

    if not path_details:
        raise HTTPException(status_code=404, detail="Không tìm thấy tuyến đường khả thi.")

    # 5. Đóng gói kết quả cho Frontend
    arrival_time_sec = int(path_details[-1].get('arrival_time', 0))
    total_travel_time_sec = arrival_time_sec - current_time_sec

    return {
        "status": "success",
        "summary": {
            "departure_time": request.departure_time,
            "travel_time_minutes": round(total_travel_time_sec / 60, 1),
            "total_steps": len(path_details)
        },
        "path": path_details
    }