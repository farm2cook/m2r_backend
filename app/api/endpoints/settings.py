from typing import Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import schemas
from app.api import deps
from app.models.settings import Configuration, ShippingMethod, DeliveryZone

router = APIRouter()

# --- Configurations ---

@router.get("/configs")
def read_configs(db: Session = Depends(deps.get_db)):
    return {c.key: c.value for c in db.query(Configuration).all()}

@router.get("/configs/details", response_model=List[schemas.ConfigOut])
def read_config_details(db: Session = Depends(deps.get_db)):
    return db.query(Configuration).all()

@router.put("/configs")
def update_config(config: schemas.ConfigUpdate, db: Session = Depends(deps.get_db), current_user = Depends(deps.get_current_active_superuser)):
    db_obj = db.query(Configuration).filter(Configuration.key == config.key).first()
    if not db_obj:
        db_obj = Configuration(key=config.key, value=config.value, description=config.description)
        db.add(db_obj)
    else:
        db_obj.value = config.value
        if config.description:
            db_obj.description = config.description
    db.commit()
    return {"status": "success"}

# --- Shipping ---

@router.get("/shipping", response_model=List[schemas.ShippingMethodOut])
def read_shipping_methods(db: Session = Depends(deps.get_db)):
    return db.query(ShippingMethod).all()

@router.post("/shipping", response_model=schemas.ShippingMethodOut)
def create_shipping_method(
    method_in: schemas.ShippingMethodCreate, 
    db: Session = Depends(deps.get_db),
    current_user = Depends(deps.get_current_active_superuser)
):
    db_obj = ShippingMethod(**method_in.dict())
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.get("/shipping/{shipping_id}", response_model=schemas.ShippingMethodOut)
def read_shipping_method(
    shipping_id: int, 
    db: Session = Depends(deps.get_db)
):
    """Get shipping method by ID."""
    method = db.query(ShippingMethod).filter(ShippingMethod.id == shipping_id).first()
    if not method:
        raise HTTPException(status_code=404, detail="Shipping method not found")
    return method

@router.put("/shipping/{shipping_id}", response_model=schemas.ShippingMethodOut)
def update_shipping_method(
    shipping_id: int,
    method_in: schemas.ShippingMethodUpdate,
    db: Session = Depends(deps.get_db),
    current_user = Depends(deps.get_current_active_superuser)
):
    """Update a shipping method."""
    method = db.query(ShippingMethod).filter(ShippingMethod.id == shipping_id).first()
    if not method:
        raise HTTPException(status_code=404, detail="Shipping method not found")
    
    update_data = method_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(method, field, value)
    
    db.add(method)
    db.commit()
    db.refresh(method)
    return method

@router.delete("/shipping/{shipping_id}", response_model=schemas.ShippingMethodOut)
def delete_shipping_method(
    shipping_id: int,
    db: Session = Depends(deps.get_db),
    current_user = Depends(deps.get_current_active_superuser)
):
    """Delete a shipping method."""
    method = db.query(ShippingMethod).filter(ShippingMethod.id == shipping_id).first()
    if not method:
        raise HTTPException(status_code=404, detail="Shipping method not found")
    
    db.delete(method)
    db.commit()
    return method

# --- Delivery Zones ---
@router.get("/delivery-zones", response_model=List[schemas.DeliveryZoneOut])
def read_delivery_zones(db: Session = Depends(deps.get_db)):
    return db.query(DeliveryZone).all()

@router.post("/delivery-zones", response_model=schemas.DeliveryZoneOut)
def create_delivery_zone(
    zone_in: schemas.DeliveryZoneCreate,
    db: Session = Depends(deps.get_db),
    current_user = Depends(deps.get_current_active_superuser),
):
    db_obj = DeliveryZone(**zone_in.dict())
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.put("/delivery-zones/{zone_id}", response_model=schemas.DeliveryZoneOut)
def update_delivery_zone(
    zone_id: int,
    zone_in: schemas.DeliveryZoneUpdate,
    db: Session = Depends(deps.get_db),
    current_user = Depends(deps.get_current_active_superuser),
):
    zone = db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Delivery zone not found")
    
    update_data = zone_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(zone, field, value)
    
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return zone

@router.delete("/delivery-zones/{zone_id}", response_model=schemas.DeliveryZoneOut)
def delete_delivery_zone(
    zone_id: int,
    db: Session = Depends(deps.get_db),
    current_user = Depends(deps.get_current_active_superuser),
):
    zone = db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Delivery zone not found")
    
    db.delete(zone)
    db.commit()
    return zone
