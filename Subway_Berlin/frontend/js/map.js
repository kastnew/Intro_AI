// // Tọa độ trung tâm thủ đô Berlin (Vĩ độ, Kinh độ)
// const BERLIN_COORDS = [52.5200, 13.4050];

// // 1. Khởi tạo bản đồ và gắn vào thẻ div có id="map"
// // Tham số thứ 2 là mức độ zoom mặc định (12 là vừa đủ nhìn bao quát thành phố)
// const map = L.map('map').setView(BERLIN_COORDS, 12);

// // 2. Thêm lớp giao diện bản đồ (Tile Layer) từ OpenStreetMap
// L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
//     attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
//     maxZoom: 19 // Zoom sát nhất có thể
// }).addTo(map);

// // 3. Khai báo các biến toàn cục để lưu trữ trạng thái bản đồ
// let startMarker = null;       // Chấm đỏ/xanh biểu diễn điểm xuất phát
// let targetMarker = null;      // Chấm biểu diễn đích đến
// let routeLayerGroup = L.layerGroup().addTo(map); // Nhóm chứa các đường line tuyến tàu để dễ xóa

// // 4. Bắt sự kiện người dùng Click lên bản đồ
// map.on('click', function(e) {
//     const lat = e.latlng.lat;
//     const lon = e.latlng.lng;

//     if (!startMarker) {
//         // --- CLICK LẦN 1: ĐẶT ĐIỂM XUẤT PHÁT ---
//         startMarker = L.marker([lat, lon]).addTo(map)
//             .bindPopup("<b>📍 Vị trí của bạn</b>").openPopup();
            
//     } else if (!targetMarker) {
//         // --- CLICK LẦN 2: ĐẶT ĐÍCH ĐẾN ---
//         targetMarker = L.marker([lat, lon]).addTo(map)
//             .bindPopup("<b>🚩 Đích đến</b>").openPopup();

//         // Khi đã có đủ 2 điểm, chúng ta sẽ gọi hàm gọi API từ Backend
//         // (Hàm này chúng ta sẽ định nghĩa trong file api.js ngay sau đây)
//         if (typeof calculateRoute === "function") {
//             calculateRoute(startMarker.getLatLng(), targetMarker.getLatLng());
//         }
//     } else {
//         // Cảnh báo nếu đã có đủ 2 điểm mà vẫn cố click thêm
//         alert("Bạn đã chọn đủ 2 điểm. Hãy nhấn nút 'Xóa lộ trình' ở thanh bên trái để làm lại nhé!");
//     }
// });

// // 5. Bắt sự kiện cho nút "Xóa lộ trình"
// document.getElementById('clear-btn').addEventListener('click', function() {
//     // Xóa các marker khỏi bản đồ
//     if (startMarker) map.removeLayer(startMarker);
//     if (targetMarker) map.removeLayer(targetMarker);
    
//     // Xóa đường vẽ polyline
//     routeLayerGroup.clearLayers();

//     // Reset lại biến
//     startMarker = null;
//     targetMarker = null;

//     // Ẩn bảng kết quả trên UI
//     document.getElementById('results').classList.add('hidden');
//     document.getElementById('path-list').innerHTML = '';
// });

// // =========================================================
// // THÊM VIỀN BAO BỌC (BOUNDARY) KHU VỰC BERLIN LÊN BẢN ĐỒ
// // =========================================================

// // URL API của OpenStreetMap để lấy dữ liệu đa giác (polygon) của Berlin
// const BERLIN_BOUNDARY_URL = "https://nominatim.openstreetmap.org/search?city=Berlin&country=Germany&format=geojson&polygon_geojson=1";

// // Hàm tự động tải và vẽ viền
// async function drawBerlinBoundary() {
//     try {
//         const response = await fetch(BERLIN_BOUNDARY_URL);
//         const data = await response.json();

//         // Sử dụng tính năng geoJSON của Leaflet để vẽ
//         L.geoJSON(data, {
//             style: {
//                 color: "#121415",      // Màu sắc của đường viền (Xanh đen đậm)
//                 weight: 3,             // Độ dày của đường viền (pixel)
//                 opacity: 0.6,          // Độ mờ của viền (0.0 đến 1.0)
//                 fillColor: "#4ea1d8",  // Màu nền bên trong khu vực
//                 fillOpacity: 0.05      // Độ mờ của nền bên trong (Rất nhạt để không che khuất đường phố)
//             }
//         }).addTo(map);

//     } catch (error) {
//         console.error("Không thể tải đường viền Berlin:", error);
//     }
// }

// // Gọi hàm ngay khi file map.js được chạy
// drawBerlinBoundary();

