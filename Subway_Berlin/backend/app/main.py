from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager
import pickle
import time
import os

# Import các file thuật toán của bạn
from app.algorithms.indexer import GraphIndexer
from app.algorithms.a_star import AStarRouter

# --- 1. HÀM FORMAT THỜI GIAN CỦA BẠN ---
def format_time(seconds):
    """Định dạng giây thành HH:MM:SS"""
    h = int(seconds // 3600) % 24
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

# --- 2. QUẢN LÝ DỮ LIỆU TOÀN CỤC ---
class AppState:
    graph = None
    indexer = None

state = AppState()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Nạp dữ liệu khi bật server"""
    print("\n" + "="*65)
    print("🚀 KHỞI ĐỘNG HỆ THỐNG ĐỊNH TUYẾN BERLIN METRO")
    print("="*65)
    
    # Lấy đường dẫn file pkl cùng thư mục
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    graph_path = os.path.join(base_dir, "data", "berlin_teg_graph.pkl")
    
    try:
        print("--- 📂 Đang tải đồ thị (pkl) cực lớn... ---")
        start_load = time.time()
        with open(graph_path, 'rb') as f:
            state.graph = pickle.load(f)
        print(f"✅ Đã nạp xong đồ thị trong {time.time() - start_load:.2f}s")
        
        print("--- 🧠 Đang lập chỉ mục đồ thị (Indexer)... ---")
        start_build = time.time()
        state.indexer = GraphIndexer(state.graph)
        print(f"✅ Đã build xong Indexer trong {time.time() - start_build:.2f}s")
        print("\n🌐 MÁY CHỦ SẴN SÀNG! HÃY MỞ TRÌNH DUYỆT ĐỂ CLICK BẢN ĐỒ...")
    except Exception as e:
        print(f"❌ LỖI KHỞI ĐỘNG: {e}")
    yield
    print("Đang tắt server...")

# --- 3. CẤU HÌNH FASTAPI ---
app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class RouteRequest(BaseModel):
    start_lat: float
    start_lon: float
    target_lat: float
    target_lon: float
    departure_time: str

# --- 4. API TÌM ĐƯỜNG (KẾT HỢP IN TERMINAL) ---
@app.post("/api/v1/find-path")
async def find_optimal_path(request: RouteRequest):
    if not state.graph:
        raise HTTPException(status_code=503, detail="Server chưa sẵn sàng")

    print("\n" + "="*65)
    print(f"📍 NHẬN YÊU CẦU MỚI TỪ WEB | Lúc: {request.departure_time}")
    
    try:
        h, m, s = map(int, request.departure_time.split(':'))
        start_time_sec = h * 3600 + m * 60 + s
    except:
        start_time_sec = 8 * 3600 # Mặc định 08:00 nếu lỗi

    start_calc = time.time()

    # Tìm trạm
    start_nodes = state.indexer.find_nearest_starts(request.start_lat, request.start_lon, start_time_sec)
    if not start_nodes:
        print("❌ Không có chuyến tàu nào khởi hành quanh đây.")
        raise HTTPException(status_code=404, detail="Không có chuyến tàu nào khởi hành quanh đây.")

    candidate_targets = state.indexer.find_candidate_targets(request.target_lat, request.target_lon)
    if not candidate_targets:
        print("❌ Điểm đích quá xa trạm tàu.")
        raise HTTPException(status_code=404, detail="Điểm đích quá xa trạm tàu.")

    # Chạy A* (Đặt giới hạn thời gian chờ tàu max_wait_limit = 3600 giây)
    router = AStarRouter(state.graph, state.indexer)
    path = router.find_path(
        start_nodes=start_nodes,
        target_lat=request.target_lat,
        target_lon=request.target_lon,
        candidate_targets=candidate_targets,
        max_transfers=3,
        max_wait_limit=3600  # Khống chế tổng thời gian chờ tối đa 1 tiếng
    )
    end_calc = time.time()

    if not path:
        print(f"❌ Thuật toán không tìm thấy đường đi ({end_calc - start_calc:.2f}s)")
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình phù hợp (Hoặc thời gian chờ vượt quá 1 tiếng).")

    # ==========================================
    # PHẦN IN KẾT QUẢ RA TERMINAL ĐẸP MẮT
    # ==========================================
    print("\n" + "🚀" + f" LỘ TRÌNH TỐI ƯU TÌM THẤY ({end_calc - start_calc:.3f}s) ".center(60, "="))
    
    # Khởi tạo các biến tích lũy tổng dữ liệu hành trình
    total_distance = 0
    total_wait_mins = 0
    walk_to_start_m = 0
    walk_to_start_mins = 0

    # Format lại data để trả về cho Web (để Web vẽ bản đồ)
    web_response_path = []

    for step in path:
        s_time = format_time(step['start_time'])
        e_time = format_time(step['end_time'])
        dur = step['duration_mins']
        dist = step.get('distance_meters', 0)
        etype = step['type']
        route_str = str(step.get('route', ''))
        total_distance += dist
        
        dist_str = f"{dist:>6.0f}m" if dist > 0 else "      0m"
        
        # 1. In chi tiết từng chặng ra Terminal dựa trên loại sự kiện (etype)
        if etype == 'walk_from_origin':
            walk_to_start_m = int(dist)
            walk_to_start_mins = dur
            print(f" 🚶 [{s_time} -> {e_time}] Xuất phát đi bộ | {dist_str} | Đi bộ từ vị trí gốc vào ga ({dur}p)")
            print("-" * 65)
            
        elif etype == 'ride':
            print(f" 🚆 [{s_time} -> {e_time}] Tuyến {route_str:<6} | {dist_str} | Đi tàu ({dur}p)")
            
        elif etype == 'wait':
            total_wait_mins += dur  # Tích lũy thời gian chờ tàu tại ga
            if dur > 0: 
                print(f" ⏳ [{s_time} -> {e_time}] Chờ tàu        | {dist_str} | Đợi tại ga ({dur}p)")
                
        elif etype == 'dwell':
            total_wait_mins += dur  # Tích lũy thời gian tàu đỗ dừng tại bến
            if dur > 0: 
                print(f" 🛑 [{s_time} -> {e_time}] Dừng nghỉ      | {dist_str} | Tàu đợi khách ({dur}p)")
                
        elif etype == 'walk':
            print(f" 🚶 [{s_time} -> {e_time}] Chuyển trạm    | {dist_str} | Đi bộ đổi ga ({dur}p)")
            
        elif etype == 'walk_to_destination':
            print("-" * 65)
            print(f" 🏁 [{s_time} -> {e_time}] VỀ ĐÍCH        | {dist_str} | Đi bộ từ ga cuối tới đích ({dur}p)")

        # 2. Đóng gói object đẩy về cho giao diện Web nhận diện
        web_response_path.append({
            "action": etype,
            "route": route_str,
            "geometry": step.get("geometry"),
            "start_time": step["start_time"],
            "end_time": step["end_time"],
            "arrival_time": step["end_time"], 
            "distance": dist,                  
            "duration": dur                   
        })

    total_time_journey = (path[-1]['end_time'] - start_time_sec) // 60
    
    # In khối tổng kết hệ thống ra Terminal để bạn dễ quan sát logs
    print("-" * 65)
    print(f"📊 THÔNG THỐNG KÊ HÀNH TRÌNH CHUYẾN ĐI:")
    print(f"   • Tổng thời gian chuyến đi : {total_time_journey} phút (tính từ lúc yêu cầu)")
    print(f"   • Tổng thời gian chờ ở bến: {total_wait_mins} phút / Max 60 phút cho phép")
    print(f"   • Tổng quãng đường di chuyển: {total_distance / 1000:.2f} km")
    print("=" * 65)
    
    # TRẢ JSON VỀ CHO WEB
    return {
        "status": "success",
        "summary": {
            "calc_time_seconds": round(end_calc - start_calc, 3),
            "walk_to_start_m": walk_to_start_m,
            "walk_to_start_mins": max(1, walk_to_start_mins),
            "total_wait_minutes": total_wait_mins,  # Thêm thông tin thời gian chờ về JSON
            "travel_time_minutes": total_time_journey,
            "total_distance_km": round(total_distance / 1000, 2),
            "total_steps": len(path)
        },
        "path": web_response_path
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)