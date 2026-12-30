from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    tavily_api_key: str
    groq_api_key: str = ""
    serpapi_api_key: str = ""
    serpapi_url: str = "https://serpapi.com"
    groq_model: str = "openai/gpt-oss-120b"
    place_search_url: str = "https://nominatim.openstreetmap.org/search"
    route_url: str = "https://router.project-osrm.org/route/v1/driving"


settings = Settings()
