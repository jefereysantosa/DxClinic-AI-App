from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status_code)


def _handle_api_error(_: Request, error: ApiError) -> JSONResponse:
    return _response(error.status_code, error.code, error.message)


def _handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
    # Hanya nama field yang dikirim balik, karena isi keluhan tidak boleh ikut muncul di error.
    fields = sorted({".".join(str(part) for part in item["loc"][1:]) for item in error.errors()})
    return _response(422, "VALIDATION_ERROR", f"Periksa kembali isian: {', '.join(fields)}")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _handle_api_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
