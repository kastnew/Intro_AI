// /**
//  * api.js - Chỉ chịu trách nhiệm kết nối mạng và bắt lỗi
//  */
// const API_URL = "http://127.0.0.1:8000/api/v1/find-path";

// async function calculateRoute(start, target) {
//     let departureTime = document.getElementById('departure-time').value;
//     if (departureTime.length === 5) departureTime += ":00";

//     document.getElementById('results').classList.remove('hidden');
//     document.getElementById('path-list').innerHTML = '<p style="color: #f39c12; font-weight: bold;">⏳ Đang tính toán tuyến đường...</p>';
    
//     const requestData = {
//         start_lat: start.lat,
//         start_lon: start.lng,
//         target_lat: target.lat,
//         target_lon: target.lng,
//         departure_time: departureTime
//     };

//     try {
//         const response = await fetch(API_URL, {
//             method: 'POST',
//             headers: { 'Content-Type': 'application/json' },
//             body: JSON.stringify(requestData)
//         });

//         const data = await response.json();

//         if (!response.ok) throw new Error(data.detail || "Có lỗi xảy ra khi tìm đường.");

//         // Gọi các hàm từ utils.js
//         displayResults(data.summary, data.path);
//         drawRouteOnMap(data.path);

//     } catch (error) {
//         console.error("Lỗi API:", error);
//         document.getElementById('path-list').innerHTML = `<p style="color: red; font-weight: bold;">❌ ${error.message}</p>`;
//     }
// }

/**
 * api.js - Chỉ chịu trách nhiệm kết nối mạng và bắt lỗi
 */

// Định nghĩa base URL để dễ quản lý các endpoint khác nhau
const BASE_URL = "http://127.0.0.1:8000/api/v1";
const FIND_PATH_URL = `${BASE_URL}/find-path`;
const STATIONS_URL = `${BASE_URL}/stations`; // Endpoint mới tạo ở backend

// ==========================================
// HÀM MỚI: Tải danh sách các trạm
// ==========================================
async function fetchStations() {
    try {
        const response = await fetch(STATIONS_URL, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Có lỗi xảy ra khi tải danh sách trạm.");
        }

        console.log(`Đã tải thành công ${data.total_stations} trạm từ server.`);
        return data.stations; // Trả về mảng các trạm để map.js sử dụng

    } catch (error) {
        console.error("Lỗi API tải trạm:", error);
        // Trả về mảng rỗng để không làm crash frontend nếu gọi API thất bại
        return [];
    }
}

// ==========================================
// HÀM CŨ: Tìm đường đi
// ==========================================
async function calculateRoute(start, target) {
    let departureTime = document.getElementById('departure-time').value;
    if (departureTime.length === 5) departureTime += ":00";

    document.getElementById('results').classList.remove('hidden');
    document.getElementById('path-list').innerHTML = '<p style="color: #f39c12; font-weight: bold;">⏳ Đang tính toán tuyến đường...</p>';
    
    const requestData = {
        start_lat: start.lat,
        start_lon: start.lng,
        target_lat: target.lat,
        target_lon: target.lng,
        departure_time: departureTime
    };

    try {
        const response = await fetch(FIND_PATH_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });

        const data = await response.json();

        if (!response.ok) throw new Error(data.detail || "Có lỗi xảy ra khi tìm đường.");

        // Gọi các hàm từ utils.js và map.js
        displayResults(data.summary, data.path);
        drawRouteOnMap(data.path);

    } catch (error) {
        console.error("Lỗi API:", error);
        document.getElementById('path-list').innerHTML = `<p style="color: red; font-weight: bold;">❌ ${error.message}</p>`;
    }
}