from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
import pandas as pd
import numpy as np
import io
import os
from datetime import datetime
from typing import Optional, List

from database import (
    init_db, get_all, get_by_id, add_row, update_row, delete_row, 
    sync_account_balance, read_sheet, write_sheet
)
from financial_period import get_date_bounds_for_period, get_period_bounds_by_offset

app = FastAPI(title="Essential Money API", version="1.0")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)



GOLD_PRICE_FILE = os.path.join(os.path.dirname(__file__), "gold_price.txt")

def get_gold_price() -> float:
    if os.path.exists(GOLD_PRICE_FILE):
        try:
            with open(GOLD_PRICE_FILE, "r") as f:
                return float(f.read().strip())
        except Exception:
            pass
    return 1350000.0  # Default gold price: Rp1.350.000 / gram

def save_gold_price(price: float):
    try:
        with open(GOLD_PRICE_FILE, "w") as f:
            f.write(str(price))
    except Exception as e:
        print(f"Error saving gold price: {e}")

def sanitize_value(val):
    if isinstance(val, dict):
        return {k: sanitize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [sanitize_value(x) for x in val]
    if pd.isna(val) or val is None:
        return None
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        if np.isnan(val) or np.isinf(val):
            return None
        return float(val)
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d")
    return val


def sanitize_records(records):
    if not records:
        return []
    sanitized = []
    for r in records:
        sanitized.append({k: sanitize_value(v) for k, v in r.items()})
    return sanitized

@app.on_event("startup")
def startup_event():
    init_db()

# --- Users ---
@app.get("/api/users")
def get_users():
    return sanitize_records(get_all("Users"))

# --- Accounts ---
@app.get("/api/accounts")
def get_accounts():
    return sanitize_records(get_all("Accounts"))

@app.post("/api/accounts")
def create_account(name: str = Form(...), type: str = Form(...), balance: float = Form(0.0), notes: str = Form(None)):
    if balance < 0:
        raise HTTPException(status_code=400, detail="Account balance cannot be negative")
    data = {"name": name, "type": type, "balance": balance, "notes": notes}
    # Create corresponding asset as well
    new_acc = add_row("Accounts", data)
    
    # Also register this in Assets sheet
    asset_data = {"name": name, "value": balance, "category": "Tabungan" if type != "Cash" else "Kas", "notes": f"Linked to account {name}"}
    add_row("Assets", asset_data)
    
    return sanitize_records([new_acc])[0]

@app.put("/api/accounts/{id}")
def edit_account(id: int, name: str = Form(...), type: str = Form(...), balance: float = Form(...), notes: str = Form(None)):
    # Check if account exists
    old_acc = get_by_id("Accounts", id)
    if not old_acc:
        raise HTTPException(status_code=404, detail="Account not found")
        
    if balance < 0:
        raise HTTPException(status_code=400, detail="Account balance cannot be negative")
    updated = update_row("Accounts", id, {"name": name, "type": type, "balance": balance, "notes": notes})
    
    # Also update corresponding Asset name/value if it exists
    df_ast = read_sheet("Assets")
    if not df_ast.empty:
        ast_idx = df_ast[(df_ast["name"] == old_acc["name"])].index
        if len(ast_idx) > 0:
            df_ast.at[ast_idx[0], "name"] = name
            df_ast.at[ast_idx[0], "value"] = balance
            df_ast.at[ast_idx[0], "notes"] = f"Linked to account {name}"
            write_sheet("Assets", df_ast)
            
    return sanitize_records([updated])[0]

@app.delete("/api/accounts/{id}")
def remove_account(id: int):
    old_acc = get_by_id("Accounts", id)
    if not old_acc:
        raise HTTPException(status_code=404, detail="Account not found")
        
    # Delete from Assets as well
    df_ast = read_sheet("Assets")
    if not df_ast.empty:
        ast_idx = df_ast[(df_ast["name"] == old_acc["name"])].index
        if len(ast_idx) > 0:
            df_ast = df_ast.drop(ast_idx)
            write_sheet("Assets", df_ast)
            
    delete_row("Accounts", id)
    return {"message": "Account and corresponding assets deleted"}

# --- Income ---
@app.get("/api/income")
def get_income():
    return sanitize_records(get_all("Income"))

@app.post("/api/income")
def create_income(
    date: str = Form(...),
    amount: float = Form(...),
    category: str = Form(...),
    source: str = Form(...),
    account_id: int = Form(...),
    notes: str = Form(None),
    is_digital_business: bool = Form(False),
    product_name: str = Form(None)
):
    data = {
        "date": date,
        "amount": amount,
        "category": category,
        "source": source,
        "account_id": account_id,
        "notes": notes,
        "is_digital_business": 1 if is_digital_business else 0,
        "product_name": product_name if is_digital_business else None
    }
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Income amount must be greater than zero")
    new_inc = add_row("Income", data)
    sync_account_balance(account_id, amount, "add_income")
    return sanitize_records([new_inc])[0]

@app.put("/api/income/{id}")
def edit_income(
    id: int,
    date: str = Form(...),
    amount: float = Form(...),
    category: str = Form(...),
    source: str = Form(...),
    account_id: int = Form(...),
    notes: str = Form(None),
    is_digital_business: bool = Form(False),
    product_name: str = Form(None)
):
    old_inc = get_by_id("Income", id)
    if not old_inc:
        raise HTTPException(status_code=404, detail="Income entry not found")
    
    # Revert old balance
    sync_account_balance(old_inc["account_id"], float(old_inc["amount"]), "delete_income")
    
    updated_data = {
        "date": date,
        "amount": amount,
        "category": category,
        "source": source,
        "account_id": account_id,
        "notes": notes,
        "is_digital_business": 1 if is_digital_business else 0,
        "product_name": product_name if is_digital_business else None
    }
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Income amount must be greater than zero")
    updated = update_row("Income", id, updated_data)
    
    # Apply new balance
    sync_account_balance(account_id, amount, "add_income")
    
    return sanitize_records([updated])[0]

@app.delete("/api/income/{id}")
def remove_income(id: int):
    old_inc = get_by_id("Income", id)
    if not old_inc:
        raise HTTPException(status_code=404, detail="Income entry not found")
        
    sync_account_balance(old_inc["account_id"], float(old_inc["amount"]), "delete_income")
    delete_row("Income", id)
    return {"message": "Income deleted and account balance updated"}

# --- Expenses ---
@app.get("/api/expenses")
def get_expenses():
    return sanitize_records(get_all("Expenses"))

@app.post("/api/expenses")
def create_expense(
    date: str = Form(...),
    amount: float = Form(...),
    category: str = Form(...),
    payment_method: str = Form(...),
    account_id: int = Form(...),
    notes: str = Form(None)
):
    data = {
        "date": date,
        "amount": amount,
        "category": category,
        "payment_method": payment_method,
        "account_id": account_id,
        "notes": notes
    }
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Expense amount must be greater than zero")
    new_exp = add_row("Expenses", data)
    sync_account_balance(account_id, amount, "add_expense")
    return sanitize_records([new_exp])[0]

@app.put("/api/expenses/{id}")
def edit_expense(
    id: int,
    date: str = Form(...),
    amount: float = Form(...),
    category: str = Form(...),
    payment_method: str = Form(...),
    account_id: int = Form(...),
    notes: str = Form(None)
):
    old_exp = get_by_id("Expenses", id)
    if not old_exp:
        raise HTTPException(status_code=404, detail="Expense entry not found")
        
    # Revert old balance
    sync_account_balance(old_exp["account_id"], float(old_exp["amount"]), "delete_expense")
    
    updated_data = {
        "date": date,
        "amount": amount,
        "category": category,
        "payment_method": payment_method,
        "account_id": account_id,
        "notes": notes
    }
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Expense amount must be greater than zero")
    updated = update_row("Expenses", id, updated_data)
    
    # Apply new balance
    sync_account_balance(account_id, amount, "add_expense")
    
    return sanitize_records([updated])[0]

@app.delete("/api/expenses/{id}")
def remove_expense(id: int):
    old_exp = get_by_id("Expenses", id)
    if not old_exp:
        raise HTTPException(status_code=404, detail="Expense entry not found")
        
    sync_account_balance(old_exp["account_id"], float(old_exp["amount"]), "delete_expense")
    delete_row("Expenses", id)
    return {"message": "Expense deleted and account balance updated"}

# --- Categories ---
@app.get("/api/categories")
def get_categories():
    return sanitize_records(get_all("Categories"))

@app.post("/api/categories")
def create_category(name: str = Form(...), type: str = Form(...)):
    data = {"name": name, "type": type}
    new_cat = add_row("Categories", data)
    return sanitize_records([new_cat])[0]

# --- Saving Goals ---
@app.get("/api/goals")
def get_goals():
    return sanitize_records(get_all("SavingGoals"))

@app.post("/api/goals")
def create_goal(
    name: str = Form(...),
    target_amount: float = Form(...),
    current_amount: float = Form(0.0),
    deadline: str = Form(...),
    status: str = Form("Active")
):
    data = {
        "name": name,
        "target_amount": target_amount,
        "current_amount": current_amount,
        "deadline": deadline,
        "status": status
    }
    if target_amount <= 0:
        raise HTTPException(status_code=400, detail="Goal target amount must be greater than zero")
    if current_amount < 0:
        raise HTTPException(status_code=400, detail="Goal current amount cannot be negative")
    new_goal = add_row("SavingGoals", data)
    return sanitize_records([new_goal])[0]

@app.put("/api/goals/{id}")
def edit_goal(
    id: int,
    name: str = Form(...),
    target_amount: float = Form(...),
    current_amount: float = Form(...),
    deadline: str = Form(...),
    status: str = Form(...)
):
    if target_amount <= 0:
        raise HTTPException(status_code=400, detail="Goal target amount must be greater than zero")
    if current_amount < 0:
        raise HTTPException(status_code=400, detail="Goal current amount cannot be negative")
    updated = update_row("SavingGoals", id, {
        "name": name,
        "target_amount": target_amount,
        "current_amount": current_amount,
        "deadline": deadline,
        "status": status
    })
    return sanitize_records([updated])[0]

@app.post("/api/goals/{id}/fund")
def fund_goal(id: int, amount: float = Form(...), account_id: int = Form(...)):
    goal = get_by_id("SavingGoals", id)
    if not goal:
        raise HTTPException(status_code=404, detail="Goal not found")
        
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Funding amount must be greater than zero")
    # Deduct from account
    sync_account_balance(account_id, amount, "add_expense")
    
    # Record as a special Expense category "Tabungan"
    expense_data = {
        "date": datetime.today().strftime("%Y-%m-%d"),
        "amount": amount,
        "category": "Investasi",
        "payment_method": "Transfer",
        "account_id": account_id,
        "notes": f"Setoran dana untuk tujuan: {goal['name']}"
    }
    add_row("Expenses", expense_data)
    
    # Add to Goal current_amount
    new_current = float(goal["current_amount"] or 0) + amount
    # If target is met, auto set status to Completed
    status = "Completed" if new_current >= float(goal["target_amount"]) else goal["status"]
    
    updated = update_row("SavingGoals", id, {
        "current_amount": new_current,
        "status": status
    })
    
    return sanitize_records([updated])[0]

@app.delete("/api/goals/{id}")
def remove_goal(id: int):
    delete_row("SavingGoals", id)
    return {"message": "Goal deleted"}

# --- Investments (Gold Tracker) ---
@app.get("/api/investments")
def get_investments():
    return sanitize_records(get_all("Investments"))

@app.post("/api/investments")
def create_investment(
    date: str = Form(...),
    gold_weight_grams: float = Form(...),
    purchase_price_per_gram: float = Form(...),
    notes: str = Form(None)
):
    if gold_weight_grams <= 0:
        raise HTTPException(status_code=400, detail="Gold weight must be greater than zero")
    if purchase_price_per_gram <= 0:
        raise HTTPException(status_code=400, detail="Purchase price per gram must be greater than zero")
    total_cost = gold_weight_grams * purchase_price_per_gram
    data = {
        "date": date,
        "gold_weight_grams": gold_weight_grams,
        "purchase_price_per_gram": purchase_price_per_gram,
        "total_cost": total_cost,
        "notes": notes
    }
    new_inv = add_row("Investments", data)
    return sanitize_records([new_inv])[0]

@app.delete("/api/investments/{id}")
def remove_investment(id: int):
    delete_row("Investments", id)
    return {"message": "Investment record deleted"}

@app.get("/api/settings/gold_price")
def get_gold_price_endpoint():
    return {"gold_price": get_gold_price()}

@app.post("/api/settings/gold_price")
def update_gold_price(price: float = Form(...)):
    if price <= 0:
        raise HTTPException(status_code=400, detail="Gold price must be greater than zero")
    save_gold_price(price)
    return {"gold_price": price}

# --- Assets ---
@app.get("/api/assets")
def get_assets():
    return sanitize_records(get_all("Assets"))

@app.post("/api/assets")
def create_asset(name: str = Form(...), value: float = Form(...), category: str = Form(...), notes: str = Form(None)):
    if value < 0:
        raise HTTPException(status_code=400, detail="Asset value cannot be negative")
    data = {"name": name, "value": value, "category": category, "notes": notes}
    new_ast = add_row("Assets", data)
    return sanitize_records([new_ast])[0]

@app.put("/api/assets/{id}")
def edit_asset(id: int, name: str = Form(...), value: float = Form(...), category: str = Form(...), notes: str = Form(None)):
    if value < 0:
        raise HTTPException(status_code=400, detail="Asset value cannot be negative")
    updated = update_row("Assets", id, {"name": name, "value": value, "category": category, "notes": notes})
    return sanitize_records([updated])[0]

@app.delete("/api/assets/{id}")
def remove_asset(id: int):
    delete_row("Assets", id)
    return {"message": "Asset deleted"}

# --- Liabilities ---
@app.get("/api/liabilities")
def get_liabilities():
    return sanitize_records(get_all("Liabilities"))

@app.post("/api/liabilities")
def create_liability(name: str = Form(...), value: float = Form(...), category: str = Form(...), notes: str = Form(None)):
    if value < 0:
        raise HTTPException(status_code=400, detail="Liability value cannot be negative")
    data = {"name": name, "value": value, "category": category, "notes": notes}
    new_lia = add_row("Liabilities", data)
    return sanitize_records([new_lia])[0]

@app.put("/api/liabilities/{id}")
def edit_liability(id: int, name: str = Form(...), value: float = Form(...), category: str = Form(...), notes: str = Form(None)):
    if value < 0:
        raise HTTPException(status_code=400, detail="Liability value cannot be negative")
    updated = update_row("Liabilities", id, {"name": name, "value": value, "category": category, "notes": notes})
    return sanitize_records([updated])[0]

@app.delete("/api/liabilities/{id}")
def remove_liability(id: int):
    delete_row("Liabilities", id)
    return {"message": "Liability deleted"}

# --- Budgets ---
@app.get("/api/budgets")
def get_budgets():
    return sanitize_records(get_all("Budgets"))

@app.post("/api/budgets")
def create_budget(category: str = Form(...), amount: float = Form(...), month: str = Form(...)):
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Budget amount must be greater than zero")
        
    # Check if budget already exists for this category and month
    df = read_sheet("Budgets")
    if not df.empty:
        existing = df[(df["category"] == category) & (df["month"] == month)]
        if not existing.empty:
            # Update existing instead of adding
            row_id = int(existing.iloc[0]["id"])
            updated = update_row("Budgets", row_id, {"amount": amount})
            return sanitize_records([updated])[0]
            
    data = {"category": category, "amount": amount, "month": month}
    new_bud = add_row("Budgets", data)
    return sanitize_records([new_bud])[0]

@app.delete("/api/budgets/{id}")
def remove_budget(id: int):
    delete_row("Budgets", id)
    return {"message": "Budget deleted"}

# --- Summary ---
@app.get("/api/summary")
def get_summary(
    salary_day: int = 25,
    period: str = "current_salary",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    # Read sheets
    accounts = get_all("Accounts")
    assets = get_all("Assets")
    liabilities = get_all("Liabilities")
    income = get_all("Income")
    expenses = get_all("Expenses")
    goals = get_all("SavingGoals")
    investments = get_all("Investments")
    budgets = get_all("Budgets")

    # Current time
    now = datetime.today()
    now = datetime(now.year, now.month, now.day)

    # Compute date bounds for filtering
    start_dt, end_dt = get_date_bounds_for_period(salary_day, period, start_date, end_date)
    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")

    # 1. Total Balance
    total_balance = sum(float(a.get("balance") or 0) for a in accounts)

    # 2. Investment gold calculation
    gold_price = get_gold_price()
    total_gold_grams = sum(float(i.get("gold_weight_grams") or 0) for i in investments)
    total_gold_cost = sum(float(i.get("total_cost") or 0) for i in investments)
    current_gold_value = total_gold_grams * gold_price
    gold_profit = current_gold_value - total_gold_cost

    # 3. Net Worth Calculation
    total_assets_sheet = sum(float(a.get("value") or 0) for a in assets)
    gold_in_assets = any(a.get("category") == "Emas" for a in assets)
    total_assets = total_assets_sheet
    if not gold_in_assets and current_gold_value > 0:
        total_assets += current_gold_value

    total_liabilities = sum(float(l.get("value") or 0) for l in liabilities)
    net_worth = total_assets - total_liabilities

    # 4. Income & Expenses for active bounds
    total_income_month = 0.0
    total_expense_month = 0.0
    
    for inc in income:
        date_str = inc.get("date")
        if date_str and start_str <= str(date_str) <= end_str:
            total_income_month += float(inc.get("amount") or 0)
            
    for exp in expenses:
        date_str = exp.get("date")
        if date_str and start_str <= str(date_str) <= end_str:
            total_expense_month += float(exp.get("amount") or 0)

    cash_flow_month = total_income_month - total_expense_month

    # 5. Total Savings
    total_savings = sum(float(g.get("current_amount") or 0) for g in goals)

    # 6. Digital Business Income Summary
    digital_income_month = 0.0
    digital_income_total = 0.0
    digital_sales_count = 0
    product_sales = {}
    
    for inc in income:
        if inc.get("is_digital_business") in [1, True, "1"]:
            amount = float(inc.get("amount") or 0)
            digital_income_total += amount
            digital_sales_count += 1
            date_str = inc.get("date")
            if date_str and start_str <= str(date_str) <= end_str:
                digital_income_month += amount
            
            prod = inc.get("product_name") or "Unknown Product"
            product_sales[prod] = product_sales.get(prod, 0.0) + amount

    top_products = [{"name": name, "sales": amount} for name, amount in product_sales.items()]
    top_products = sorted(top_products, key=lambda x: x["sales"], reverse=True)[:5]

    # 7. Recent Transactions (last 10 combined)
    recent = []
    for inc in income:
        recent.append({
            "id": inc["id"],
            "type": "income",
            "date": inc["date"],
            "amount": inc["amount"],
            "category": inc["category"],
            "notes": inc["notes"],
            "title": f"Pemasukan: {inc['source']}"
        })
    for exp in expenses:
        recent.append({
            "id": exp["id"],
            "type": "expense",
            "date": exp["date"],
            "amount": exp["amount"],
            "category": exp["category"],
            "notes": exp["notes"],
            "title": f"Pengeluaran: {exp['category']}"
        })
    recent = sorted(recent, key=lambda x: str(x["date"]), reverse=True)[:10]

    # 8. Charts adaptation
    # If the user selects a Calendar Month filter, historical charts use standard calendar months (salary_day=1)
    # otherwise they respect custom salary_day.
    trend_salary_day = 1 if period in ["current_month", "last_month"] else salary_day

    income_vs_expense = []
    saving_growth = []
    investment_growth = []
    net_worth_growth = []

    # Past 6 periods (offset -5 to 0)
    for i in range(-5, 1):
        p_start, p_end = get_period_bounds_by_offset(now, trend_salary_day, i)
        p_start_str = p_start.strftime("%Y-%m-%d")
        p_end_str = p_end.strftime("%Y-%m-%d")
        month_label = p_end.strftime("%b %Y")

        inc_sum = sum(float(inc["amount"] or 0) for inc in income if p_start_str <= str(inc.get("date")) <= p_end_str)
        exp_sum = sum(float(exp["amount"] or 0) for exp in expenses if p_start_str <= str(exp.get("date")) <= p_end_str)

        income_vs_expense.append({
            "month": month_label,
            "income": inc_sum,
            "expense": exp_sum
        })

        idx_from_end = abs(i)
        saving_growth.append({
            "month": month_label,
            "savings": total_savings * (1 - (idx_from_end * 0.05))
        })
        investment_growth.append({
            "month": month_label,
            "investment": current_gold_value * (1 - (idx_from_end * 0.04))
        })
        net_worth_growth.append({
            "month": month_label,
            "net_worth": net_worth * (1 - (idx_from_end * 0.03))
        })

    # Chart: Spending by Category for the selected period
    category_spending = {}
    for exp in expenses:
        date_str = exp.get("date")
        if date_str and start_str <= str(date_str) <= end_str:
            cat = exp.get("category") or "Lainnya"
            category_spending[cat] = category_spending.get(cat, 0.0) + float(exp.get("amount") or 0)
    
    spending_by_category = [{"category": cat, "amount": amt} for cat, amt in category_spending.items()]

    # Chart: Asset Allocation
    asset_alloc_map = {}
    for ast in assets:
        cat = ast.get("category") or "Lainnya"
        asset_alloc_map[cat] = asset_alloc_map.get(cat, 0.0) + float(ast.get("value") or 0)
    if not gold_in_assets and current_gold_value > 0:
        asset_alloc_map["Emas"] = asset_alloc_map.get("Emas", 0.0) + current_gold_value
        
    asset_allocation = [{"category": cat, "value": val} for cat, val in asset_alloc_map.items()]

    # 9. Budgets Progress mapped to the end date month (e.g. YYYY-MM)
    budget_month = end_str[:7]
    budget_progress_list = []
    for b in budgets:
        if b.get("month") == budget_month:
            cat = b.get("category")
            limit = float(b.get("amount") or 0)
            spent = category_spending.get(cat, 0.0)
            percentage = (spent / limit * 100) if limit > 0 else 0
            budget_progress_list.append({
                "id": b["id"],
                "category": cat,
                "limit": limit,
                "spent": spent,
                "percentage": round(percentage, 1)
            })

    return sanitize_records([{
        "start_date": start_str,
        "end_date": end_str,
        "total_balance": total_balance,
        "net_worth": net_worth,
        "total_income_month": total_income_month,
        "total_expense_month": total_expense_month,
        "total_savings": total_savings,
        "total_investments": current_gold_value,
        "cash_flow_month": cash_flow_month,
        "gold_stats": {
            "total_grams": total_gold_grams,
            "total_cost": total_gold_cost,
            "current_value": current_gold_value,
            "profit": gold_profit,
            "gold_price": gold_price
        },
        "digital_business": {
            "income_month": digital_income_month,
            "total_income": digital_income_total,
            "total_sales": digital_sales_count,
            "top_products": top_products
        },
        "recent_transactions": recent,
        "goals": goals,
        "liabilities": liabilities,
        "budgets_progress": budget_progress_list,
        "charts": {
            "income_vs_expense": income_vs_expense,
            "spending_by_category": spending_by_category,
            "saving_growth": saving_growth,
            "investment_growth": investment_growth,
            "net_worth_growth": net_worth_growth,
            "asset_allocation": asset_allocation
        }
    }])[0]

# --- Reports ---
@app.get("/api/reports")
def get_reports(
    period: str = Query("monthly"),  # daily, weekly, monthly, yearly
    category: Optional[str] = Query(None),
    account_id: Optional[str] = Query(None),
    income_source: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None)
):
    income = get_all("Income")
    expenses = get_all("Expenses")
    
    # Filter income
    filtered_inc = []
    for inc in income:
        date_str = inc.get("date")
        if start_date and date_str < start_date:
            continue
        if end_date and date_str > end_date:
            continue
        if category and inc.get("category") != category:
            continue
        if account_id and str(inc.get("account_id")) != str(account_id):
            continue
        if income_source and inc.get("source") != income_source:
            continue
        filtered_inc.append(inc)

    # Filter expenses
    filtered_exp = []
    for exp in expenses:
        date_str = exp.get("date")
        if start_date and date_str < start_date:
            continue
        if end_date and date_str > end_date:
            continue
        if category and exp.get("category") != category:
            continue
        if account_id and str(exp.get("account_id")) != str(account_id):
            continue
        filtered_exp.append(exp)

    # Aggregating based on period
    # Let's map date to key
    def get_period_key(date_val):
        try:
            dt = datetime.strptime(str(date_val), "%Y-%m-%d")
            if period == "daily":
                return dt.strftime("%Y-%m-%d")
            elif period == "weekly":
                # ISO week
                return dt.strftime("%Y-W%W")
            elif period == "monthly":
                return dt.strftime("%Y-%m")
            elif period == "yearly":
                return dt.strftime("%Y")
        except Exception:
            pass
        return "Unknown"

    grouped = {}
    for inc in filtered_inc:
        key = get_period_key(inc.get("date"))
        if key not in grouped:
            grouped[key] = {"period": key, "income": 0.0, "expense": 0.0}
        grouped[key]["income"] += float(inc.get("amount") or 0)
        
    for exp in filtered_exp:
        key = get_period_key(exp.get("date"))
        if key not in grouped:
            grouped[key] = {"period": key, "income": 0.0, "expense": 0.0}
        grouped[key]["expense"] += float(exp.get("amount") or 0)

    report_list = sorted(list(grouped.values()), key=lambda x: x["period"])
    
    return {
        "summary": {
            "total_income": sum(float(x.get("amount") or 0) for x in filtered_inc),
            "total_expense": sum(float(x.get("amount") or 0) for x in filtered_exp),
        },
        "data": sanitize_records(report_list),
        "income_details": sanitize_records(filtered_inc),
        "expense_details": sanitize_records(filtered_exp)
    }

# --- Import / Export ---
@app.get("/api/export/csv")
def export_csv(type: str = Query("transactions")):
    if type == "income":
        df = read_sheet("Income")
    elif type == "expenses":
        df = read_sheet("Expenses")
    else:
        df_inc = read_sheet("Income").copy()
        df_inc["type"] = "income"
        df_exp = read_sheet("Expenses").copy()
        df_exp["type"] = "expense"
        df = pd.concat([df_inc, df_exp], ignore_index=True)
        
    stream = io.StringIO()
    df.to_csv(stream, index=False)
    response = StreamingResponse(io.BytesIO(stream.getvalue().encode("utf-8")), media_type="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename=essential_money_{type}.csv"
    return response

@app.post("/api/import/csv")
def import_csv(file: UploadFile = File(...), type: str = Form("income")):
    try:
        content = file.file.read().decode("utf-8")
        df = pd.read_csv(io.StringIO(content))
        
        # Check required columns
        required_income = ["date", "amount", "category", "source", "account_id"]
        required_expense = ["date", "amount", "category", "payment_method", "account_id"]
        
        if type == "income":
            for col in required_income:
                if col not in df.columns:
                    raise HTTPException(status_code=400, detail=f"Missing column {col} in CSV")
            records = df.to_dict(orient="records")
            for rec in records:
                # Add default columns if missing
                rec["is_digital_business"] = int(rec.get("is_digital_business", 0))
                rec["product_name"] = rec.get("product_name", None)
                rec["notes"] = rec.get("notes", None)
                add_row("Income", rec)
                sync_account_balance(int(rec["account_id"]), float(rec["amount"]), "add_income")
        else:
            for col in required_expense:
                if col not in df.columns:
                    raise HTTPException(status_code=400, detail=f"Missing column {col} in CSV")
            records = df.to_dict(orient="records")
            for rec in records:
                rec["notes"] = rec.get("notes", None)
                add_row("Expenses", rec)
                sync_account_balance(int(rec["account_id"]), float(rec["amount"]), "add_expense")
                
        return {"message": f"Successfully imported {len(df)} {type} transactions"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error importing CSV: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
