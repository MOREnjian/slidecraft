from fastapi import Request
from fastapi.responses import JSONResponse

from slidecraft_backend.domain.errors import ApplicationError


async def application_error_handler(
    _: Request,
    exc: ApplicationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )
