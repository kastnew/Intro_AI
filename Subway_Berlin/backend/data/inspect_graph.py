import pickle
import networkx as nx

def inspect_teg_graph(filepath):
    print(f"Đang tải đồ thị từ {filepath} lên RAM. Vui lòng đợi vài giây...")
    
    # Mở và đọc file nhị phân
    with open(filepath, 'rb') as f:
        G = pickle.load(f)

    # 1. In ra thông tin tổng quan
    print("\n" + "="*30)
    print("--- TỔNG QUAN ĐỒ THỊ ---")
    print("="*30)
    print(f"Số lượng Đỉnh (Events): {G.number_of_nodes():,}")
    print(f"Số lượng Cạnh (Connections): {G.number_of_edges():,}")
    print(f"Cấu trúc dữ liệu: {type(G)}")

    # 2. Lấy mẫu 1 Đỉnh (Node) đầu tiên
    print("\n--- MẪU DỮ LIỆU 1 ĐỈNH (NODE) ---")
    # Lấy iterator của nodes kèm theo data, và cắt ra phần tử đầu tiên
    sample_node_id, sample_node_data = next(iter(G.nodes(data=True)))
    print(f"- ID Đỉnh: {sample_node_id}")
    print("- Các thuộc tính:")
    for key, value in sample_node_data.items():
        print(f"  + {key}: {value}")

    # 3. Lấy mẫu 1 Cạnh (Edge) đầu tiên
    print("\n--- MẪU DỮ LIỆU 1 CẠNH (EDGE) ---")
    # Tương tự, lấy phần tử đầu tiên của edges
    sample_edge_u, sample_edge_v, sample_edge_data = next(iter(G.edges(data=True)))
    print(f"- Đỉnh xuất phát (Source): {sample_edge_u}")
    print(f"- Đỉnh đích (Target): {sample_edge_v}")
    print("- Các thuộc tính:")
    for key, value in sample_edge_data.items():
        # Rút gọn geometry nếu nó quá dài
        if key == 'geometry' and isinstance(value, str) and len(value) > 50:
            print(f"  + {key}: {value[:50]}... (đã rút gọn)")
        else:
            print(f"  + {key}: {value}")

    return G

if __name__ == "__main__":
    # Đảm bảo đường dẫn này trỏ đúng tới vị trí file của bạn
    file_path = r"C:\Users\ASUS\OneDrive\Documents\Subway_Berlin\backend\data\berlin_teg_graph.pkl" 
    
    try:
        my_graph = inspect_teg_graph(file_path)
    except FileNotFoundError:
        print(f"Lỗi: Không tìm thấy file '{file_path}'. Vui lòng kiểm tra lại đường dẫn!")
    except Exception as e:
        print(f"Đã xảy ra lỗi không xác định: {e}")