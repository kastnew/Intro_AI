/**
 * utils.js - Chứa các hàm hỗ trợ độc lập, xử lý giao diện và dữ liệu
 */

// Hàm dịch chuỗi hình học từ Backend (WKT) sang mảng tọa độ Leaflet
function parseWKT(wktString) {
    if (!wktString || !wktString.includes('LINESTRING')) return [];
    
    const coordsStr = wktString.replace('LINESTRING', '').replace('(', '').replace(')', '').trim();
    if (!coordsStr) return [];

    const pairs = coordsStr.split(',');
    return pairs.map(pair => {
        const [lng, lat] = pair.trim().split(' ');
        return [parseFloat(lat), parseFloat(lng)]; 
    });
}

// Hàm format thời gian từ tổng số giây sang định dạng HH:MM
function formatTime(secondsFromMidnight) {
    const h = Math.floor(secondsFromMidnight / 3600) % 24;
    const m = Math.floor((secondsFromMidnight % 3600) / 60);
    return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}`;
}

// Hàm vẽ giao diện danh sách các bước đi ra thanh menu
function displayResults(summary, pathData) {
    document.getElementById('travel-time').innerText = summary.travel_time_minutes;
    document.getElementById('total-steps').innerText = summary.total_steps;

    const pathListEl = document.getElementById('path-list');
    pathListEl.innerHTML = ''; 

    pathData.forEach((step) => {
        if (step.action === 'dwell') return; // Bỏ qua hiển thị đỗ bến

        let icon = "🚶"; 
        let actionText = "Đi bộ";
        if (step.action === 'ride') {
            icon = "🚆";
            actionText = `Đi tàu (Tuyến ${step.route || 'Metro'})`;
        } else if (step.action === 'wait') {
            icon = "⏱️";
            actionText = "Chờ tàu";
        }

        const timeStr = formatTime(step.arrival_time);

        const stepHTML = `
            <div class="step-item">
                <b>${icon} ${actionText}</b>
                <div style="color: #555; margin-top: 5px;">
                    Đến lúc: <b>${timeStr}</b>
                </div>
            </div>
        `;
        pathListEl.insertAdjacentHTML('beforeend', stepHTML);
    });
}

// Hàm vẽ các đoạn đường polyline lên bản đồ Leaflet
function drawRouteOnMap(pathData) {
    routeLayerGroup.clearLayers();
    const allLatLngs = [];

    pathData.forEach(step => {
        if (!step.geometry) return;

        const latlngs = parseWKT(step.geometry);
        if (latlngs.length === 0) return;

        allLatLngs.push(...latlngs);

        let color = '#3498db'; 
        let dashArray = '5, 10'; 
        let weight = 4;

        if (step.action === 'ride') {
            color = '#942e70'; 
            dashArray = null;  
            weight = 5;
        }

        L.polyline(latlngs, {
            color: color,
            weight: weight,
            dashArray: dashArray,
            opacity: 0.8
        }).addTo(routeLayerGroup);
    });

    if (allLatLngs.length > 0) {
        map.fitBounds(allLatLngs, { padding: [50, 50] });
    }
}