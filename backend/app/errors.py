class AppError(Exception):
    def __init__(self, code: str, message: str, safe_alternatives: list | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.safe_alternatives = safe_alternatives or []
