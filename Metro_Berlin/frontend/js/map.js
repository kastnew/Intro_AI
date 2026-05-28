// ==========================================
// 1. KHỞI TẠO BẢN ĐỒ VÀ GIỚI HẠN KHÔNG GIAN
// ==========================================
const BERLIN_CENTER = [52.5200, 13.4050];

// ĐÃ SỬA: Thêm ngoặc vuông [] bọc ngoài 2 tọa độ (Chuẩn cú pháp Leaflet)
// ĐÃ MỞ RỘNG: Bao phủ cả bang Brandenburg để bạn có thể chọn các ga như Potsdam, Oranienburg
const networkBounds = L.latLngBounds([
    [52.2000, 12.9000], // Góc Tây Nam
    [52.8000, 13.9000]  // Góc Đông Bắc
]);

const map = L.map('map', {
    maxBounds: networkBounds, 
    maxBoundsViscosity: 0.8  
}).setView(BERLIN_CENTER, 10); // Zoom nhỏ lại một chút để bao quát toàn mạng lưới

L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19
}).addTo(map);

// Vẽ viền ranh giới bang Berlin nét liền (Chỉ để trang trí thẩm mỹ)
fetch('https://nominatim.openstreetmap.org/search?state=Berlin&country=Germany&format=json&polygon_geojson=1')
    .then(response => response.json())
    .then(data => {
        if (data && data.length > 0) {
            const berlinGeoJSON = data[0].geojson;
            L.geoJSON(berlinGeoJSON, {
                style: {
                    color: "#8B4513",     
                    weight: 3,            
                    opacity: 1,           
                    fillColor: "#8B4513", 
                    fillOpacity: 0.03     
                },
                interactive: false        
            }).addTo(map);
        }
    })
    .catch(err => console.error("Lỗi khi tải biên giới Berlin:", err));

// ==========================================
// 2. QUẢN LÝ TRẠNG THÁI (STATE)
// ==========================================
let startMarker = null;
let endMarker = null;
let routeLayerGroup = L.featureGroup().addTo(map); // Chứa các đường vẽ quỹ đạo

let pickingMode = null; // 'start' | 'end' | null

// Lưu trữ dữ liệu khóa trạm/tuyến để gửi lên API
window.blockedNodes = []; 
window.blockedEdges = [];

// THÊM DÒNG NÀY: Biến lưu trữ tất cả marker nhà ga để đổi màu động O(1)
window.stationMarkers = {};

// ==========================================
// 3. XỬ LÝ CHỌN ĐIỂM (XUẤT PHÁT / ĐÍCH)
// ==========================================
const btnPickStart = document.getElementById('btn-pick-start');
const btnPickEnd = document.getElementById('btn-pick-end');

// Bật chế độ chọn điểm Xuất phát
btnPickStart.addEventListener('click', () => {
    pickingMode = 'start';
    map.getContainer().style.cursor = 'crosshair';
    btnPickStart.classList.add('active');
    btnPickEnd.classList.remove('active');
});

// Bật chế độ chọn điểm Đích
btnPickEnd.addEventListener('click', () => {
    pickingMode = 'end';
    map.getContainer().style.cursor = 'crosshair';
    btnPickEnd.classList.add('active');
    btnPickStart.classList.remove('active');
});

// Lắng nghe sự kiện Click trên bản đồ
// Lắng nghe sự kiện Click trên bản đồ
map.on('click', function(e) {
    if (!pickingMode) return;

    // Chỉ cần lấy tọa độ và đánh Marker
    const lat = e.latlng.lat;
    const lng = e.latlng.lng;

    if (pickingMode === 'start') {
        if (startMarker) map.removeLayer(startMarker);
        startMarker = L.marker([lat, lng], { title: "Xuất phát" }).addTo(map)
            .bindPopup("📍 Điểm xuất phát").openPopup();
        
        document.getElementById('start-input').value = `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
        document.getElementById('start-lat').value = lat;
        document.getElementById('start-lon').value = lng;
    } 

    else if (pickingMode === 'end') {
        if (endMarker) map.removeLayer(endMarker);
        // Dùng icon màu đỏ cho đích (Leaflet trick)
        const redIcon = new L.Icon({
            iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-red.png',
            shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/0.7.7/images/marker-shadow.png',
            iconSize: [25, 41], iconAnchor: [12, 41], popupAnchor: [1, -34], shadowSize: [41, 41]
        });
        endMarker = L.marker([lat, lng], { icon: redIcon }).addTo(map)
            .bindPopup("🚩 Điểm đến").openPopup();
            
        document.getElementById('end-input').value = `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
        document.getElementById('end-lat').value = lat;
        document.getElementById('end-lon').value = lng;
    }

    // Reset UI sau khi chọn xong
    pickingMode = null;
    map.getContainer().style.cursor = '';
    btnPickStart.classList.remove('active');
    btnPickEnd.classList.remove('active');
});

