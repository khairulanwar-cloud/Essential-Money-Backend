from datetime import datetime, timedelta

def get_month_days(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (datetime(year, month + 1, 1) - datetime(year, month, 1)).days

def get_salary_date(year: int, month: int, salary_day: int) -> datetime:
    max_days = get_month_days(year, month)
    day = min(salary_day, max_days)
    return datetime(year, month, day)

def get_period_bounds_by_offset(base_date: datetime, salary_day: int, offset: int):
    # 1. Find the current period start date
    # Get the salary date for the current calendar month
    curr_sal_date = get_salary_date(base_date.year, base_date.month, salary_day)
    
    if base_date >= curr_sal_date:
        start_year = base_date.year
        start_month = base_date.month
    else:
        # Go back 1 month
        if base_date.month == 1:
            start_year = base_date.year - 1
            start_month = 12
        else:
            start_year = base_date.year
            start_month = base_date.month - 1
            
    # Apply offset in months
    total_months = start_year * 12 + (start_month - 1) + offset
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    
    # Calculate bounds for new_year, new_month
    start_date = get_salary_date(new_year, new_month, salary_day)
    
    # End date is start date of next month minus 1 day
    next_total_months = new_year * 12 + (new_month - 1) + 1
    next_year = next_total_months // 12
    next_month = (next_total_months % 12) + 1
    end_date = get_salary_date(next_year, next_month, salary_day) - timedelta(days=1)
    
    return start_date, end_date

def get_date_bounds_for_period(salary_day: int, period_type: str, custom_start: str = None, custom_end: str = None):
    now = datetime.today()
    # Normalize time to midnight
    now = datetime(now.year, now.month, now.day)
    
    if period_type == "current_salary":
        return get_period_bounds_by_offset(now, salary_day, 0)
    elif period_type == "previous_salary":
        return get_period_bounds_by_offset(now, salary_day, -1)
    elif period_type == "last_3_salary":
        # Starts 2 periods ago, ends at current period end
        start_date, _ = get_period_bounds_by_offset(now, salary_day, -2)
        _, end_date = get_period_bounds_by_offset(now, salary_day, 0)
        return start_date, end_date
    elif period_type == "last_6_salary":
        # Starts 5 periods ago, ends at current period end
        start_date, _ = get_period_bounds_by_offset(now, salary_day, -5)
        _, end_date = get_period_bounds_by_offset(now, salary_day, 0)
        return start_date, end_date
    elif period_type == "current_month":
        start_date = datetime(now.year, now.month, 1)
        end_date = datetime(now.year, now.month, get_month_days(now.year, now.month))
        return start_date, end_date
    elif period_type == "last_month":
        if now.month == 1:
            prev_year = now.year - 1
            prev_month = 12
        else:
            prev_year = now.year
            prev_month = now.month - 1
        start_date = datetime(prev_year, prev_month, 1)
        end_date = datetime(prev_year, prev_month, get_month_days(prev_year, prev_month))
        return start_date, end_date
    elif period_type == "custom":
        if custom_start and custom_end:
            try:
                start_date = datetime.strptime(custom_start, "%Y-%m-%d")
                end_date = datetime.strptime(custom_end, "%Y-%m-%d")
                return start_date, end_date
            except Exception:
                pass
        # Fallback to current salary
        return get_period_bounds_by_offset(now, salary_day, 0)
    
    return get_period_bounds_by_offset(now, salary_day, 0)
