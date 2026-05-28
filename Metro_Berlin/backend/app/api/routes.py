from fastapi import APIRouter, HTTPException, status
from typing import List, Tuple

from app.models.schemas import RouteRequest, RouteResponse, RouteSummary, RouteSegment
from app.core.graph_manager import graph_manager
from app.algorithms.a_star import AStarRouter

router = APIRouter()

@router.post("/v1/find-path", response_model=RouteResponse, summary="Tìm kiếm lộ trình tàu điện ngầm tối ưu")
def find_optimal_path(payload: RouteRequest):
    # 1. Bảo vệ hệ thống: Kiểm tra đồ thị TEG nặng 1.3GB đã được nạp xong vào RAM chưa
    if graph_manager.graph is None or graph_manager.indexer is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Hệ thống đang khởi tạo cấu trúc đồ thị mạng lưới Metro, vui lòng thử lại sau ít phút."
        )

    # 2. Sử dụng bộ chỉ mục không gian cKDTree tìm kiếm các nhà ga phù hợp quanh vị trí GPS của người dùng
    # Điểm xuất phát: Tìm các nhà ga trong bán kính 1500m có chuyến xuất phát sau mốc thời gian yêu cầu
    start_nodes = graph_manager.indexer.get_start_nodes(
        lat=payload.start_lat,
        lon=payload.start_lon,
        start_time_sec=payload.start_time_sec,
        radius_meters=1500
    )
    if not start_nodes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy nhà ga nào đáp ứng đủ điều kiện trong bán kính đi bộ quanh điểm xuất phát của bạn."
        )

    # Điểm đích: Tìm các nhà ga đích tiềm năng trong bán kính 1500m quanh tọa độ đích
    candidate_targets = graph_manager.indexer.get_target_candidates(
        target_lat=payload.end_lat,
        target_lon=payload.end_lon,
        radius_meters=1500
    )
    if not candidate_targets:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy nhà ga nào nằm trong phạm vi đi bộ hợp lý quanh vị trí điểm đích yêu cầu."
        )

    # 3. Chuyển đổi định dạng danh sách cạnh cấm sang cấu trúc Tuple (from_station, to_station) phù hợp thuật toán
    disabled_edges_tuples = [tuple(edge) for edge in payload.disabled_edges if len(edge) == 2] if payload.disabled_edges else None

    # 4. Thực thi giải thuật A* lõi
    router_engine = AStarRouter(graph_manager.graph, graph_manager.indexer)
    raw_path = router_engine.find_path(
        start_nodes=start_nodes,
        target_lat=payload.end_lat,
        target_lon=payload.end_lon,
        candidate_targets=candidate_targets,
        max_transfers=payload.max_transfers,
        max_wait_limit=payload.max_wait_limit,
        disabled_node_names=payload.disabled_node_names,
        disabled_edges=disabled_edges_tuples
    )

    if not raw_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy lộ trình phù hợp. Lộ trình có thể đã vượt quá số lần đổi tuyến hoặc bị cô lập do lệnh khóa ga/tuyến."
        )

    # 5. Phân tích kết quả hành trình và tính toán các chỉ số tổng hợp (Summary)
    total_distance = 0.0
    total_wait_walk_seconds = 0
    segments_output = []

    for step in raw_path:
        duration_secs = step['end_time'] - step['start_time']
        duration_mins = round(duration_secs / 60.0, 2)
        total_distance += step.get('distance_meters', 0.0)

        if step['type'] in ('walk', 'wait', 'dwell', 'walk_from_origin', 'walk_to_destination'):
            total_wait_walk_seconds += duration_secs

        # --- ĐOẠN THÊM MỚI: Trích xuất tọa độ để gửi cho Frontend vẽ ---
        from_node_id = step.get('from_node')
        to_node_id = step.get('to_node')
        from_coords, to_coords = None, None
        
        if from_node_id and from_node_id in graph_manager.graph.nodes:
            from_coords = [graph_manager.graph.nodes[from_node_id]['lat'], graph_manager.graph.nodes[from_node_id]['lon']]
        if to_node_id and to_node_id in graph_manager.graph.nodes:
            to_coords = [graph_manager.graph.nodes[to_node_id]['lat'], graph_manager.graph.nodes[to_node_id]['lon']]
            
        # Xử lý riêng cho chặng đi bộ từ điểm GPS của người dùng
        if step['type'] == 'walk_from_origin':
            from_coords = [payload.start_lat, payload.start_lon]
        if step['type'] == 'walk_to_destination':
            to_coords = [payload.end_lat, payload.end_lon]
        # ---------------------------------------------------------------

        segments_output.append(
            RouteSegment(
                from_node=from_node_id,
                to_node=to_node_id,
                type=step['type'],
                route=step.get('route'),
                distance_meters=step.get('distance_meters', 0.0),
                duration_mins=duration_mins,
                start_time=step['start_time'],
                end_time=step['end_time'],
                geometry=step.get('geometry'),
                from_coords=from_coords,   # Gắn tọa độ vào đây
                to_coords=to_coords        # Gắn tọa độ vào đây
            )
        )

    # Tính toán các thông số tổng quát toàn bộ hành trình
    total_time_secs = raw_path[-1]['end_time'] - raw_path[0]['start_time']
    total_time_mins = round(total_time_secs / 60.0, 2)
    
    # Đếm số lần chuyển trạm dựa trên số lần hành khách phải thực hiện thao tác đi bộ đổi ga giữa các chặng tàu
    total_transfers = sum(1 for step in raw_path if step['type'] == 'walk')

    summary_output = RouteSummary(
        total_time_mins=total_time_mins,
        total_time_secs=total_time_secs,
        total_distance_meters=round(total_distance, 2),
        total_transfers=total_transfers,
        total_wait_walk_seconds=total_wait_walk_seconds
    )

    return RouteResponse(
        status="success",
        summary=summary_output,
        segments=segments_output
    )

@router.get("/v1/stations", summary="Lấy danh sách tọa độ và tên tất cả nhà ga")
def get_all_stations():
    if graph_manager.indexer is None or graph_manager.graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, 
            detail="Hệ thống đang khởi tạo."
        )
    
    stations_output = []
    
    # Lặp qua các trạm để lấy cả tọa độ và tên
    for stop_id, coords in graph_manager.indexer.stop_coords.items():
        node_id = None
        # Lấy một đỉnh sự kiện bất kỳ thuộc trạm này để trích xuất tên
        if graph_manager.indexer.stop_departures.get(stop_id):
            node_id = graph_manager.indexer.stop_departures[stop_id][0][1]
        elif graph_manager.indexer.stop_arrivals.get(stop_id):
            node_id = graph_manager.indexer.stop_arrivals[stop_id][0][1]
            
        stop_name = "Nhà ga (Chưa rõ tên)"
        if node_id and node_id in graph_manager.graph.nodes:
            stop_name = graph_manager.graph.nodes[node_id].get('stop_name') or graph_manager.graph.nodes[node_id].get('name') or stop_name
            
        stations_output.append({
            "lat": coords[0],
            "lon": coords[1],
            "name": stop_name
        })
        
    return {
        "status": "success", 
        "total": len(stations_output),
        "stations": stations_output
    }