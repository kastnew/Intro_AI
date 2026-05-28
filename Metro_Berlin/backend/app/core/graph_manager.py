import pickle
import networkx as nx
from app.core.config import settings

class GraphManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(GraphManager, cls).__new__(cls)
            cls._instance.graph = None
            cls._instance.indexer = None
        return cls._instance

    def load_graph(self):
        if self.graph is None:
            print(f"⏳ Đang nạp đồ thị TEG từ {settings.PKL_PATH} lên bộ nhớ RAM...")
            with open(settings.PKL_PATH, "rb") as f:
                self.graph = pickle.load(f)
            print(f"✅ Nạp thành công! Đồ thị có {self.graph.number_of_nodes()} đỉnh và {self.graph.number_of_edges()} cạnh.")
            
            # Import indexer ở đây để tránh circular import
            from app.algorithms.indexer import GraphIndexer
            self.indexer = GraphIndexer(self.graph)

graph_manager = GraphManager()