from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import json
import os


@dataclass
class Transaction:
    type: str        # "income" hoặc "expense"
    amount: int      # VND
    category: str
    note: str
    time: str


class Ledger:
    """Quản lý danh sách giao dịch và báo cáo chi tiêu"""

    def __init__(self):
        self.items: List[Transaction] = []

    # ====== Add / Undo ======
    def add_income(self, amount: int, note: str = "") -> str:
        self._validate_amount(amount)
        self.items.append(Transaction(
            type="income",
            amount=amount,
            category="Thu nhập",
            note=note.strip(),
            time=datetime.now().isoformat(timespec="seconds")
        ))
        return f"✅ Đã thêm THU NHẬP: {format_vnd(amount)}"

    def add_expense(self, amount: int, category: str = "Khác", note: str = "") -> str:
        self._validate_amount(amount)
        category = (category or "Khác").strip() or "Khác"
        self.items.append(Transaction(
            type="expense",
            amount=amount,
            category=category,
            note=note.strip(),
            time=datetime.now().isoformat(timespec="seconds")
        ))
        return f"💸 Đã thêm CHI TIÊU: {format_vnd(amount)} - {category}"

    def undo_last(self) -> str:
        if not self.items:
            return "⚠️ Chưa có giao dịch nào để xoá"
        last = self.items.pop()
        loai = "THU" if last.type == "income" else "CHI"
        return f"↩️ Đã xoá {loai}: {format_vnd(last.amount)}"

    # ====== Report ======
    def summary(self) -> Dict:
        income = sum(t.amount for t in self.items if t.type == "income")
        expense = sum(t.amount for t in self.items if t.type == "expense")
        saving = income - expense

        by_category: Dict[str, int] = {}
        for t in self.items:
            if t.type == "expense":
                by_category[t.category] = by_category.get(t.category, 0) + t.amount

        top_category: Optional[Tuple[str, int]] = None
        if by_category:
            top_category = max(by_category.items(), key=lambda kv: kv[1])

        return {
            "income": income,
            "expense": expense,
            "saving": saving,
            "by_category": by_category,
            "top_category": top_category,
            "count": len(self.items),
        }
    def reset(self) -> str:
        """
        Xoa toan bo giao dich cu
        """
        count=len(self.items)
        self.items.clear()
        return f" da xoa {count} giao dich (reset du lieu)"
    # ====== Save / Load (NEW) ======
    def to_dict(self) -> Dict:
        return {
            "items": [asdict(t) for t in self.items]
        }

    def save(self, filepath: str = "ledger.json") -> str:
        data = self.to_dict()
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return f" Đã lưu dữ liệu vào {filepath}"

    def load(self, filepath: str = "ledger.json") -> str:
        if not os.path.exists(filepath):
            return f"ℹChưa có file {filepath} (bắt đầu dữ liệu mới)"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.items = [Transaction(**x) for x in data.get("items", [])]
        return f"📂 Đã tải {len(self.items)} giao dịch từ {filepath}"

    @staticmethod
    def _validate_amount(amount: int):
        if not isinstance(amount, int):
            raise ValueError("Số tiền phải là số nguyên (VND)")
        if amount <= 0:
            raise ValueError("Số tiền phải lớn hơn 0")
def format_vnd(n: int) -> str:
    return f"{n:,.0f} VND"
