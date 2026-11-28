from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from .kineis_storage import store_message, get_latest, get_history

router = APIRouter(prefix='/kineis', tags=['Kineis'])

class PayloadRequest(BaseModel):
    payload: str
    device_id: str = 'test-device'

@router.get('/latest')
def latest():
    return {'data': get_latest()}

@router.get('/history')
def history():
    return {'data': get_history()}

@router.post('/simulate')
def simulate(request: PayloadRequest):
    try:
        return store_message(request.payload, request.device_id, 'simulation')
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
