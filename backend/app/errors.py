from http import HTTPStatus

from fastapi.responses import JSONResponse


def error_response(status, message, request_id, headers=None):
    code = HTTPStatus(status).name.lower()
    error = {"code": code, "message": message, "request_id": request_id}
    return JSONResponse({"error": error}, status_code=status, headers=headers)