// ==========================================
// 4. XỬ LÝ CHỨC NĂNG KHÓA TRẠM / TUYẾN
// ==========================================
// Khi click chuột phải vào bản đồ trống -> Mở prompt nhập tên trạm để khóa
map.on('contextmenu', function(e) {
    const stationName = prompt("🛡️ Nhập tên Ga/Trạm bạn muốn khóa (ví dụ: S Alexanderplatz):");
    if (stationName && stationName.trim() !== "") {
        addBlockedNode(stationName.trim());
    }
});

// Hàm mới: Quét và đổi màu các marker dựa trên trạng thái Block
function updateMarkerColors() {
    if (!window.stationMarkers) return;
    
    for (const [name, marker] of Object.entries(window.stationMarkers)) {
        if (window.blockedNodes.includes(name)) {
            // Nếu ga bị khóa: Đổi thành chấm Vàng, viền Cam, to ra một chút
            marker.setStyle({ fillColor: '#f1c40f', color: '#e67e22', radius: 5, weight: 2 });
        } else {
            // Nếu ga bình thường: Trả về chấm Đen
            marker.setStyle({ fillColor: '#000', color: '#000', radius: 4, weight: 1 });
        }
    }
}

function addBlockedNode(name) {
    if (!window.blockedNodes.includes(name)) {
        window.blockedNodes.push(name);
        updateBlockedListUI();
        updateMarkerColors(); // CẬP NHẬT MÀU SAU KHI THÊM
    }
}

function addBlockedEdge(fromName, toName) {
    const isExist = window.blockedEdges.some(e => e[0] === fromName && e[1] === toName);
    if (!isExist) {
        window.blockedEdges.push([fromName, toName]);
        updateBlockedListUI();
        updateMarkerColors(); // CẬP NHẬT MÀU SAU KHI THÊM
    }
}

function removeBlockedItem(type, index) {
    if (type === 'node') window.blockedNodes.splice(index, 1);
    if (type === 'edge') window.blockedEdges.splice(index, 1);
    updateBlockedListUI();
    updateMarkerColors(); // CẬP NHẬT MÀU SAU KHI XÓA
}

document.getElementById('btn-clear-blocks').addEventListener('click', () => {
    window.blockedNodes = [];
    window.blockedEdges = [];
    updateBlockedListUI();
    updateMarkerColors(); // CẬP NHẬT MÀU SAU KHI XÓA TẤT CẢ
});

function updateBlockedListUI() {
    const listEl = document.getElementById('blocked-list');
    listEl.innerHTML = ''; // Xóa cũ

    if (window.blockedNodes.length === 0 && window.blockedEdges.length === 0) {
        listEl.innerHTML = '<li class="empty-msg">Chưa có trạm/tuyến nào bị khóa.</li>';
        return;
    }

    // Hiển thị các Trạm bị khóa
    window.blockedNodes.forEach((node, idx) => {
        const li = document.createElement('li');
        li.innerHTML = `<span>🚉 <b>${node}</b></span> <span class="remove-block" onclick="removeBlockedItem('node', ${idx})">✕</span>`;
        listEl.appendChild(li);
    });

    // Hiển thị các Tuyến bị khóa
    window.blockedEdges.forEach((edge, idx) => {
        const li = document.createElement('li');
        li.innerHTML = `<span>🛤️ <b>${edge[0]}</b> ➝ <b>${edge[1]}</b></span> <span class="remove-block" onclick="removeBlockedItem('edge', ${idx})">✕</span>`;
        listEl.appendChild(li);
    });
}

