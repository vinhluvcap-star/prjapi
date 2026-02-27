from core import Ledger, format_vnd

DATA_FILE = "ledger.json"

def show_menu():
    print("\n====== QUẢN LÝ CHI TIÊU (TEST) ======")
    print("1) Thêm THU nhập")
    print("2) Thêm CHI tiêu")
    print("3) Xem BÁO CÁO")
    print("4) Xoá giao dịch gần nhất (UNDO)")
    print("5) Xem danh sách giao dịch")
    print("6) Xóa toàn bộ giao dịch cũ")
    print("0) Thoát")

def print_report(ledger: Ledger):
    s = ledger.summary()
    print("\n--- BÁO CÁO ---")
    print("Số giao dịch:", s["count"])
    print("Tổng thu:", format_vnd(s["income"]))
    print("Tổng chi:", format_vnd(s["expense"]))
    print("Tiết kiệm:", format_vnd(s["saving"]))
    if s["top_category"]:
        cat, money = s["top_category"]
        print("Chi nhiều nhất:", cat, "-", format_vnd(money))

def print_transactions(ledger: Ledger):
    if not ledger.items:
        print("\n(Chưa có giao dịch nào)")
        return
    print("\n--- DANH SÁCH GIAO DỊCH ---")
    for i, t in enumerate(ledger.items, start=1):
        loai = "THU" if t.type == "income" else "CHI"
        note = f" | note: {t.note}" if t.note else ""
        print(f"{i:02d}. {loai} | {format_vnd(t.amount)} | {t.category}{note} | {t.time}")
0
def input_int(prompt: str) -> int:
    while True:
        raw = input(prompt).strip().replace(",", "")
        try:
            return int(raw)
        except ValueError:
            print("❌ Vui lòng nhập số. Ví dụ: 20,000,000")

def main():
    ledger = Ledger()
    print(ledger.load(DATA_FILE))  # ✅ auto load

    while True:
        show_menu()
        choice = input("Bạn chọn: ").strip()

        if choice == "1":
            amount = input_int("Nhập số tiền THU (VND): ")
            note = input("Ghi chú (Enter để bỏ qua): ").strip()
            try:
                print(ledger.add_income(amount, note))
                print(ledger.save(DATA_FILE))  # ✅ auto save
            except Exception as e:
                print("❌ Lỗi:", e)

        elif choice == "2":
            amount = input_int("Nhập số tiền CHI (VND): ")
            category = input("Nhóm (ăn uống/nhà ở/đi lại/giải trí/khác...): ").strip() or "Khác"
            note = input("Ghi chú (Enter để bỏ qua): ").strip()
            try:
                print(ledger.add_expense(amount, category, note))
                print(ledger.save(DATA_FILE))  # ✅ auto save
            except Exception as e:
                print("❌ Lỗi:", e)

        elif choice == "3":
            print_report(ledger)

        elif choice == "4":
            print(ledger.undo_last())
            print(ledger.save(DATA_FILE))      # ✅ auto save

        elif choice == "5":
            print_transactions(ledger)
        
        elif choice == "6" :
            confirm = input("⚠️ Bạn chắc chắn muốn xoá TẤT CẢ giao dịch? (yes/no): ").strip().lower()
            if confirm in ("yes","y","YES"):
                print(ledger.reset())
                print(ledger.save(DATA_FILE))
            else:
                print("❎ Huỷ reset")

        elif choice == "0":
            print(ledger.save(DATA_FILE))      # ✅ save trước khi thoát
            print("Tạm biệt 👋")
            break

        else:
            print("❌ Chỉ chọn: 0,1,2,3,4,5")

if __name__ == "__main__":
    main()
1