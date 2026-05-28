from pathlib import Path
import json
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PORT: int = 8000
    CORS_ORIGINS: str = '["*"]'
    
    # SỬA DÒNG NÀY: Dùng __file__ (2 dấu gạch dưới) và 3 lần .parent
    PKL_PATH: str = str(Path(__file__).resolve().parent.parent.parent / "data" / "berlin_teg_graph.pkl")
    
    MAX_TRANSFERS: int = 5
    MAX_WAIT_WALK_TIME_SECONDS: int = 3600
    WALK_RADIUS_METERS: int = 1000
    WALK_SPEED_MPS: float = 1.3

    class Config:
        env_file = ".env"

    @property
    def parsed_cors_origins(self) -> list:
        return json.loads(self.CORS_ORIGINS)

settings = Settings()