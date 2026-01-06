from fastapi import APIRouter, HTTPException, status, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from typing import List
from src.api.db.database import get_db
from src.api.security.security import get_current_user
from src.api.models.user.user import User
from src.api.models.notification.notification import Notification
from src.api.utils.websocket_manager import manager
from src.api.services.notification_service import NotificationService
from src.api.schema.notification.notification import (
    SMSNotification,
    EmailNotification,
    NotificationResponse,
    NotificationInDB
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["Notifications"])

@router.get("/history", response_model=List[NotificationInDB])
def get_notification_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Fetch notification history for the current user"""
    return db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).order_by(Notification.created_at.desc()).all()

@router.patch("/{notification_id}/read")
def mark_as_read(
    notification_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark a specific notification as read"""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()
    
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    
    notification.is_read = True
    db.commit()
    return {"status": "success"}

@router.get("/unread-count")
def get_unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get the count of unread notifications for the current user"""
    count = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).count()
    return {"unread_count": count}

@router.patch("/mark-all-read")
def mark_all_as_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark all notifications as read for the current user"""
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).update({"is_read": True})
    db.commit()
    return {"status": "success", "message": "All notifications marked as read"}

@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str, token: str = None):
    """WebSocket endpoint for real-time notifications with optional token validation"""
    # For production, you should validate the token here.
    # Standard browse WS doesn't support headers, so token is usually passed as query param.
    if token:
        from src.api.security.security import decode_access_token
        payload = decode_access_token(token)
        if not payload or (str(payload.get("user_id")) != str(user_id) and str(payload.get("sub")) != str(user_id)):
             await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
             return

    await manager.connect(user_id, websocket)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)

@router.post("/sms", response_model=NotificationResponse)
def send_sms(notification: SMSNotification):
    """Send a standalone SMS notification"""
    try:
        service = NotificationService()
        sms_sid = service.send_sms(notification.to_phone, notification.message)
        
        if sms_sid:
            return {
                "status": "success",
                "message": "SMS sent successfully",
                "sms_sid": sms_sid
            }
        else:
            raise HTTPException(
                status_code=500, 
                detail="Failed to send SMS"
            )
    except Exception as e:
        logger.error(f"Error sending SMS: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/email", response_model=NotificationResponse)
async def send_email(notification: EmailNotification):
    """Send a standalone email notification"""
    try:
        from src.api.services.email_service import EmailService
        await EmailService.send_email(
            notification.subject,
            notification.to_email,
            notification.body
        )
        return {
            "status": "success",
            "message": "Email sent successfully",
            "sms_sid": None
        }
    except Exception as e:
        logger.error(f"Error sending email: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

