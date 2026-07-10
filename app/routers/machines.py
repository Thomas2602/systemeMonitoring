from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import crud, schemas
from app.routers.auth_dependency import require_admin

router = APIRouter(prefix="/api/v1/machines", tags=["machines"])


@router.get("", response_model=list[schemas.MachineOut], dependencies=[Depends(require_admin)])
def list_machines(db: Session = Depends(get_db)):
    return crud.list_machines(db)


@router.get("/{machine_id}", response_model=schemas.MachineOut, dependencies=[Depends(require_admin)])
def get_machine(machine_id: int, db: Session = Depends(get_db)):
    machine = crud.get_machine(db, machine_id)
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine introuvable")
    return machine