// ==========================================
// 5. VẼ LỘ TRÌNH LÊN BẢN ĐỒ (RENDER PATH)
// ==========================================

// Hàm phụ trợ: Dịch chuỗi "LINESTRING(lon lat, lon lat)" thành mảng [[lat, lon], ...] cho Leaflet
function parseWKT(wktString) {
    if (!wktString || typeof wktString !== 'string' || !wktString.includes('LINESTRING')) return null;
    try {
        const coordsStr = wktString.replace('LINESTRING', '').replace(/\(/g, '').replace(/\)/g, '').trim();
        const points = coordsStr.split(',');
        return points.map(p => {
            const [lon, lat] = p.trim().split(' ');
            return [parseFloat(lat), parseFloat(lon)];
        });
    } catch (e) {
        return null;
    }
}

window.drawRouteOnMap = function(segments) {
    routeLayerGroup.clearLayers(); // Xóa đường cũ

    segments.forEach((segment, index) => {
        // Bỏ qua các cạnh đỗ bến và chờ tàu (vì chúng không có di chuyển vật lý)
        if (segment.type === 'wait' || segment.type === 'dwell') return;

        let latlngs = [];

        // 1. Nếu có quỹ đạo thực tế (WKT)
        if (segment.geometry) {
            latlngs = parseWKT(segment.geometry);
        }
        
        // 2. Nếu không có quỹ đạo (hoặc là đi bộ), vẽ đường thẳng nối 2 điểm đầu cuối
        if ((!latlngs || latlngs.length === 0) && segment.from_coords && segment.to_coords) {
            latlngs = [segment.from_coords, segment.to_coords];
        }

        if (latlngs && latlngs.length > 0) {
            let lineColor = '#e74c3c'; // Đỏ nổi bật cho tàu chạy (ride)
            let dashStyle = null;

            if (segment.type.includes('walk')) {
                lineColor = '#f39c12'; // Cam cho đi bộ
                dashStyle = '10, 10';  // Nét đứt to
            }

            // KỸ THUẬT VẼ "PHÁT SÁNG": Vẽ 1 đường viền dày màu trắng/xám mờ ở dưới
            L.polyline(latlngs, {
                color: '#ffffff',
                weight: 8,
                opacity: 0.8,
                lineJoin: 'round'
            }).addTo(routeLayerGroup);

            // Sau đó vẽ đường chính mỏng hơn, có màu đè lên trên
            const mainLine = L.polyline(latlngs, {
                color: lineColor,
                weight: 5,
                opacity: 0.9,
                dashArray: dashStyle,
                lineJoin: 'round'
            }).addTo(routeLayerGroup);

            // Gắn Tooltip khi trỏ chuột vào đoạn đường
            let tooltipText = segment.type === 'ride' 
                ? `🚆 Tuyến ${segment.route || ''} (${segment.duration_mins}p)` 
                : `🚶 Đi bộ (${segment.duration_mins}p)`;
            mainLine.bindTooltip(tooltipText, { sticky: true });

            // Gắn sự kiện KHÓA TUYẾN khi click chuột phải
            if (segment.type === 'ride' && segment.from_node && segment.to_node) {
                mainLine.on('contextmenu', function() {
                    if (confirm(`Bạn có muốn KHÓA chặng tàu này không?`)) {
                        // Gọi hàm thêm vào danh sách chặn
                        addBlockedEdge(segment.from_node, segment.to_node);
                    }
                });
            }
        }
    });

    // Vẽ đánh dấu (Marker) các điểm chuyển trạm (chỉ chấm nhỏ cho đẹp)
    segments.forEach(segment => {
        if (segment.type === 'walk' && segment.from_coords) {
            L.circleMarker(segment.from_coords, {
                radius: 4, color: '#333', fillColor: '#fff', fillOpacity: 1, weight: 2
            }).bindTooltip("Đổi chuyến/Đi bộ").addTo(routeLayerGroup);
        }
    });

    // Tự động zoom bản đồ vừa vặn với toàn bộ lộ trình
    if (routeLayerGroup.getLayers().length > 0) {
        map.fitBounds(routeLayerGroup.getBounds(), { padding: [50, 50] });
    }
};