// // =========================================================
// // CHỨC NĂNG BẬT/TẮT TOÀN BỘ MẠNG LƯỚI METRO (OPENRAILWAYMAP)
// // =========================================================

// // Khởi tạo Layer đường sắt từ máy chủ OpenRailwayMap (Nhưng CHƯA add vào map vội)
// const metroNetworkLayer = L.tileLayer('https://{s}.tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png', {
//     maxZoom: 19,
//     attribution: 'Map style: &copy; <a href="https://www.OpenRailwayMap.org">OpenRailwayMap</a>'
// });

// let isMetroVisible = false;
// const toggleMetroBtn = document.getElementById('toggle-metro-btn');

// // Bắt sự kiện khi người dùng click vào nút
// toggleMetroBtn.addEventListener('click', function() {
//     isMetroVisible = !isMetroVisible; // Đảo ngược trạng thái

//     if (isMetroVisible) {
//         // Bật layer
//         metroNetworkLayer.addTo(map);
//         toggleMetroBtn.innerText = "🚫 Ẩn mạng lưới Metro";
//         toggleMetroBtn.classList.add('active'); // Đổi sang màu xanh lá
//     } else {
//         // Tắt layer
//         map.removeLayer(metroNetworkLayer);
//         toggleMetroBtn.innerText = "🚇 Hiện mạng lưới Metro";
//         toggleMetroBtn.classList.remove('active'); // Trở về màu xanh đen
//     }
// });

// // Hàm chuyển đổi giây thành HH:MM:SS
// function formatTime(seconds) {
//     if (!seconds) return "00:00:00";
//     const h = String(Math.floor(seconds / 3600) % 24).padStart(2, '0');
//     const m = String(Math.floor((seconds % 3600) / 60)).padStart(2, '0');
//     const s = String(seconds % 60).padStart(2, '0');
//     return `${h}:${m}:${s}`;
// }

// // Hàm render giao diện Lộ trình trên Web
// function renderRouteUI(data) {
//     const summary = data.summary;
//     const path = data.path;

//     // Thay 'route-info' bằng đúng ID hoặc class của phần chứa lộ trình trên web của bạn
//     const container = document.getElementById('route-info') || document.querySelector('.route-details');
//     if (!container) return;

//     // 1. Hiển thị Tổng quan (Summary)
//     let html = `
//         <div style="margin-bottom: 20px; color: #333; font-size: 15px;">
//             <p>⏱ Thời gian đi: <strong>${summary.travel_time_minutes} phút</strong></p>
//             <p>📏 Quãng đường: <strong>${summary.total_distance_km || 0} km</strong></p>
//             <p>🚉 Số chặng: <strong>${summary.total_steps || 0}</strong></p>
//         </div>
//     `;

//     // 2. Hiển thị từng bước (Các thẻ Card)
//     path.forEach(step => {
//         // Lấy thời gian và định dạng
//         const tStart = formatTime(step.start_time || step.arrival_time);
//         const tEnd = formatTime(step.end_time || step.arrival_time);
        
//         const distStr = `${Math.round(step.distance || 0)}m`;
//         const durStr = `${step.duration || 0}p`;
        
//         let icon = '';
//         let text = '';
        
//         // Phân loại hành động để tạo text tương ứng
//         if (step.action === 'ride') {
//             icon = '🚆';
//             text = `[${tStart} -> ${tEnd}] Tuyến ${step.route} | ${distStr} | Đi tàu (${durStr})`;
//         } else if (step.action === 'walk') {
//             icon = '🚶';
//             text = `[${tStart} -> ${tEnd}] Chuyển trạm | ${distStr} | Đi bộ (${durStr})`;
//         } else if (step.action === 'walk_to_destination') {
//             icon = '🏁';
//             text = `[${tStart} -> ${tEnd}] VỀ ĐÍCH | ${distStr} | Đi bộ tới đích (${durStr})`;
//         } else if (step.action === 'wait') {
//             icon = '⏳';
//             text = `[${tStart} -> ${tEnd}] Chờ tàu | ${distStr} | Đợi tại ga (${durStr})`;
//         }

//         // Bỏ qua các bước không có nội dung (hoặc bạn có thể cho hiện hết nếu muốn)
//         if (text !== '') {
//             // Nhúng vào thẻ div được style giống như ảnh của bạn (nền xanh lợt, viền trái xanh đậm)
//             html += `
//                 <div style="background-color: #f4f8fa; border-left: 4px solid #0056b3; padding: 12px; margin-bottom: 10px; border-radius: 4px; color: #003366; font-size: 14px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
//                     <strong>${icon} ${text}</strong>
//                 </div>
//             `;
//         }
//     });

