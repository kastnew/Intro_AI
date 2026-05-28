document.getElementById('routing-form').addEventListener('submit', async function(e) {
    e.preventDefault();

    const btnSubmit = document.getElementById('btn-find-route');
    const statusMsg = document.getElementById('status-message');
    const resultsContainer = document.getElementById('results-container');
    
    // Thu thập dữ liệu
    const startLat = parseFloat(document.getElementById('start-lat').value);
    const startLon = parseFloat(document.getElementById('start-lon').value);
    const endLat = parseFloat(document.getElementById('end-lat').value);
    const endLon = parseFloat(document.getElementById('end-lon').value);
    const timeStr = document.getElementById('start-time').value;
    const maxTransfers = parseInt(document.getElementById('max-transfers').value);

    // Validate
    if (isNaN(startLat) || isNaN(endLat)) {
        statusMsg.innerText = "❌ Vui lòng chọn điểm xuất phát và điểm đích trên bản đồ!";
        return;
    }

    const payload = {
        start_lat: startLat,
        start_lon: startLon,
        end_lat: endLat,
        end_lon: endLon,
        start_time_sec: timeStringToSeconds(timeStr),
        max_transfers: maxTransfers,
        max_wait_limit: 3600,
        disabled_node_names: window.blockedNodes,
        disabled_edges: window.blockedEdges
    };

    try {
        btnSubmit.innerText = "⏳ Đang tính toán...";
        btnSubmit.disabled = true;
        statusMsg.innerText = "";
        resultsContainer.classList.add('hidden');

        // Gọi Backend API
        const response = await fetch('http://127.0.0.1:8000/api/v1/find-path', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Có lỗi xảy ra khi tìm đường.");
        }

        // Render Kết quả Thống kê
        document.getElementById('route-summary').innerHTML = `
            <p>⏱️ Tổng thời gian: <b>${data.summary.total_time_mins} phút</b></p>
            <p>📏 Quãng đường: <b>${data.summary.total_distance_meters} m</b></p>
            <p>🔄 Số lần chuyển trạm: <b>${data.summary.total_transfers}</b></p>
            <p>🚶 Chờ đợi & Đi bộ: <b>${Math.round(data.summary.total_wait_walk_seconds / 60)} phút</b></p>
        `;

        // Render Chi tiết từng chặng
        const segmentsHtml = data.segments.map(seg => {
            let icon = '🚆';
            let title = `Tuyến ${seg.route || 'Không rõ'}`;
            if (seg.type.includes('walk')) { icon = '🚶'; title = 'Đi bộ'; }
            if (seg.type === 'wait' || seg.type === 'dwell') { icon = '⏳'; title = 'Chờ tàu'; }

            return `
                <div class="segment-card ${seg.type.replace('_to_destination', '').replace('_from_origin', '')}">
                    <strong>${icon} ${title}</strong> (${seg.duration_mins} phút)<br>
                    <small>Từ: ${secondsToTimeString(seg.start_time)} ➝ ${secondsToTimeString(seg.end_time)}</small>
                </div>
            `;
        }).join('');
        
        document.getElementById('route-segments').innerHTML = segmentsHtml;
        resultsContainer.classList.remove('hidden');

        // Gọi hàm bên map.js để vẽ lên bản đồ
        if (window.drawRouteOnMap) {
            window.drawRouteOnMap(data.segments);
        }

    } catch (error) {
        statusMsg.innerText = `❌ ${error.message}`;
    } finally {
        btnSubmit.innerText = "🔍 Tìm đường tối ưu";
        btnSubmit.disabled = false;
    }
});