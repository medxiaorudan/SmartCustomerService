import logging
import os
import time
from types import SimpleNamespace

import datetime
import jwt
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from jwt import ExpiredSignatureError, InvalidTokenError

from config import ADMIN_PASSWORD, DATA_DIR, JWT_SECRET
from handler import qa_initiate_function, qa_stream, source_data_handle
from interfaces.data_classes import ApiAdminPayloads, ApiUserPayloads, ApiAdminLogIn

_in_flight = 0
_last_activity_ms = int(time.time() * 1000)


def _get_allowed_origins() -> list[str]:
    raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000")
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    if not origins:
        raise RuntimeError("ALLOWED_ORIGINS must contain at least one origin")
    return origins

tags_metadata = [
    {
        "name": "Admin Upload",
        "description": "Admin upload company information"
    },
    {
        "name": "User Chat",
        "description": "User start chatting with smart customer services"
    },
    {
        "name": "User Chat Stream",
        "description": "User start chatting with smart customer services in stream"
    }
]

app = FastAPI(openapi_tags=tags_metadata)

# origins = [
#     "http://localhost:3000",   # Local frontend
#     "https://829c-82-183-1-59.ngrok-free.app"  # NGROK Backend URL
# ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def track_activity(request: Request, call_next):
    global _in_flight, _last_activity_ms

    if request.url.path == "/health":
        return await call_next(request)

    _in_flight += 1
    try:
        response = await call_next(request)
    finally:
        _in_flight -= 1
        _last_activity_ms = int(time.time() * 1000)
    return response

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    print("headers", request.headers, "\n")
    print("query_params", request.query_params, "\n")
    exc_str = f'{exc}'.replace('\n', ' ').replace('   ', ' ')
    logging.error(f"{request}: {exc_str}")
    content = {'status_code': 10422, 'message': exc_str, 'data': None}
    return JSONResponse(content=content, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


def get_and_verify_token(password: str):
    if password == ADMIN_PASSWORD:
        payload = {
            'user_id': 1,
            'username': 'admin',
            'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1)
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
        print("Generated JWT Token:", token)
        return token
    raise HTTPException(status_code=401, detail="Wrong password")


def verify_token(request):
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    jwt_token = auth_header.replace('Bearer ', '')
    print(f"JWT Token received: {jwt_token}")

    try:
        payload = jwt.decode(jwt_token, JWT_SECRET, algorithms=['HS256'])
        print(f"Decoded JWT Payload: {payload}")

        if payload['user_id'] == 1:
            return True
        raise HTTPException(status_code=401, detail="Invalid user ID")

    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except InvalidTokenError as e:
        print(f"Invalid Token Error: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")


@app.post("/get_token_test", tags=["JWT Token Test"])
async def get_token_test(login_information: ApiAdminLogIn):
    token = get_and_verify_token(login_information.password)
    dict_request = {"headers": {"Authorization": "Bearer " + token}}
    request = SimpleNamespace(**dict_request)
    verify_token(request)


@app.post("/get_token", tags=["Get Token"])
async def get_token(login_information: ApiAdminLogIn):
    return get_and_verify_token(login_information.password)



@app.put("/admin/input_data", tags=["Admin Upload"])
async def data_handle(input_data: ApiAdminPayloads, request: Request):
    print("data_handle")
    verify_token(request)
    print("after auth")

    valid_source_data = await source_data_handle(input_data)

    if not valid_source_data:
        raise HTTPException(status_code=404, detail="Invalid input data source")

@app.get("/user/get_companies", tags=["Get Company Name List"])
async def get_company_list() -> list[str]:
    if not DATA_DIR.exists():
        return []
    return sorted(path.name for path in DATA_DIR.iterdir() if path.is_dir())


@app.get("/health", tags=["Health"])
async def health():
    return {"activeSessions": _in_flight, "lastActivityTs": _last_activity_ms}

@app.put("/user/chat", tags=["User Chat"])
async def qa_chat(qa_data: ApiUserPayloads) -> ApiUserPayloads:
    ret = await qa_initiate_function(qa_data)
    ApiUserPayloads.model_validate(ret.model_dump(), strict=True)
    return ret


@app.post("/user/chat_stream", tags=["User Chat Stream"])
async def qa_chat_streamed(data: ApiUserPayloads):
    return StreamingResponse(
        qa_stream(data),
        media_type="application/x-ndjson",
        headers={
            "X-Accel-Buffering": "no"  # Disable proxy buffering
        }
    )
