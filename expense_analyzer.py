from functools import reduce, partial, wraps, lru_cache
from datetime import datetime, timedelta
from collections import namedtuple, defaultdict
from typing import List, Dict, Callable, Tuple, Optional, Any
from operator import itemgetter, attrgetter
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, scrolledtext
import sys
from io import StringIO

# ---------------- ADVANCED TYPE DEFINITIONS ---------------- #

Expense = namedtuple('Expense', ['category', 'amount', 'date', 'tags'])
AnalysisResult = namedtuple('AnalysisResult', ['total', 'average', 'highest', 'lowest', 'count'])
CategoryAnalysis = namedtuple('CategoryAnalysis', ['category', 'total', 'percentage', 'expenses'])

# ---------------- CONFIGURATION SYSTEM ---------------- #

class Config:
    def __init__(self):
        self.settings = {
            'currency': '₹',
            'date_format': '%Y-%m-%d',
            'categories': ['Food', 'Transport', 'Shopping', 'Bills', 'Entertainment', 'Other'],
            'max_expense_limit': 10000.0,
            'enable_logging': True,
            'data_file': 'expenses.json'
        }

    def get_setting(self, key: str) -> Any:
        return self.settings.get(key, None)

    def update_setting(self, key: str, value: Any) -> None:
        self.settings[key] = value

config = Config()

# ---------------- DECORATORS ---------------- #

def logger(func: Callable) -> Callable:
    @wraps(func)
    def wrapper(*args, **kwargs):
        if config.get_setting('enable_logging'):
            print(f"\n[LOG] Executing: {func.__name__} with args: {len(args)} kwargs: {len(kwargs)}")
        try:
            result = func(*args, **kwargs)
            if config.get_setting('enable_logging'):
                print(f"[LOG] Completed: {func.__name__}")
            return result
        except Exception as e:
            print(f"[ERROR] In {func.__name__}: {str(e)}")
            raise
    return wrapper

def validate_input(func: Callable) -> Callable:
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Complex validation logic
        if func.__name__ == 'add_expense':
            # Validate inputs before calling
            pass
        return func(*args, **kwargs)
    return wrapper

def memoize(func: Callable) -> Callable:
    cached_func = lru_cache(maxsize=None)(func)
    @wraps(func)
    def wrapper(*args, **kwargs):
        return cached_func(*args, **kwargs)
    return wrapper

# ---------------- DATA STORAGE AND MANAGEMENT ---------------- #

expenses: List[Expense] = []

def load_expenses() -> None:
    global expenses
    if os.path.exists(config.get_setting('data_file')):
        with open(config.get_setting('data_file'), 'r') as f:
            data = json.load(f)
            expenses = [Expense(**item) for item in data]

def save_expenses() -> None:
    data = [e._asdict() for e in expenses]
    with open(config.get_setting('data_file'), 'w') as f:
        json.dump(data, f, indent=2)

# ---------------- HIGHER-ORDER FUNCTIONS AND UTILITIES ---------------- #

def compose(*funcs: Callable) -> Callable:
    """Compose multiple functions right to left."""
    def composed(arg):
        for f in reversed(funcs):
            arg = f(arg)
        return arg
    return composed

def pipeline(data: Any, *funcs: Callable) -> Any:
    """Apply multiple functions sequentially to data."""
    return reduce(lambda acc, f: f(acc), funcs, data)

def curry(func: Callable) -> Callable:
    def curried(*args, **kwargs):
        if len(args) + len(kwargs) >= func.__code__.co_argcount:
            return func(*args, **kwargs)
        return lambda *more_args, **more_kwargs: curried(*(args + more_args), **dict(kwargs, **more_kwargs))
    return curried

def safe_divide(a: float, b: float) -> float:
    return a / b if b != 0 else 0.0

# ---------------- DATA TRANSFORMATION FUNCTIONS ---------------- #

def parse_date(date_str: str) -> datetime:
    return datetime.strptime(date_str, config.get_setting('date_format'))

def format_currency(amount: float) -> str:
    return f"{config.get_setting('currency')}{amount:.2f}"

def expense_to_dict(expense: Expense) -> Dict:
    return expense._asdict()

def dict_to_expense(data: Dict) -> Expense:
    return Expense(**data)

# ---------------- ANALYSIS FUNCTIONS ---------------- #

@memoize
def calculate_total(expenses_list: List[Expense]) -> float:
    return reduce(lambda acc, e: acc + e.amount, expenses_list, 0.0)

@memoize
def calculate_average(expenses_list: List[Expense]) -> float:
    return safe_divide(calculate_total(expenses_list), len(expenses_list))