//     // Đẩy toàn bộ HTML vào giao diện
//     container.innerHTML = html;
// }

// Tọa độ trung tâm thủ đô Berlin (Vĩ độ, Kinh độ)
const BERLIN_COORDS = [52.5200, 13.4050];

// 1. Khởi tạo bản đồ và gắn vào thẻ div có id="map"
// Tham số thứ 2 là mức độ zoom mặc định (12 là vừa đủ nhìn bao quát thành phố)
const map = L.map('map').setView(BERLIN_COORDS, 12);

// 2. Thêm lớp giao diện bản đồ (Tile Layer) từ OpenStreetMap
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19 // Zoom sát nhất có thể
}).addTo(map);

// 3. Khai báo các biến toàn cục để lưu trữ trạng thái bản đồ
let startMarker = null;       // Chấm đỏ/xanh biểu diễn điểm xuất phát
let targetMarker = null;      // Chấm biểu diễn đích đến
let routeLayerGroup = L.layerGroup().addTo(map); // Nhóm chứa các đường line tuyến tàu để dễ xóa

// =========================================================
// (MỚI) KHỞI TẠO VÀ VẼ DANH SÁCH CÁC TRẠM LÊN BẢN ĐỒ
// =========================================================
let stationsLayerGroup = L.layerGroup().addTo(map); // Nhóm chứa các chấm tròn đại diện cho nhà ga

async function loadAndDisplayStations() {
    if (typeof fetchStations !== "function") {
        console.warn("Chưa tìm thấy hàm fetchStations. Đảm bảo file api.js được gắn vào HTML trước map.js!");
        return;
    }

    // Gọi API từ file api.js
    const stations = await fetchStations();
    
    if (stations && stations.length > 0) {
        stations.forEach(station => {
            // Dùng CircleMarker để tối ưu hiệu năng (nhẹ hơn rất nhiều so với Icon hình ảnh)
            const marker = L.circleMarker([station.lat, station.lon], {
                radius: 4,             // Kích thước chấm
                color: '#2c3e50',      // Viền màu xanh đen đậm
                weight: 1.5,           // Độ dày viền
                fillColor: '#f1c40f',  // Lõi màu vàng nổi bật
                fillOpacity: 0.9       // Độ đậm nhạt của lõi
            });

            // Gắn Tooltip hiển thị tên trạm khi di chuột qua
            marker.bindTooltip(`<strong>${station.name}</strong><br><span style="font-size: 11px; color: #666;">ID: ${station.station_id}</span>`, {
                direction: 'top',
                offset: [0, -5]
            });

            marker.addTo(stationsLayerGroup);
        });
        console.log(`Đã vẽ thành công ${stations.length} trạm lên bản đồ.`);
    }
}

// Gọi hàm tải trạm ngay sau khi khởi tạo map
loadAndDisplayStations();

// =========================================================
// BẮT SỰ KIỆN TƯƠNG TÁC NGƯỜI DÙNG
// =========================================================

// 4. Bắt sự kiện người dùng Click lên bản đồ để chọn điểm
map.on('click', function(e) {
    const lat = e.latlng.lat;
    const lon = e.latlng.lng;

    if (!startMarker) {
        // --- CLICK LẦN 1: ĐẶT ĐIỂM XUẤT PHÁT ---
        startMarker = L.marker([lat, lon]).addTo(map)
            .bindPopup("<b>📍 Vị trí của bạn</b>").openPopup();
            
    } else if (!targetMarker) {
        // --- CLICK LẦN 2: ĐẶT ĐÍCH ĐẾN ---
        targetMarker = L.marker([lat, lon]).addTo(map)
            .bindPopup("<b>🚩 Đích đến</b>").openPopup();

        // Khi đã có đủ 2 điểm, gọi hàm API từ Backend
        if (typeof calculateRoute === "function") {
            calculateRoute(startMarker.getLatLng(), targetMarker.getLatLng());
        }
    } else {
        // Cảnh báo nếu đã có đủ 2 điểm mà vẫn cố click thêm
        alert("Bạn đã chọn đủ 2 điểm. Hãy nhấn nút 'Xóa lộ trình' ở thanh bên trái để làm lại nhé!");
    }
});

// 5. Bắt sự kiện cho nút "Xóa lộ trình"
document.getElementById('clear-btn').addEventListener('click', function() {
    // Xóa các marker khỏi bản đồ
    if (startMarker) map.removeLayer(startMarker);
    if (targetMarker) map.removeLayer(targetMarker);
    
    // Xóa đường vẽ polyline
    routeLayerGroup.clearLayers();

    // Reset lại biến
    startMarker = null;
    targetMarker = null;

    // Ẩn bảng kết quả trên UI
    document.getElementById('results').classList.add('hidden');
    const pathList = document.getElementById('path-list');
    if (pathList) pathList.innerHTML = '';
});

