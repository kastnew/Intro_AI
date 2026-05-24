berlin-metro-routing/
│
├── backend/                     
│   ├── app/
│   │   ├── api/                 
│   │   │   └── routes.py        # Chứa endpoint POST /api/v1/find-path
│   │   ├── algorithms/          
│   │   │   ├── a_star.py        # Class AStarRouter mà chúng ta vừa viết
│   │   │   └── indexer.py       # Chứa Class GraphIndexer và hàm heuristic (thay thế heuristic.py cũ)
│   │   ├── core/                # (MỚI) Quản lý trạng thái hệ thống
│   │   │   └── graph_manager.py # Nơi chứa logic load file .pkl lên RAM khi khởi động server
│   │   ├── models/              
│   │   │   └── schemas.py       # Pydantic models (Định nghĩa dữ liệu gửi lên/trả về)
│   │   └── main.py              # File chạy FastAPI, gắn kết tất cả lại với nhau
│   │
│   ├── data/                    
│   │   └── berlin_teg_graph.pkl # (CẬP NHẬT) Đặt file 1.3GB của bạn vào đây!
│   │
│   ├── scripts/                 # (MỚI) Tách các code chạy offline ra khỏi app chính
│   │   └── build_teg_graph.py   # Các code tiền xử lý GTFS/OSM ban đầu của bạn để ở đây
│   │
│   ├── tests/                   
│   └── requirements.txt         
│
├── frontend/                    # (GIỮ NGUYÊN)
│   ├── index.html               
│   ├── css/
│   │   └── style.css            
│   └── js/
│       ├── map.js               
│       ├── api.js               
│       └── utils.js             
│
├── .gitignore                   
└── README.md