"""
One error class for the whole app.

Services raise AppError("message", 409). The Flask error handler in app.py
turns it into a JSON reply with that status code.
"""


class AppError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code

    def to_dict(self):
        return {"error": self.message}


class NotFound(AppError):
    def __init__(self, message):
        super().__init__(message, 404)


class Conflict(AppError):
    def __init__(self, message):
        super().__init__(message, 409)


class Invalid(AppError):
    def __init__(self, message):
        super().__init__(message, 422)
