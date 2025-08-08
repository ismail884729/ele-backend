from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from .. import crud, schemas, models
from ..database import get_db
from ..auth import get_current_user # Changed to get_current_user

router = APIRouter()

@router.get("/reports", response_model=schemas.ReportResponse)
async def get_admin_reports(
    reportType: schemas.ReportType = Query(..., description="Type of report to generate"),
    timePeriod: schemas.TimePeriod = Query(..., description="Time period for the report"),
    startDate: Optional[datetime] = Query(None, description="Start date for custom time period (YYYY-MM-DD)"),
    endDate: Optional[datetime] = Query(None, description="End date for custom time period (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user) # Changed to current_user
):
    """
    Generates various administrative reports based on specified type and time period.
    Requires admin authentication.
    """
    # Ensure the current user is an admin
    if current_user.role != models.UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can access reports."
        )

    if timePeriod == schemas.TimePeriod.CUSTOM:
        if not startDate or not endDate:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="startDate and endDate are required for custom timePeriod."
            )
        if startDate >= endDate:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="startDate must be before endDate."
            )
    else:
        # Calculate start and end dates based on predefined time periods
        today = datetime.utcnow().date()
        if timePeriod == schemas.TimePeriod.DAILY:
            startDate = datetime.combine(today, datetime.min.time())
            endDate = datetime.combine(today, datetime.max.time())
        elif timePeriod == schemas.TimePeriod.WEEKLY:
            startDate = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time())
            endDate = datetime.combine(today + timedelta(days=(6 - today.weekday())), datetime.max.time())
        elif timePeriod == schemas.TimePeriod.MONTHLY:
            startDate = datetime.combine(today.replace(day=1), datetime.min.time())
            endDate = datetime.combine(today.replace(day=1, month=today.month % 12 + 1) - timedelta(days=1), datetime.max.time())
        elif timePeriod == schemas.TimePeriod.QUARTERLY:
            current_quarter = (today.month - 1) // 3 + 1
            start_month = 3 * current_quarter - 2
            startDate = datetime.combine(today.replace(month=start_month, day=1), datetime.min.time())
            endDate = datetime.combine(today.replace(month=start_month + 2, day=1) + timedelta(days=32) - timedelta(days=1), datetime.max.time()) # Go to next month and subtract 1 day
        elif timePeriod == schemas.TimePeriod.YEARLY:
            startDate = datetime.combine(today.replace(month=1, day=1), datetime.min.time())
            endDate = datetime.combine(today.replace(month=12, day=31), datetime.max.time())
    
    report_data = {}
    if reportType == schemas.ReportType.REVENUE:
        report_data = crud.get_revenue_report(db, startDate, endDate)
    elif reportType == schemas.ReportType.DEVICES:
        report_data = crud.get_devices_report(db, startDate, endDate)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reportType provided. Supported types are 'revenue' and 'devices'."
        )
    
    return schemas.ReportResponse(
        tableData=report_data.get("tableData", []),
        summaryData=report_data.get("summaryData", {})
    )