@memoize
def find_highest(expenses_list: List[Expense]) -> Optional[Expense]:
    return max(expenses_list, key=lambda e: e.amount, default=None)

@memoize
def find_lowest(expenses_list: List[Expense]) -> Optional[Expense]:
    return min(expenses_list, key=lambda e: e.amount, default=None)

def analyze_expenses(expenses_list: List[Expense]) -> AnalysisResult:
    if not expenses_list:
        return AnalysisResult(0.0, 0.0, None, None, 0)
    total = calculate_total(expenses_list)
    avg = calculate_average(expenses_list)
    high = find_highest(expenses_list)
    low = find_lowest(expenses_list)
    return AnalysisResult(total, avg, high, low, len(expenses_list))

def group_by_category(expenses_list: List[Expense]) -> Dict[str, List[Expense]]:
    grouped = defaultdict(list)
    for e in expenses_list:
        grouped[e.category].append(e)
    return dict(grouped)

def analyze_by_category(expenses_list: List[Expense]) -> List[CategoryAnalysis]:
    grouped = group_by_category(expenses_list)
    total_all = calculate_total(expenses_list)
    analyses = []
    for cat, exps in grouped.items():
        cat_total = calculate_total(exps)
        percentage = safe_divide(cat_total, total_all) * 100
        analyses.append(CategoryAnalysis(cat, cat_total, percentage, exps))
    return sorted(analyses, key=lambda x: x.total, reverse=True)

def filter_by_date_range(expenses_list: List[Expense], start_date: str, end_date: str) -> List[Expense]:
    start = parse_date(start_date)
    end = parse_date(end_date)
    return list(filter(lambda e: start <= parse_date(e.date) <= end, expenses_list))

def filter_by_category(expenses_list: List[Expense], category: str) -> List[Expense]:
    return list(filter(lambda e: e.category.lower() == category.lower(), expenses_list))

def filter_by_amount_range(expenses_list: List[Expense], min_amt: float, max_amt: float) -> List[Expense]:
    return list(filter(lambda e: min_amt <= e.amount <= max_amt, expenses_list))

# ---------------- GUI OUTPUT REDIRECTION ---------------- #

class GUIOutput:
    def __init__(self, text_widget: scrolledtext.ScrolledText):
        self.text_widget = text_widget
        self.original_stdout = sys.stdout

    def write(self, text):
        self.text_widget.insert(tk.END, text)
        self.text_widget.see(tk.END)

    def flush(self):
        pass

    def redirect(self):
        sys.stdout = self

    def restore(self):
        sys.stdout = self.original_stdout

# ---------------- USER INTERFACE FUNCTIONS ---------------- #

@logger
@validate_input
def add_expense() -> None:
    def get_valid_input(prompt: str, validator: Callable[[str], bool], error_msg: str) -> str:
        while True:
            value = input(prompt)
            if validator(value):
                return value
            print(error_msg)

    category = get_valid_input(
        f"Enter category ({'/'.join(config.get_setting('categories'))}): ",
        lambda x: x in config.get_setting('categories'),
        "Invalid category. Please choose from the list."
    )

    amount = float(get_valid_input(
        "Enter amount: ",
        lambda x: x.replace('.', '').isdigit() and 0 < float(x) <= config.get_setting('max_expense_limit'),
        f"Amount must be a positive number <= {config.get_setting('max_expense_limit')}."
    ))

    date = get_valid_input(
        f"Enter date ({config.get_setting('date_format')}): ",
        lambda x: len(x) == 10 and x.count('-') == 2,
        "Date must be in YYYY-MM-DD format."
    )

    tags = input("Enter tags (comma-separated, optional): ").split(',') if input("Add tags? (y/n): ").lower() == 'y' else []

    expense = Expense(category, amount, date, tags)
    expenses.append(expense)
    save_expenses()
    print("Expense added successfully!")

@logger
def view_expenses() -> None:
    if not expenses:
        print("No expenses recorded.")
        return

    sorted_expenses = sorted(expenses, key=lambda e: parse_date(e.date), reverse=True)
    for e in sorted_expenses:
        tags_str = f" [{', '.join(e.tags)}]" if e.tags else ""
        print(f"{e.date} | {e.category} | {format_currency(e.amount)}{tags_str}")

@logger
def total_spending() -> None:
    analysis = analyze_expenses(expenses)
    print(f"Total Spending: {format_currency(analysis.total)}")
    print(f"Average per expense: {format_currency(analysis.average)}")
    print(f"Number of expenses: {analysis.count}")

