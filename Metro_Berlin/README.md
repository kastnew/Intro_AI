berlin-metro-routing/
│
├── backend/    # Server Python xử lý logic tìm đường
│   ├── app/    # Ứng dụng FastAPI chính
│   │   ├── __init__.py   # Đánh dấu app/ là Python package (bắt buộc để import hoạt động)
│   │   ├── api/   # Nơi định nghĩa các HTTP endpoint mà frontend gọi vào
│   │   │   ├── __init__.py   # Đánh dấu package
│   │   │   └── routes.py   # Chứa POST /api/v1/find-path: nhận tọa độ + giờ đi → gọi A* → trả về lộ trình JSON
│   │   ├── algorithms/
│   │   │   ├── __init__.py   # Đánh dấu package
│   │   │   ├── a_star.py   # Class AStarRouter: chạy thuật toán A* trên TEG, reconstruct và trả về path
│   │   │   └── indexer.py   # Class GraphIndexer: build KDTree, tìm trạm xuất phát gần nhất, tìm trạm đích, tính heuristic
│   │   ├── core/   # Quản lý trạng thái sống còn của server (chạy 1 lần khi khởi động).
│   │   │   ├── __init__.py   # Đánh dấu package
│   │   │   ├── config.py   # Đọc .env và export các hằng số cấu hình: PKL_PATH, CORS_ORIGINS, MAX_TRANSFERS, WALK_RADIUS_METERS
│   │   │   └── graph_manager.py   # Load file .pkl 1.3GB vào RAM, khởi tạo GraphIndexer và AStarRouter, lưu vào biến global để tái dùng cho mọi request
│   │   ├── models/
│   │   │   ├── __init__.py   # Đánh dấu package
│   │   │   └── schemas.py   # Định nghĩa Pydantic models — request: {start_lat, start_lon, end_lat, end_lon, start_time} / response: cấu trúc JSON lộ trình trả về frontend
│   │   └── main.py   # Điểm khởi động server: khởi tạo FastAPI app, gắn router, trigger load graph khi startup
│   │
│   ├── scripts/
│   │   └── build_teg_graph.py   # Script chạy offline một lần: đọc GTFS Berlin + OSM → xây dựng TEG → xuất ra berlin_teg_graph.pkl. Không liên quan đến server runtime
│   │
│   ├── tests/
│   │   ├── test_astar.py   # Test thuật toán A* với graph nhỏ mock: kiểm tra path hợp lệ, xử lý không có đường, giới hạn transfers
│   │   └── test_api.py   # Test endpoint HTTP: gửi request giả → kiểm tra response đúng format, status code
│   │
│   ├── .env   # Biến môi trường nhạy cảm: đường dẫn .pkl, cổng server, CORS origin
│   └── requirements.txt   # Danh sách thư viện Python cần cài: fastapi, networkx, scipy...
│
├── data/   # Chứa file đồ thị đã build sẵn
│   └── berlin_teg_graph.pkl  #File đồ thị TEG đã build sẵn (~1.3GB), được load vào RAM khi server khởi động. Không commit lên Git
│
├── frontend/   # Toàn bộ giao diện người dùng chạy trên trình duyệt
│   ├── index.html   # Khung HTML chính, nơi render bản đồ và form nhập điểm đi/đến
│   ├── css/
│   │   └── style.css   # Giao diện: màu sắc, layout, responsive
│   └── js/
│       ├── map.js   # Tương tác với Leaflet/Mapbox: vẽ marker, vẽ tuyến đường trên bản đồ
│       ├── api.js   # Gọi POST /api/v1/find-path lên backend, nhận kết quả lộ trình
│       └── utils.js   # Các hàm tiện ích dùng chung: format thời gian, tính màu tuyến, v.v.
│
├── .gitignore   # Liệt kê file Git không được track: *.pkl, .env, __pycache__/
└── README.md   # Hướng dẫn cài đặt, chạy dự án cho người mới vào