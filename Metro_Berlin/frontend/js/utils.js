// Chuyển đổi chuỗi giờ "08:30" thành tổng số giây từ nửa đêm (30600)
function timeStringToSeconds(timeStr) {
    const parts = timeStr.split(':');
    return parseInt(parts[0]) * 3600 + parseInt(parts[1]) * 60;
}

// Chuyển tổng số giây thành format "HH:MM"
function secondsToTimeString(seconds) {
    const h = Math.floor(seconds / 3600).toString().padStart(2, '0');
    const m = Math.floor((seconds % 3600) / 60).toString().padStart(2, '0');
    return `${h}:${m}`;
}