@logger
def category_spending() -> None:
    category = input("Enter category to analyze: ")
    filtered = filter_by_category(expenses, category)
    if not filtered:
        print(f"No expenses found for category: {category}")
        return

    analysis = analyze_expenses(filtered)
    print(f"Analysis for {category}:")
    print(f"Total: {format_currency(analysis.total)}")
    print(f"Average: {format_currency(analysis.average)}")
    print(f"Highest: {format_currency(analysis.highest.amount) if analysis.highest else 'N/A'}")
    print(f"Count: {analysis.count}")

@logger
def highest_expense() -> None:
    analysis = analyze_expenses(expenses)
    if analysis.highest:
        print("Highest Expense:")
        print(f"Category: {analysis.highest.category}")
        print(f"Amount: {format_currency(analysis.highest.amount)}")
        print(f"Date: {analysis.highest.date}")
        if analysis.highest.tags:
            print(f"Tags: {', '.join(analysis.highest.tags)}")
    else:
        print("No expenses recorded.")

@logger
def category_breakdown() -> None:
    analyses = analyze_by_category(expenses)
    if not analyses:
        print("No expenses recorded.")
        return

    print("Category Breakdown:")
    for analysis in analyses:
        print(f"{analysis.category}: {format_currency(analysis.total)} ({analysis.percentage:.1f}%) - {len(analysis.expenses)} expenses")

@logger
def monthly_analysis() -> None:
    if not expenses:
        print("No expenses recorded.")
        return

    # Group by month
    monthly = defaultdict(list)
    for e in expenses:
        month_key = parse_date(e.date).strftime('%Y-%m')
        monthly[month_key].append(e)

    print("Monthly Analysis:")
    for month, exps in sorted(monthly.items()):
        analysis = analyze_expenses(exps)
        print(f"{month}: Total {format_currency(analysis.total)}, Avg {format_currency(analysis.average)}, Count {analysis.count}")

@logger
def advanced_filter() -> None:
    print("Advanced Filtering Options:")
    print("1. By date range")
    print("2. By amount range")
    print("3. By category and date")
    choice = input("Choose filter type (1-3): ")

    if choice == '1':
        start = input("Start date (YYYY-MM-DD): ")
        end = input("End date (YYYY-MM-DD): ")
        filtered = filter_by_date_range(expenses, start, end)
    elif choice == '2':
        min_amt = float(input("Minimum amount: "))
        max_amt = float(input("Maximum amount: "))
        filtered = filter_by_amount_range(expenses, min_amt, max_amt)
    elif choice == '3':
        category = input("Category: ")
        start = input("Start date (YYYY-MM-DD): ")
        end = input("End date (YYYY-MM-DD): ")
        filtered = pipeline(expenses,
                          lambda exps: filter_by_category(exps, category),
                          lambda exps: filter_by_date_range(exps, start, end))
    else:
        print("Invalid choice.")
        return

    if not filtered:
        print("No expenses match the filter criteria.")
        return

    analysis = analyze_expenses(filtered)
    print(f"Filtered Results ({len(filtered)} expenses):")
    print(f"Total: {format_currency(analysis.total)}")
    print(f"Average: {format_currency(analysis.average)}")

# ---------------- MENU SYSTEM ---------------- #

def display_menu() -> None:
    menu_options = {
        '1': ('Add Expense', add_expense),
        '2': ('View All Expenses', view_expenses),
        '3': ('Total Spending', total_spending),
        '4': ('Category Spending', category_spending),
        '5': ('Highest Expense', highest_expense),
        '6': ('Category Breakdown', category_breakdown),
        '7': ('Monthly Analysis', monthly_analysis),
        '8': ('Advanced Filter', advanced_filter),
        '9': ('Exit', lambda: exit(0))
    }

    while True:
        print("\n" + "="*50)
        print("EXPENSE ANALYZER - ADVANCED EDITION")
        print("="*50)
        for key, (desc, _) in menu_options.items():
            print(f"{key}. {desc}")
        print("="*50)

        choice = input("Enter your choice (1-9): ").strip()
        action = menu_options.get(choice)
        if action:
            action[1]()
        else:
            print("Invalid choice. Please try again.")

# ---------------- GUI USER INTERFACE FUNCTIONS ---------------- #

