from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    tavily_api_key: str
    # gemini_api_key: str = ""
    # gemini_model: str = "gemini-3.8-flash"
    anthropic_api_key: str = ""
    claude_model: str = "claude-haiku-5-5"
    place_search_url: str = "https://nominatim.openstreetmap.org/search"
    route_url: str = "https://router.project-osrm.org/route/v1/driving"

settings = Settings()