// ==========================================
// 6. LAYER TÙY CHỌN: MẠNG LƯỚI TÀU & NHÀ GA
// ==========================================

// --- 1. Toggle Mạng lưới tàu (OpenRailwayMap) ---
const networkLayer = L.tileLayer('https://{s}.tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png', {
    maxZoom: 19, 
    opacity: 0.65
});

document.getElementById('toggle-network').addEventListener('click', function() {
    this.classList.toggle('active');
    if (this.classList.contains('active')) {
        this.innerText = "🚆 Ẩn mạng lưới tàu";
        map.addLayer(networkLayer);
    } else {
        this.innerText = "🚆 Hiện tất cả mạng lưới tàu";
        map.removeLayer(networkLayer);
    }
});

// --- 2. Toggle Chấm đen Nhà ga (Fetch API) ---
const stationsLayer = L.layerGroup();
let isStationsLoaded = false;

document.getElementById('toggle-stations').addEventListener('click', async function() {
    this.classList.toggle('active');
    
    if (this.classList.contains('active')) {
        this.innerText = "⚫ Đang tải dữ liệu...";
        
        if (!isStationsLoaded) {
            try {
                const res = await fetch('http://127.0.0.1:8000/api/v1/stations');
                const data = await res.json();
                
                // Vẽ các chấm đen kèm theo tính năng KHÓA trực tiếp bằng chuột phải
                // Vẽ các chấm đen kèm theo tính năng KHÓA trực tiếp bằng chuột phải
                data.stations.forEach(station => {
                    // Kiểm tra xem ga này có đang bị khóa từ trước không
                    const isBlocked = window.blockedNodes.includes(station.name);
                    
                    const marker = L.circleMarker([station.lat, station.lon], {
                        radius: isBlocked ? 5 : 4,
                        color: isBlocked ? '#e67e22' : '#000',
                        fillColor: isBlocked ? '#f1c40f' : '#000',
                        fillOpacity: 1,
                        weight: isBlocked ? 2 : 1,
                        interactive: true 
                    })
                    .bindTooltip(`<b>${station.name}</b>`, {
                        direction: 'top',
                        offset: [0, -5],
                        className: 'station-tooltip',
                        opacity: 0.9
                    });

                    marker.on('contextmenu', function(event) {
                        L.DomEvent.stopPropagation(event);
                        
                        // Nếu ga ĐÃ BỊ KHÓA, click chuột phải sẽ HỎI MỞ KHÓA
                        if (window.blockedNodes.includes(station.name)) {
                            if (confirm(`🔓 Bạn có muốn BỎ KHÓA nhà ga [${station.name}] này không?`)) {
                                const idx = window.blockedNodes.indexOf(station.name);
                                removeBlockedItem('node', idx);
                            }
                        } else {
                            // Nếu ga CHƯA KHÓA, click chuột phải sẽ HỎI KHÓA
                            if (confirm(`🛡️ Bạn có chắc chắn muốn KHÓA nhà ga [${station.name}] này không?`)) {
                                addBlockedNode(station.name);
                            }
                        }
                    });
                    
                    // Lưu marker vào Dictionary để truy xuất siêu tốc O(1) khi cần đổi màu
                    window.stationMarkers[station.name] = marker;
                    marker.addTo(stationsLayer);
                });
                isStationsLoaded = true;
            } catch (err) {
                alert("❌ Lỗi: Không thể kết nối tới Backend để lấy dữ liệu nhà ga.");
                this.classList.remove('active');
                this.innerText = "⚫ Hiện tất cả nhà ga";
                return;
            }
        }
        
        map.addLayer(stationsLayer);
        this.innerText = "⚫ Ẩn nhà ga";
    } else {
        map.removeLayer(stationsLayer);
        this.innerText = "⚫ Hiện tất cả nhà ga";
    }
});