// =========================================================
// THÊM VIỀN BAO BỌC (BOUNDARY) KHU VỰC BERLIN LÊN BẢN ĐỒ
// =========================================================

const BERLIN_BOUNDARY_URL = "https://nominatim.openstreetmap.org/search?city=Berlin&country=Germany&format=geojson&polygon_geojson=1";

async function drawBerlinBoundary() {
    try {
        const response = await fetch(BERLIN_BOUNDARY_URL);
        const data = await response.json();

        L.geoJSON(data, {
            style: {
                color: "#121415",      
                weight: 3,             
                opacity: 0.6,          
                fillColor: "#4ea1d8",  
                fillOpacity: 0.05      
            }
        }).addTo(map);

    } catch (error) {
        console.error("Không thể tải đường viền Berlin:", error);
    }
}

drawBerlinBoundary();

// =========================================================
// CHỨC NĂNG BẬT/TẮT TOÀN BỘ MẠNG LƯỚI METRO (OPENRAILWAYMAP)
// =========================================================

const metroNetworkLayer = L.tileLayer('https://{s}.tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: 'Map style: &copy; <a href="https://www.OpenRailwayMap.org">OpenRailwayMap</a>'
});

let isMetroVisible = false;
const toggleMetroBtn = document.getElementById('toggle-metro-btn');

if (toggleMetroBtn) {
    toggleMetroBtn.addEventListener('click', function() {
        isMetroVisible = !isMetroVisible; 

        if (isMetroVisible) {
            metroNetworkLayer.addTo(map);
            toggleMetroBtn.innerText = "🚫 Ẩn mạng lưới Metro";
            toggleMetroBtn.classList.add('active'); 
        } else {
            map.removeLayer(metroNetworkLayer);
            toggleMetroBtn.innerText = "🚇 Hiện mạng lưới Metro";
            toggleMetroBtn.classList.remove('active'); 
        }
    });
}

// =========================================================
// CÁC HÀM TIỆN ÍCH UI
// =========================================================

// Hàm chuyển đổi giây thành HH:MM:SS
function formatTime(seconds) {
    if (!seconds) return "00:00:00";
    const h = String(Math.floor(seconds / 3600) % 24).padStart(2, '0');
    const m = String(Math.floor((seconds % 3600) / 60)).padStart(2, '0');
    const s = String(seconds % 60).padStart(2, '0');
    return `${h}:${m}:${s}`;
}

// Hàm render giao diện Lộ trình trên Web
function renderRouteUI(data) {
    const summary = data.summary;
    const path = data.path;

    const container = document.getElementById('route-info') || document.querySelector('.route-details');
    if (!container) return;

    let html = `
        <div style="margin-bottom: 20px; color: #333; font-size: 15px;">
            <p>⏱ Thời gian đi: <strong>${summary.travel_time_minutes} phút</strong></p>
            <p>📏 Quãng đường: <strong>${summary.total_distance_km || 0} km</strong></p>
            <p>🚉 Số chặng: <strong>${summary.total_steps || 0}</strong></p>
        </div>
    `;

    path.forEach(step => {
        const tStart = formatTime(step.start_time || step.arrival_time);
        const tEnd = formatTime(step.end_time || step.arrival_time);
        
        const distStr = `${Math.round(step.distance || 0)}m`;
        const durStr = `${step.duration || 0}p`;
        
        let icon = '';
        let text = '';
        
        if (step.action === 'ride') {
            icon = '🚆';
            text = `[${tStart} -> ${tEnd}] Tuyến ${step.route} | ${distStr} | Đi tàu (${durStr})`;
        } else if (step.action === 'walk') {
            icon = '🚶';
            text = `[${tStart} -> ${tEnd}] Chuyển trạm | ${distStr} | Đi bộ (${durStr})`;
        } else if (step.action === 'walk_to_destination') {
            icon = '🏁';
            text = `[${tStart} -> ${tEnd}] VỀ ĐÍCH | ${distStr} | Đi bộ tới đích (${durStr})`;
        } else if (step.action === 'wait') {
            icon = '⏳';
            text = `[${tStart} -> ${tEnd}] Chờ tàu | ${distStr} | Đợi tại ga (${durStr})`;
        }

        if (text !== '') {
            html += `
                <div style="background-color: #f4f8fa; border-left: 4px solid #0056b3; padding: 12px; margin-bottom: 10px; border-radius: 4px; color: #003366; font-size: 14px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                    <strong>${icon} ${text}</strong>
                </div>
            `;
        }
    });

    container.innerHTML = html;
}