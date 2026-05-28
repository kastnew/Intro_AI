from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.graph_manager import graph_manager
from app.api.routes import router as api_router

# 1. Cơ chế Lifespan: Chạy 1 lần duy nhất khi khởi động server để nạp file PKL
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Khởi động: Nạp đồ thị vào RAM
    graph_manager.load_graph()
    yield
    # Tắt server: Dọn dẹp RAM
    graph_manager.graph = None
    graph_manager.indexer = None

# 2. Khởi tạo FastAPI và GẮN LIFESPAN vào đây
app = FastAPI(
    title="Berlin Metro Routing API",
    description="API tìm đường bằng thuật toán A* trên mô hình TEG",
    version="1.0.0",
    lifespan=lifespan  # ĐÂY LÀ CHỖ QUAN TRỌNG NHẤT CÒN THIẾU!
)

# 3. Cấu hình CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Nhúng toàn bộ API từ file routes.py vào
app.include_router(api_router, prefix="/api")

# 5. API Test nhanh
@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Backend Berlin Metro Routing đang chạy!"}