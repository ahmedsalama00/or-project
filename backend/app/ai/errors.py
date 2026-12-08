class AIUnavailableError(Exception):
    """Raised when Gemini API fails after retries or is missing configuration."""