@logger
@validate_input
def add_expense_gui(gui) -> None:
    # Create a popup window for adding expense
    popup = tk.Toplevel(gui.root)
    popup.title("Add New Expense")
    popup.geometry("400x300")

    ttk.Label(popup, text="Category:").grid(row=0, column=0, padx=10, pady=5, sticky=tk.W)
    category_var = tk.StringVar()
    category_combo = ttk.Combobox(popup, textvariable=category_var, values=config.get_setting('categories'))
    category_combo.grid(row=0, column=1, padx=10, pady=5)
    category_combo.current(0)

    ttk.Label(popup, text="Amount:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.W)
    amount_entry = ttk.Entry(popup)
    amount_entry.grid(row=1, column=1, padx=10, pady=5)

    ttk.Label(popup, text="Date (YYYY-MM-DD):").grid(row=2, column=0, padx=10, pady=5, sticky=tk.W)
    date_entry = ttk.Entry(popup)
    date_entry.grid(row=2, column=1, padx=10, pady=5)
    date_entry.insert(0, datetime.now().strftime(config.get_setting('date_format')))

    ttk.Label(popup, text="Tags (comma-separated):").grid(row=3, column=0, padx=10, pady=5, sticky=tk.W)
    tags_entry = ttk.Entry(popup)
    tags_entry.grid(row=3, column=1, padx=10, pady=5)

    def save_expense():
        try:
            category = category_var.get()
            amount = float(amount_entry.get())
            date = date_entry.get()
            tags = [tag.strip() for tag in tags_entry.get().split(',') if tag.strip()]

            if not category or amount <= 0 or amount > config.get_setting('max_expense_limit'):
                messagebox.showerror("Error", "Invalid input values.")
                return

            expense = Expense(category, amount, date, tags)
            expenses.append(expense)
            save_expenses()
            messagebox.showinfo("Success", "Expense added successfully!")
            popup.destroy()
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numeric amount.")

    ttk.Button(popup, text="Save", command=save_expense).grid(row=4, column=0, pady=20)
    ttk.Button(popup, text="Cancel", command=popup.destroy).grid(row=4, column=1, pady=20)

@logger
def view_expenses_gui() -> None:
    if not expenses:
        print("No expenses recorded.")
        return

    sorted_expenses = sorted(expenses, key=lambda e: parse_date(e.date), reverse=True)
    print("All Expenses (sorted by date descending):")
    print("-" * 60)
    for e in sorted_expenses:
        tags_str = f" [{', '.join(e.tags)}]" if e.tags else ""
        print(f"{e.date} | {e.category:<12} | {format_currency(e.amount):>10}{tags_str}")
    print("-" * 60)

@logger
def total_spending_gui() -> None:
    analysis = analyze_expenses(expenses)
    print("Total Spending Analysis:")
    print(f"Total Spending: {format_currency(analysis.total)}")
    print(f"Average per expense: {format_currency(analysis.average)}")
    print(f"Number of expenses: {analysis.count}")
    if analysis.highest:
        print(f"Highest expense: {format_currency(analysis.highest.amount)}")
    if analysis.lowest:
        print(f"Lowest expense: {format_currency(analysis.lowest.amount)}")

@logger
def category_spending_gui() -> None:
    category = simpledialog.askstring("Category Analysis", "Enter category to analyze:")
    if not category:
        return

    filtered = filter_by_category(expenses, category)
    if not filtered:
        print(f"No expenses found for category: {category}")
        return

    analysis = analyze_expenses(filtered)
    print(f"Analysis for {category}:")
    print(f"Total: {format_currency(analysis.total)}")
    print(f"Average: {format_currency(analysis.average)}")
    print(f"Highest: {format_currency(analysis.highest.amount) if analysis.highest else 'N/A'}")
    print(f"Count: {analysis.count}")

@logger
def highest_expense_gui() -> None:
    analysis = analyze_expenses(expenses)
    if analysis.highest:
        print("Highest Expense Details:")
        print(f"Category: {analysis.highest.category}")
        print(f"Amount: {format_currency(analysis.highest.amount)}")
        print(f"Date: {analysis.highest.date}")
        if analysis.highest.tags:
            print(f"Tags: {', '.join(analysis.highest.tags)}")
    else:
        print("No expenses recorded.")

@logger
def category_breakdown_gui() -> None:
    analyses = analyze_by_category(expenses)
    if not analyses:
        print("No expenses recorded.")
        return

    print("Category Breakdown (sorted by total descending):")
    print("-" * 50)
    for analysis in analyses:
        print(f"{analysis.category:<15}: {format_currency(analysis.total):>10} ({analysis.percentage:>5.1f}%) - {len(analysis.expenses):>2} expenses")
    print("-" * 50)

@logger
def monthly_analysis_gui() -> None:
    if not expenses:
        print("No expenses recorded.")
        return

    # Group by month
    monthly = defaultdict(list)
    for e in expenses:
        month_key = parse_date(e.date).strftime('%Y-%m')
        monthly[month_key].append(e)

    print("Monthly Analysis:")
    print("-" * 50)
    for month, exps in sorted(monthly.items()):
        analysis = analyze_expenses(exps)
        print(f"{month}: Total {format_currency(analysis.total):>10}, Avg {format_currency(analysis.average):>10}, Count {analysis.count:>3}")
    print("-" * 50)

@logger
def advanced_filter_gui() -> None:
    print("Advanced Filtering Options:")
    print("1. By date range")
    print("2. By amount range")
    print("3. By category and date")

    choice = simpledialog.askstring("Advanced Filter", "Choose filter type (1-3):")
    if not choice or choice not in ['1', '2', '3']:
        print("Invalid choice.")
        return

    filtered = []
    if choice == '1':
        start = simpledialog.askstring("Date Range", "Start date (YYYY-MM-DD):")
        end = simpledialog.askstring("Date Range", "End date (YYYY-MM-DD):")
        if start and end:
            filtered = filter_by_date_range(expenses, start, end)
    elif choice == '2':
        min_amt = simpledialog.askfloat("Amount Range", "Minimum amount:")
        max_amt = simpledialog.askfloat("Amount Range", "Maximum amount:")
        if min_amt is not None and max_amt is not None:
            filtered = filter_by_amount_range(expenses, min_amt, max_amt)
    elif choice == '3':
        category = simpledialog.askstring("Category and Date", "Category:")
        start = simpledialog.askstring("Category and Date", "Start date (YYYY-MM-DD):")
        end = simpledialog.askstring("Category and Date", "End date (YYYY-MM-DD):")
        if category and start and end:
            filtered = pipeline(expenses,
                              lambda exps: filter_by_category(exps, category),
                              lambda exps: filter_by_date_range(exps, start, end))

    if not filtered:
        print("No expenses match the filter criteria.")
        return

    analysis = analyze_expenses(filtered)
    print(f"Filtered Results ({len(filtered)} expenses):")
    print(f"Total: {format_currency(analysis.total)}")
    print(f"Average: {format_currency(analysis.average)}")

# ---------------- PROFESSIONAL GUI CLASS ---------------- #

class ExpenseAnalyzerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Professional Expense Analyzer")
        self.root.geometry("900x600")
        self.root.configure(bg='#f0f0f0')

        # Style
        style = ttk.Style()
        style.configure('TButton', font=('Arial', 10), padding=5)
        style.configure('TLabel', font=('Arial', 10))
        style.configure('TFrame', background='#f0f0f0')

        # Main frame
        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Title
        title_label = ttk.Label(main_frame, text="Expense Analyzer", font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))

        # Left panel - Buttons
        left_frame = ttk.LabelFrame(main_frame, text="Actions", padding="10")
        left_frame.grid(row=1, column=0, sticky=(tk.N, tk.S), padx=(0, 10))

        buttons = [
            ("Add Expense", lambda: add_expense_gui(self)),
            ("View All Expenses", view_expenses_gui),
            ("Total Spending", total_spending_gui),
            ("Category Spending", category_spending_gui),
            ("Highest Expense", highest_expense_gui),
            ("Category Breakdown", category_breakdown_gui),
            ("Monthly Analysis", monthly_analysis_gui),
            ("Advanced Filter", advanced_filter_gui),
            ("Clear Output", self.clear_output),
            ("Exit", self.root.quit)
        ]

        for i, (text, command) in enumerate(buttons):
            btn = ttk.Button(left_frame, text=text, command=command, width=20)
            btn.grid(row=i, column=0, pady=2, sticky=tk.W)

        # Right panel - Output
        right_frame = ttk.LabelFrame(main_frame, text="Output", padding="10")
        right_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.output_text = scrolledtext.ScrolledText(right_frame, wrap=tk.WORD, font=('Consolas', 9))
        self.output_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Configure grid weights
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)
        right_frame.columnconfigure(0, weight=1)
        right_frame.rowconfigure(0, weight=1)

        # Redirect stdout to GUI
        self.gui_output = GUIOutput(self.output_text)
        self.gui_output.redirect()

        # Load expenses on startup
        load_expenses()
        print("Expense Analyzer started. Data loaded from expenses.json")

    def clear_output(self):
        self.output_text.delete(1.0, tk.END)

# ---------------- MAIN EXECUTION ---------------- #

if __name__ == "__main__":
    root = tk.Tk()
    app = ExpenseAnalyzerGUI(root)
    root.mainloop()