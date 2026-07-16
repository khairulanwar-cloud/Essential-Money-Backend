import pandas as pd
import os
from threading import Lock

FILE_PATH = os.path.join(os.path.dirname(__file__), "database.xlsx")
lock = Lock()

def init_db():
    with lock:
        init_db_unlocked()

def init_db_unlocked():
    schema = {
        "Users": ["id", "name", "email", "created_at"],
        "Accounts": ["id", "name", "type", "balance", "notes"],
        "Income": ["id", "date", "amount", "category", "source", "account_id", "notes", "is_digital_business", "product_name"],
        "Expenses": ["id", "date", "amount", "category", "payment_method", "account_id", "notes"],
        "Categories": ["id", "name", "type"],
        "SavingGoals": ["id", "name", "target_amount", "current_amount", "deadline", "status"],
        "Investments": ["id", "date", "gold_weight_grams", "purchase_price_per_gram", "total_cost", "notes"],
        "Assets": ["id", "name", "value", "category", "notes"],
        "Liabilities": ["id", "name", "value", "category", "notes"],
        "Budgets": ["id", "category", "amount", "month"]
    }

    file_exists = os.path.exists(FILE_PATH)
    existing_sheets = []

    if file_exists:
        try:
            xls = pd.ExcelFile(FILE_PATH)
            existing_sheets = xls.sheet_names
        except Exception:
            file_exists = False

    if not file_exists or not existing_sheets:
        with pd.ExcelWriter(FILE_PATH, engine='openpyxl') as writer:
            for sheet, cols in schema.items():
                df = pd.DataFrame(columns=cols)
                df.to_excel(writer, sheet_name=sheet, index=False)
        seed_data_unlocked()
    else:
        # Verify all sheets exist, if not, write them
        for sheet, cols in schema.items():
            if sheet not in existing_sheets:
                with pd.ExcelWriter(FILE_PATH, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
                    df = pd.DataFrame(columns=cols)
                    df.to_excel(writer, sheet_name=sheet, index=False)

def seed_data_unlocked():
    categories_data = [
        {"id": 1, "name": "Gaji", "type": "income"},
        {"id": 2, "name": "Bonus", "type": "income"},
        {"id": 3, "name": "Freelance", "type": "income"},
        {"id": 4, "name": "Produk Digital", "type": "income"},
        {"id": 5, "name": "Investasi", "type": "income"},
        {"id": 6, "name": "Cashback", "type": "income"},
        {"id": 7, "name": "Hadiah", "type": "income"},
        {"id": 8, "name": "Lainnya", "type": "income"},
        {"id": 9, "name": "Makanan", "type": "expense"},
        {"id": 10, "name": "Transportasi", "type": "expense"},
        {"id": 11, "name": "Belanja", "type": "expense"},
        {"id": 12, "name": "Internet", "type": "expense"},
        {"id": 13, "name": "Listrik", "type": "expense"},
        {"id": 14, "name": "Air", "type": "expense"},
        {"id": 15, "name": "Hiburan", "type": "expense"},
        {"id": 16, "name": "Pendidikan", "type": "expense"},
        {"id": 17, "name": "Kesehatan", "type": "expense"},
        {"id": 18, "name": "Investasi", "type": "expense"},
        {"id": 19, "name": "Lainnya", "type": "expense"}
    ]
    accounts_data = [
        {"id": 1, "name": "Bank BCA", "type": "Bank", "balance": 10000000.0, "notes": "Rekening Utama"},
        {"id": 2, "name": "GoPay", "type": "E-Wallet", "balance": 1000000.0, "notes": "Pengeluaran Harian"},
        {"id": 3, "name": "Cash", "type": "Cash", "balance": 500000.0, "notes": "Dompet"}
    ]
    goals_data = [
        {"id": 1, "name": "Dana Darurat", "target_amount": 50000000.0, "current_amount": 15000000.0, "deadline": "2028-12-31", "status": "Active"},
        {"id": 2, "name": "Laptop Baru", "target_amount": 20000000.0, "current_amount": 5000000.0, "deadline": "2026-12-31", "status": "Active"}
    ]
    assets_data = [
        {"id": 1, "name": "Bank BCA", "value": 10000000.0, "category": "Tabungan", "notes": "Saldo Rekening"},
        {"id": 2, "name": "GoPay", "value": 1000000.0, "category": "Tabungan", "notes": "Saldo E-Wallet"},
        {"id": 3, "name": "Cash", "value": 500000.0, "category": "Kas", "notes": "Uang Tunai"},
        {"id": 4, "name": "Rumah", "value": 500000000.0, "category": "Properti", "notes": "Nilai NJOP"},
        {"id": 5, "name": "Motor", "value": 20000000.0, "category": "Kendaraan", "notes": "Harga Pasar"}
    ]
    liabilities_data = [
        {"id": 1, "name": "Cicilan Motor", "value": 8000000.0, "category": "Cicilan", "notes": "Sisa 8 bulan"},
        {"id": 2, "name": "Kartu Kredit", "value": 1500000.0, "category": "Kartu Kredit", "notes": "Tagihan bulan ini"}
    ]
    budgets_data = [
        {"id": 1, "category": "Makanan", "amount": 2000000.0, "month": "2026-07"},
        {"id": 2, "category": "Transportasi", "amount": 800000.0, "month": "2026-07"},
        {"id": 3, "category": "Hiburan", "amount": 500000.0, "month": "2026-07"}
    ]
    users_data = [
        {"id": 1, "name": "Khairul Anwar", "email": "khairul.anwar@example.com", "created_at": "2026-07-09"}
    ]

    with pd.ExcelWriter(FILE_PATH, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
        pd.DataFrame(categories_data).to_excel(writer, sheet_name="Categories", index=False)
        pd.DataFrame(accounts_data).to_excel(writer, sheet_name="Accounts", index=False)
        pd.DataFrame(goals_data).to_excel(writer, sheet_name="SavingGoals", index=False)
        pd.DataFrame(assets_data).to_excel(writer, sheet_name="Assets", index=False)
        pd.DataFrame(liabilities_data).to_excel(writer, sheet_name="Liabilities", index=False)
        pd.DataFrame(budgets_data).to_excel(writer, sheet_name="Budgets", index=False)
        pd.DataFrame(users_data).to_excel(writer, sheet_name="Users", index=False)

def read_sheet(sheet_name: str) -> pd.DataFrame:
    with lock:
        if not os.path.exists(FILE_PATH):
            init_db_unlocked()
        try:
            df = pd.read_excel(FILE_PATH, sheet_name=sheet_name)
            # Clean up NaN values to None
            df = df.where(pd.notnull(df), None)
            return df
        except Exception as e:
            print(f"Error reading sheet {sheet_name}: {e}")
            return pd.DataFrame()

def write_sheet(sheet_name: str, df: pd.DataFrame):
    with lock:
        if not os.path.exists(FILE_PATH):
            init_db_unlocked()
        try:
            with pd.ExcelWriter(FILE_PATH, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
                df.to_excel(writer, sheet_name=sheet_name, index=False)
        except Exception as e:
            print(f"Error writing sheet {sheet_name}: {e}")

def get_all(sheet_name: str) -> list:
    df = read_sheet(sheet_name)
    if df.empty:
        return []
    return df.to_dict(orient="records")

def get_by_id(sheet_name: str, row_id: int) -> dict:
    df = read_sheet(sheet_name)
    if df.empty or "id" not in df.columns:
        return None
    row = df[df["id"] == row_id]
    if row.empty:
        return None
    return row.iloc[0].to_dict()

def add_row(sheet_name: str, row_data: dict) -> dict:
    df = read_sheet(sheet_name)
    if "id" not in row_data or not row_data["id"]:
        if not df.empty and "id" in df.columns:
            ids = pd.to_numeric(df["id"], errors="coerce").fillna(0)
            new_id = int(ids.max()) + 1
        else:
            new_id = 1
        row_data["id"] = new_id

    # Align columns
    new_row = {}
    for col in df.columns:
        new_row[col] = row_data.get(col, None)

    if df.empty:
        df = pd.DataFrame([new_row])
    else:
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)

    write_sheet(sheet_name, df)
    return new_row

def update_row(sheet_name: str, row_id: int, updated_data: dict) -> dict:
    df = read_sheet(sheet_name)
    if df.empty or "id" not in df.columns:
        return None

    idx = df[df["id"] == row_id].index
    if len(idx) == 0:
        return None

    for key, value in updated_data.items():
        if key in df.columns and key != "id":
            df.at[idx[0], key] = value

    write_sheet(sheet_name, df)
    return df.loc[idx[0]].to_dict()

def delete_row(sheet_name: str, row_id: int) -> bool:
    df = read_sheet(sheet_name)
    if df.empty or "id" not in df.columns:
        return False

    idx = df[df["id"] == row_id].index
    if len(idx) == 0:
        return False

    df = df.drop(idx)
    write_sheet(sheet_name, df)
    return True

# Helper to sync balances between accounts and assets
def sync_account_balance(account_id: int, amount: float, operation: str):
    """
    operation can be 'add_income', 'delete_income', 'add_expense', 'delete_expense'
    """
    # Force convert to int for ID match
    try:
        account_id = int(account_id)
    except (ValueError, TypeError):
        return

    df_acc = read_sheet("Accounts")
    df_ast = read_sheet("Assets")
    if df_acc.empty:
        return

    acc_idx = df_acc[df_acc["id"] == account_id].index
    if len(acc_idx) == 0:
        return

    acc_name = df_acc.loc[acc_idx[0], "name"]
    old_balance = float(df_acc.loc[acc_idx[0], "balance"] or 0)

    if operation == "add_income":
        new_balance = old_balance + amount
    elif operation == "delete_income":
        new_balance = old_balance - amount
    elif operation == "add_expense":
        new_balance = old_balance - amount
    elif operation == "delete_expense":
        new_balance = old_balance + amount
    else:
        new_balance = old_balance

    df_acc.at[acc_idx[0], "balance"] = new_balance
    write_sheet("Accounts", df_acc)

    # If this account matches an asset, update the asset value
    if not df_ast.empty:
        # Find asset with matching name and Tabungan/Kas category
        ast_idx = df_ast[(df_ast["name"] == acc_name) & (df_ast["category"].isin(["Tabungan", "Kas"]))].index
        if len(ast_idx) > 0:
            df_ast.at[ast_idx[0], "value"] = new_balance
            write_sheet("Assets", df_ast)
