import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
import time
import os
import shutil
import subprocess
import tempfile
import uuid
import hashlib
import platform
import urllib.request
import json
import sys

# ====== TERMINAL PRINT HELPER ======
def log(msg, category="INFO"):
    """Print to terminal with timestamp and category"""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{category}] {msg}")

# ====== REMOTE LICENSE SYSTEM ======
LICENSE_CHECK_URL = "https://raw.githubusercontent.com/enternameofyou-pixel/license-control/main/status.tx"  # Change this to your URL
# You can use a free service like Pastebin or GitHub Gist to host a JSON file
# Format: {"valid_machines": ["machine1", "machine2", ...]}

def get_machine_id():
    """Generate a unique machine ID based on hardware info"""
    try:
        # Get CPU info
        if platform.system() == "Windows":
            import wmi
            c = wmi.WMI()
            cpu = c.Win32_Processor()[0].ProcessorId.strip() if c.Win32_Processor() else ""
        else:
            # Linux/Mac - use machine-id or product_uuid
            if os.path.exists("/etc/machine-id"):
                with open("/etc/machine-id", "r") as f:
                    cpu = f.read().strip()
            elif os.path.exists("/sys/class/dmi/id/product_uuid"):
                with open("/sys/class/dmi/id/product_uuid", "r") as f:
                    cpu = f.read().strip()
            else:
                cpu = str(uuid.getnode())
        
        # Combine with MAC address
        mac = str(uuid.getnode())
        combined = f"{cpu}{mac}"
        machine_id = hashlib.sha256(combined.encode()).hexdigest()[:16]
        return machine_id
    except Exception as e:
        log(f"Error getting machine ID: {e}", "ERROR")
        # Fallback
        return hashlib.sha256(str(uuid.getnode()).encode()).hexdigest()[:16]

def check_license():
    """Check if this machine is licensed"""
    machine_id = get_machine_id()
    log(f"Machine ID: {machine_id}", "LICENSE")
    
    try:
        # Fetch remote license data
        with urllib.request.urlopen(LICENSE_CHECK_URL, timeout=5) as response:
            data = json.loads(response.read().decode())
            valid_machines = data.get("valid_machines", [])
            
            if machine_id in valid_machines:
                log("License valid", "LICENSE")
                return True
            else:
                log("Machine not licensed", "LICENSE")
                return False
    except Exception as e:
        log(f"License check failed: {e}", "LICENSE")
        # Offline mode - allow if previously validated (optional)
        # Here we require online check
        return False

# ====== DATABASE SETUP ======
DB_NAME = "pace_baker_pro.db"

def init_db():
    log("Initializing database...", "SYSTEM")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT)''')
    
    # Products table
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY, 
                  name TEXT, 
                  price REAL, 
                  stock INTEGER,
                  category TEXT,
                  created_date TEXT)''')
    
    # Orders table
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY, 
                  customer TEXT, 
                  date TEXT, 
                  time TEXT,
                  total REAL,
                  status TEXT)''')
    
    # Order items table
    c.execute('''CREATE TABLE IF NOT EXISTS order_items
                 (order_id INTEGER, 
                  product_id INTEGER, 
                  quantity INTEGER,
                  price_at_time REAL)''')
    
    # Daily sales table
    c.execute('''CREATE TABLE IF NOT EXISTS daily_sales
                 (date TEXT PRIMARY KEY, 
                  total_sales REAL,
                  order_count INTEGER)''')
    
    # Purchase orders table
    c.execute('''CREATE TABLE IF NOT EXISTS purchase_orders
                 (id INTEGER PRIMARY KEY,
                  supplier TEXT,
                  date TEXT,
                  time TEXT,
                  total REAL,
                  status TEXT)''')
    
    # Purchase items table
    c.execute('''CREATE TABLE IF NOT EXISTS purchase_items
                 (purchase_id INTEGER,
                  product_id INTEGER,
                  quantity INTEGER,
                  cost_price REAL)''')
    
    # Purchase returns table
    c.execute('''CREATE TABLE IF NOT EXISTS purchase_returns
                 (id INTEGER PRIMARY KEY,
                  supplier TEXT,
                  date TEXT,
                  time TEXT,
                  total REAL,
                  reason TEXT)''')
    
    # Return items table
    c.execute('''CREATE TABLE IF NOT EXISTS return_items
                 (return_id INTEGER,
                  product_id INTEGER,
                  quantity INTEGER,
                  cost_price REAL)''')
    
    # Sales Returns table
    c.execute('''CREATE TABLE IF NOT EXISTS sales_returns
                 (id INTEGER PRIMARY KEY,
                  order_id INTEGER,
                  customer TEXT,
                  date TEXT,
                  time TEXT,
                  total_refund REAL,
                  reason TEXT,
                  status TEXT)''')
    
    # Sales Return items table
    c.execute('''CREATE TABLE IF NOT EXISTS sales_return_items
                 (return_id INTEGER,
                  product_id INTEGER,
                  quantity INTEGER,
                  refund_amount REAL)''')
    
    # Settings table
    c.execute('''CREATE TABLE IF NOT EXISTS settings
                 (key TEXT PRIMARY KEY, value TEXT)''')
    
    # Default admin user
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password, role) VALUES ('admin', 'admin123', 'admin')")
        log("Default admin user created (admin/admin123)", "SYSTEM")
    
    # Default settings
    c.execute("SELECT * FROM settings WHERE key='app_title'")
    if not c.fetchone():
        c.execute("INSERT INTO settings (key, value) VALUES ('app_title', 'Pace Baker Pro')")
        c.execute("INSERT INTO settings (key, value) VALUES ('dev_name', 'Rizwan Ali Sajidi Mehar')")
        c.execute("INSERT INTO settings (key, value) VALUES ('dev_phone', '03068589841')")
        c.execute("INSERT INTO settings (key, value) VALUES ('settings_password', 'admin123')")
        # Store machine ID in settings so we can use it later
        machine_id = get_machine_id()
        c.execute("INSERT INTO settings (key, value) VALUES ('machine_id', ?)", (machine_id,))
        log("Default settings created", "SYSTEM")
    
    conn.commit()
    conn.close()
    log("Database initialized successfully", "SYSTEM")

# ====== MAIN APPLICATION ======
class PaceBakerPro:
    def __init__(self, root):
        self.root = root
        self.root.geometry("1300x800")
        self.root.configure(bg="#1a1a2e")
        
        # Styling
        self.colors = {
            "bg": "#1a1a2e",
            "fg": "#ffffff",
            "accent": "#e94560",
            "success": "#4ecca3",
            "warning": "#f8a5c2",
            "card": "#16213e",
            "border": "#0f3460"
        }
        
        self.current_user = None
        self.cart = []
        self.daily_total = 0.0
        self.last_order_id = None
        self.last_bill_content = ""
        
        # First, initialize database (so settings table exists)
        init_db()
        
        # Then load settings
        self.load_settings()
        
        # Check license
        if not check_license():
            self.show_license_block()
            return
        
        # Set app title
        self.root.title(f"🏪 {self.app_title} - Professional Bakery Management")
        
        # Show login
        self.show_login()
        
        # Start clock update
        self.update_clock()
    
    def show_license_block(self):
        """Show license block message and exit"""
        for widget in self.root.winfo_children():
            widget.destroy()
        
        tk.Label(self.root, text="🚫 LICENSE BLOCKED", font=("Arial", 24, "bold"), 
                 fg=self.colors["accent"], bg=self.colors["bg"]).pack(expand=True)
        tk.Label(self.root, text="This software is not activated.\nPlease contact the developer to activate.", 
                 font=("Arial", 14), fg=self.colors["fg"], bg=self.colors["bg"]).pack()
        tk.Label(self.root, text=f"Developed by: {self.dev_name}\n📞 {self.dev_phone}", 
                 font=("Arial", 12), fg="#a0a0a0", bg=self.colors["bg"]).pack(pady=10)
        tk.Button(self.root, text="Exit", command=self.root.destroy, 
                  bg=self.colors["accent"], fg="white", font=("Arial", 12)).pack(pady=10)
        
        log("License check failed - application blocked", "LICENSE")
    
    def load_settings(self):
        """Load settings from database"""
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT key, value FROM settings")
        rows = c.fetchall()
        conn.close()
        
        settings = dict(rows)
        self.app_title = settings.get('app_title', 'Pace Baker Pro')
        self.dev_name = settings.get('dev_name', 'Rizwan Ali Sajidi Mehar')
        self.dev_phone = settings.get('dev_phone', '03068589841')
        self.settings_password = settings.get('settings_password', 'admin123')
        self.machine_id = settings.get('machine_id', get_machine_id())
    
    def update_settings_in_db(self, key, value):
        """Update a setting in database"""
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("UPDATE settings SET value=? WHERE key=?", (value, key))
        conn.commit()
        conn.close()
        self.load_settings()  # Reload
    
    # ====== CLOCK SYSTEM ======
    def update_clock(self):
        now = datetime.datetime.now()
        date_str = now.strftime("%A, %B %d, %Y")
        time_str = now.strftime("%H:%M:%S")
        
        if hasattr(self, 'clock_label'):
            self.clock_label.config(text=f"📅 {date_str}  🕐 {time_str}")
        
        # Update daily sales if on dashboard
        if hasattr(self, 'daily_sales_label'):
            self.update_daily_sales_display()
        
        self.root.after(1000, self.update_clock)
    
    # ====== LOGIN SCREEN ======
    def show_login(self):
        log("Loading login screen...", "UI")
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # Background frame
        main_frame = tk.Frame(self.root, bg=self.colors["bg"])
        main_frame.pack(fill="both", expand=True)
        
        # Login container
        login_frame = tk.Frame(main_frame, bg=self.colors["card"], padx=40, pady=40, relief="raised", bd=2)
        login_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        # Logo
        tk.Label(login_frame, text="🏪", font=("Arial", 50), bg=self.colors["card"], fg=self.colors["accent"]).pack(pady=10)
        tk.Label(login_frame, text=self.app_title, font=("Arial", 28, "bold"), bg=self.colors["card"], fg=self.colors["fg"]).pack()
        tk.Label(login_frame, text="Bakery Management System", font=("Arial", 12), bg=self.colors["card"], fg="#a0a0a0").pack(pady=5)
        
        # Developer info on login
        dev_frame = tk.Frame(login_frame, bg=self.colors["card"])
        dev_frame.pack(pady=10)
        tk.Label(dev_frame, text=f"Developed by: {self.dev_name}", font=("Arial", 9), bg=self.colors["card"], fg="#a0a0a0").pack()
        tk.Label(dev_frame, text=f"📞 {self.dev_phone}", font=("Arial", 9), bg=self.colors["card"], fg="#a0a0a0").pack()
        
        # Login form
        tk.Label(login_frame, text="Username:", font=("Arial", 11), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", pady=(20, 5))
        self.user_entry = tk.Entry(login_frame, font=("Arial", 12), width=25, bg="#2d2d44", fg="white", insertbackground="white")
        self.user_entry.pack(pady=5)
        
        tk.Label(login_frame, text="Password:", font=("Arial", 11), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", pady=(10, 5))
        self.pass_entry = tk.Entry(login_frame, font=("Arial", 12), width=25, show="•", bg="#2d2d44", fg="white", insertbackground="white")
        self.pass_entry.pack(pady=5)
        
        # Login button
        btn = tk.Button(login_frame, text="🔐 Login", font=("Arial", 12, "bold"), 
                        bg=self.colors["accent"], fg="white", 
                        command=self.login,
                        relief="flat", padx=20, pady=8, cursor="hand2")
        btn.pack(pady=20)
        btn.bind("<Enter>", lambda e: btn.configure(bg="#c73550"))
        btn.bind("<Leave>", lambda e: btn.configure(bg=self.colors["accent"]))
        
        # Status label
        self.status_label = tk.Label(login_frame, text="", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["warning"])
        self.status_label.pack()
        
        # Clock on login
        clock_frame = tk.Frame(main_frame, bg=self.colors["bg"])
        clock_frame.pack(side="bottom", pady=20)
        self.clock_label = tk.Label(clock_frame, font=("Arial", 12), bg=self.colors["bg"], fg="#a0a0a0")
        self.clock_label.pack()
        
        log("Login screen ready", "UI")
    
    def login(self):
        username = self.user_entry.get()
        password = self.pass_entry.get()
        
        log(f"Login attempt: {username}", "AUTH")
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = c.fetchone()
        conn.close()
        
        if user:
            self.current_user = username
            log(f"User '{username}' logged in successfully", "AUTH")
            self.show_dashboard()
        else:
            self.status_label.config(text="❌ Invalid credentials", fg=self.colors["warning"])
            log(f"Failed login for '{username}'", "AUTH")
    
    # ====== DASHBOARD ======
    def show_dashboard(self):
        log("Loading dashboard...", "UI")
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # Create menu bar
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)
        help_menu.add_command(label="Settings (Developer)", command=self.show_settings)
        
        # Main container
        main_container = tk.Frame(self.root, bg=self.colors["bg"])
        main_container.pack(fill="both", expand=True)
        
        # Top bar
        top_bar = tk.Frame(main_container, bg=self.colors["card"], height=70)
        top_bar.pack(fill="x")
        
        # Logo and title
        tk.Label(top_bar, text=f"🏪 {self.app_title}", font=("Arial", 18, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(side="left", padx=20)
        
        # Clock
        self.clock_label = tk.Label(top_bar, font=("Arial", 12), bg=self.colors["card"], fg="#a0a0a0")
        self.clock_label.pack(side="left", padx=20)
        
        # User info
        user_frame = tk.Frame(top_bar, bg=self.colors["card"])
        user_frame.pack(side="right", padx=20)
        tk.Label(user_frame, text=f"👤 {self.current_user}", font=("Arial", 12), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(side="left", padx=5)
        tk.Button(user_frame, text="🚪 Logout", font=("Arial", 10), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.show_login, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Dashboard content
        content = tk.Frame(main_container, bg=self.colors["bg"])
        content.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Statistics cards
        stats_frame = tk.Frame(content, bg=self.colors["bg"])
        stats_frame.pack(fill="x", pady=10)
        
        # Daily sales card
        sales_card = tk.Frame(stats_frame, bg=self.colors["card"], padx=15, pady=10, relief="raised", bd=1)
        sales_card.pack(side="left", fill="x", expand=True, padx=5)
        tk.Label(sales_card, text="📊 Daily Sales", font=("Arial", 10), bg=self.colors["card"], fg="#a0a0a0").pack(anchor="w")
        self.daily_sales_label = tk.Label(sales_card, text="$0.00", font=("Arial", 20, "bold"), bg=self.colors["card"], fg=self.colors["success"])
        self.daily_sales_label.pack(anchor="w")
        
        # Total orders card
        orders_card = tk.Frame(stats_frame, bg=self.colors["card"], padx=15, pady=10, relief="raised", bd=1)
        orders_card.pack(side="left", fill="x", expand=True, padx=5)
        tk.Label(orders_card, text="📦 Total Orders", font=("Arial", 10), bg=self.colors["card"], fg="#a0a0a0").pack(anchor="w")
        self.total_orders_label = tk.Label(orders_card, text="0", font=("Arial", 20, "bold"), bg=self.colors["card"], fg=self.colors["accent"])
        self.total_orders_label.pack(anchor="w")
        
        # Products count card
        products_card = tk.Frame(stats_frame, bg=self.colors["card"], padx=15, pady=10, relief="raised", bd=1)
        products_card.pack(side="left", fill="x", expand=True, padx=5)
        tk.Label(products_card, text="🍞 Products", font=("Arial", 10), bg=self.colors["card"], fg="#a0a0a0").pack(anchor="w")
        self.products_count_label = tk.Label(products_card, text="0", font=("Arial", 20, "bold"), bg=self.colors["card"], fg=self.colors["warning"])
        self.products_count_label.pack(anchor="w")
        
        # Tabs
        tab_control = ttk.Notebook(content)
        tab_control.pack(fill="both", expand=True, pady=10)
        
        # Style tabs
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=self.colors["bg"])
        style.configure("TNotebook.Tab", background=self.colors["card"], foreground="white", padding=[10, 5])
        style.map("TNotebook.Tab", background=[("selected", self.colors["accent"])])
        
        # Product tab
        self.product_tab = tk.Frame(tab_control, bg=self.colors["bg"])
        tab_control.add(self.product_tab, text="🍰 Products")
        self.build_product_tab()
        
        # Order tab
        self.order_tab = tk.Frame(tab_control, bg=self.colors["bg"])
        tab_control.add(self.order_tab, text="🛒 Orders")
        self.build_order_tab()
        
        # Purchase tab
        self.purchase_tab = tk.Frame(tab_control, bg=self.colors["bg"])
        tab_control.add(self.purchase_tab, text="📦 Purchase")
        self.build_purchase_tab()
        
        # Sales Return tab
        self.sales_return_tab = tk.Frame(tab_control, bg=self.colors["bg"])
        tab_control.add(self.sales_return_tab, text="🔄 Sale Return")
        self.build_sales_return_tab()
        
        # Reports tab
        self.report_tab = tk.Frame(tab_control, bg=self.colors["bg"])
        tab_control.add(self.report_tab, text="📈 Reports")
        self.build_report_tab()
        
        # Backup tab
        self.backup_tab = tk.Frame(tab_control, bg=self.colors["bg"])
        tab_control.add(self.backup_tab, text="💾 Backup")
        self.build_backup_tab()
        
        # Refresh data
        self.refresh_dashboard_data()
        log("Dashboard loaded successfully", "UI")
    
    def refresh_dashboard_data(self):
        # Update daily sales
        self.update_daily_sales_display()
        
        # Update total orders
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM orders")
        total_orders = c.fetchone()[0]
        self.total_orders_label.config(text=str(total_orders))
        
        # Update products count
        c.execute("SELECT COUNT(*) FROM products")
        total_products = c.fetchone()[0]
        self.products_count_label.config(text=str(total_products))
        conn.close()
    
    def update_daily_sales_display(self):
        today = datetime.date.today().isoformat()
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT total_sales FROM daily_sales WHERE date=?", (today,))
        row = c.fetchone()
        conn.close()
        
        if row:
            self.daily_total = row[0]
        else:
            self.daily_total = 0.0
        
        if hasattr(self, 'daily_sales_label'):
            self.daily_sales_label.config(text=f"${self.daily_total:.2f}")
        
        log(f"Daily sales updated: ${self.daily_total:.2f}", "SALES")
    
    # ====== ABOUT DIALOG ======
    def show_about(self):
        about = tk.Toplevel(self.root)
        about.title("About")
        about.geometry("400x300")
        about.configure(bg=self.colors["card"])
        
        tk.Label(about, text="🏪", font=("Arial", 40), bg=self.colors["card"], fg=self.colors["accent"]).pack(pady=10)
        tk.Label(about, text=self.app_title, font=("Arial", 18, "bold"), bg=self.colors["card"], fg=self.colors["fg"]).pack()
        tk.Label(about, text="Bakery Management System", font=("Arial", 12), bg=self.colors["card"], fg="#a0a0a0").pack(pady=5)
        tk.Label(about, text="Version 5.0", font=("Arial", 10), bg=self.colors["card"], fg="#a0a0a0").pack()
        
        tk.Label(about, text=f"Developed by: {self.dev_name}", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["fg"]).pack(pady=10)
        tk.Label(about, text=f"📞 {self.dev_phone}", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["fg"]).pack()
        tk.Label(about, text=f"Machine ID: {self.machine_id}", font=("Arial", 8), bg=self.colors["card"], fg="#a0a0a0").pack()
        
        tk.Button(about, text="OK", command=about.destroy, bg=self.colors["accent"], fg="white", 
                  font=("Arial", 10), relief="flat", cursor="hand2").pack(pady=20)
    
    # ====== SETTINGS DIALOG ======
    def show_settings(self):
        """Settings dialog - password protected for developer"""
        # Ask for password
        password = simpledialog.askstring("Settings", "Enter developer password:", show="*")
        if password is None:
            return
        if password != self.settings_password:
            messagebox.showerror("Error", "Incorrect password!")
            return
        
        # Open settings window
        settings = tk.Toplevel(self.root)
        settings.title("Settings (Developer Only)")
        settings.geometry("450x400")
        settings.configure(bg=self.colors["card"])
        
        tk.Label(settings, text="⚙️ Developer Settings", font=("Arial", 16, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(pady=10)
        
        # App Title
        tk.Label(settings, text="App Title:", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", padx=20)
        title_entry = tk.Entry(settings, font=("Arial", 10), bg="#2d2d44", fg="white", width=30)
        title_entry.insert(0, self.app_title)
        title_entry.pack(pady=2, padx=20, fill="x")
        
        # Developer Name
        tk.Label(settings, text="Developer Name:", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", padx=20)
        dev_name_entry = tk.Entry(settings, font=("Arial", 10), bg="#2d2d44", fg="white", width=30)
        dev_name_entry.insert(0, self.dev_name)
        dev_name_entry.pack(pady=2, padx=20, fill="x")
        
        # Phone Number
        tk.Label(settings, text="Phone Number:", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", padx=20)
        phone_entry = tk.Entry(settings, font=("Arial", 10), bg="#2d2d44", fg="white", width=30)
        phone_entry.insert(0, self.dev_phone)
        phone_entry.pack(pady=2, padx=20, fill="x")
        
        # Settings Password (change password)
        tk.Label(settings, text="New Settings Password (optional):", font=("Arial", 10), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", padx=20)
        pass_entry = tk.Entry(settings, font=("Arial", 10), bg="#2d2d44", fg="white", width=30, show="•")
        pass_entry.pack(pady=2, padx=20, fill="x")
        
        def save_settings():
            new_title = title_entry.get().strip()
            new_dev_name = dev_name_entry.get().strip()
            new_phone = phone_entry.get().strip()
            new_pass = pass_entry.get().strip()
            
            if not new_title:
                messagebox.showerror("Error", "Title cannot be empty")
                return
            if not new_dev_name:
                messagebox.showerror("Error", "Developer name cannot be empty")
                return
            if not new_phone:
                messagebox.showerror("Error", "Phone number cannot be empty")
                return
            
            # Update database
            self.update_settings_in_db('app_title', new_title)
            self.update_settings_in_db('dev_name', new_dev_name)
            self.update_settings_in_db('dev_phone', new_phone)
            if new_pass:
                self.update_settings_in_db('settings_password', new_pass)
            
            # Update app title
            self.root.title(f"🏪 {new_title} - Professional Bakery Management")
            self.app_title = new_title
            self.dev_name = new_dev_name
            self.dev_phone = new_phone
            self.settings_password = new_pass if new_pass else self.settings_password
            
            messagebox.showinfo("Success", "Settings updated successfully!\nPlease restart the app for all changes to take effect.")
            settings.destroy()
            self.show_dashboard()  # Refresh dashboard with new title
        
        btn_frame = tk.Frame(settings, bg=self.colors["card"])
        btn_frame.pack(pady=20)
        tk.Button(btn_frame, text="💾 Save", font=("Arial", 12, "bold"), 
                  bg=self.colors["success"], fg="white", 
                  command=save_settings, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="Cancel", font=("Arial", 12, "bold"), 
                  bg=self.colors["accent"], fg="white", 
                  command=settings.destroy, relief="flat", cursor="hand2").pack(side="left", padx=5)
    
    # ====== PRODUCT TAB ======
    def build_product_tab(self):
        # Toolbar
        toolbar = tk.Frame(self.product_tab, bg=self.colors["bg"])
        toolbar.pack(fill="x", pady=5)
        
        tk.Button(toolbar, text="➕ Add Product", font=("Arial", 10), 
                  bg=self.colors["success"], fg="white", 
                  command=self.add_product, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(toolbar, text="✏️ Edit Product", font=("Arial", 10), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.edit_product, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(toolbar, text="🗑️ Delete Product", font=("Arial", 10), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.delete_product, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(toolbar, text="🔄 Refresh", font=("Arial", 10), 
                  bg="#2d2d44", fg="white", 
                  command=self.refresh_products, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Product treeview with scrollbar
        tree_frame = tk.Frame(self.product_tab, bg=self.colors["bg"])
        tree_frame.pack(fill="both", expand=True)
        
        scroll_y = tk.Scrollbar(tree_frame, orient="vertical")
        scroll_x = tk.Scrollbar(tree_frame, orient="horizontal")
        
        columns = ("ID", "🍞 Product", "💰 Price", "📦 Stock", "📂 Category", "📅 Created")
        self.product_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", 
                                         yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        scroll_y.config(command=self.product_tree.yview)
        scroll_x.config(command=self.product_tree.xview)
        
        for col in columns:
            self.product_tree.heading(col, text=col)
            self.product_tree.column(col, width=120)
        
        self.product_tree.pack(fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        
        self.refresh_products()
    
    def refresh_products(self):
        for row in self.product_tree.get_children():
            self.product_tree.delete(row)
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT * FROM products ORDER BY id DESC")
        rows = c.fetchall()
        conn.close()
        
        for row in rows:
            # Add emoji based on category
            emoji = "🍞"
            if row[4] and "cake" in row[4].lower():
                emoji = "🎂"
            elif row[4] and "bread" in row[4].lower():
                emoji = "🍞"
            elif row[4] and "cookie" in row[4].lower():
                emoji = "🍪"
            elif row[4] and "pastry" in row[4].lower():
                emoji = "🥐"
            
            display_row = (row[0], f"{emoji} {row[1]}", f"${row[2]:.2f}", row[3], row[4] or "General", row[5] or "N/A")
            self.product_tree.insert("", "end", values=display_row)
        
        log(f"Refreshed products: {len(rows)} items", "DB")
    
    def add_product(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("➕ Add New Product")
        dialog.geometry("400x400")
        dialog.configure(bg=self.colors["card"])
        
        tk.Label(dialog, text="Add New Product", font=("Arial", 16, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(pady=10)
        
        fields = [
            ("Product Name:", "name"),
            ("Price ($):", "price"),
            ("Stock Quantity:", "stock"),
            ("Category:", "category")
        ]
        
        entries = {}
        
        for label, key in fields:
            tk.Label(dialog, text=label, font=("Arial", 10), bg=self.colors["card"], 
                     fg=self.colors["fg"]).pack(anchor="w", padx=20, pady=(5, 0))
            entry = tk.Entry(dialog, font=("Arial", 11), bg="#2d2d44", fg="white", insertbackground="white")
            entry.pack(fill="x", padx=20, pady=2)
            entries[key] = entry
        
        def save():
            try:
                name = entries["name"].get().strip()
                price = float(entries["price"].get())
                stock = int(entries["stock"].get())
                category = entries["category"].get().strip()
                
                if not name:
                    messagebox.showerror("Error", "Product name is required")
                    return
                
                conn = sqlite3.connect(DB_NAME)
                c = conn.cursor()
                created_date = datetime.date.today().isoformat()
                c.execute("INSERT INTO products (name, price, stock, category, created_date) VALUES (?, ?, ?, ?, ?)",
                          (name, price, stock, category, created_date))
                conn.commit()
                conn.close()
                
                log(f"Product added: {name} (${price}, stock: {stock})", "DB")
                messagebox.showinfo("Success", f"✅ Product '{name}' added successfully!")
                dialog.destroy()
                self.refresh_products()
                self.refresh_dashboard_data()
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numbers for price and stock")
        
        tk.Button(dialog, text="💾 Save Product", font=("Arial", 12, "bold"), 
                  bg=self.colors["success"], fg="white", 
                  command=save, relief="flat", cursor="hand2").pack(pady=20)
    
    def edit_product(self):
        selected = self.product_tree.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select a product to edit")
            return
        
        values = self.product_tree.item(selected[0])['values']
        pid = values[0]
        name = values[1].split(" ", 1)[1]  # Remove emoji
        price = float(values[2].replace("$", ""))
        stock = values[3]
        category = values[4]
        
        dialog = tk.Toplevel(self.root)
        dialog.title(f"✏️ Edit Product: {name}")
        dialog.geometry("400x400")
        dialog.configure(bg=self.colors["card"])
        
        tk.Label(dialog, text=f"Edit Product: {name}", font=("Arial", 16, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(pady=10)
        
        fields = [
            ("Product Name:", "name", name),
            ("Price ($):", "price", str(price)),
            ("Stock Quantity:", "stock", str(stock)),
            ("Category:", "category", category)
        ]
        
        entries = {}
        
        for label, key, default in fields:
            tk.Label(dialog, text=label, font=("Arial", 10), bg=self.colors["card"], 
                     fg=self.colors["fg"]).pack(anchor="w", padx=20, pady=(5, 0))
            entry = tk.Entry(dialog, font=("Arial", 11), bg="#2d2d44", fg="white", insertbackground="white")
            entry.insert(0, default)
            entry.pack(fill="x", padx=20, pady=2)
            entries[key] = entry
        
        def save():
            try:
                name = entries["name"].get().strip()
                price = float(entries["price"].get())
                stock = int(entries["stock"].get())
                category = entries["category"].get().strip()
                
                if not name:
                    messagebox.showerror("Error", "Product name is required")
                    return
                
                conn = sqlite3.connect(DB_NAME)
                c = conn.cursor()
                c.execute("UPDATE products SET name=?, price=?, stock=?, category=? WHERE id=?",
                          (name, price, stock, category, pid))
                conn.commit()
                conn.close()
                
                log(f"Product edited: ID {pid} -> {name} (${price}, stock: {stock})", "DB")
                messagebox.showinfo("Success", f"✅ Product '{name}' updated successfully!")
                dialog.destroy()
                self.refresh_products()
                self.refresh_dashboard_data()
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numbers for price and stock")
        
        tk.Button(dialog, text="💾 Update Product", font=("Arial", 12, "bold"), 
                  bg=self.colors["warning"], fg="white", 
                  command=save, relief="flat", cursor="hand2").pack(pady=20)
    
    def delete_product(self):
        selected = self.product_tree.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select a product to delete")
            return
        
        values = self.product_tree.item(selected[0])['values']
        pid = values[0]
        name = values[1].split(" ", 1)[1]
        
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{name}'?"):
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("DELETE FROM products WHERE id=?", (pid,))
            conn.commit()
            conn.close()
            
            log(f"Product deleted: ID {pid} - {name}", "DB")
            messagebox.showinfo("Success", f"✅ Product '{name}' deleted!")
            self.refresh_products()
            self.refresh_dashboard_data()
    
    # ====== ORDER TAB ======
    def build_order_tab(self):
        # Split into two panels
        main_panel = tk.Frame(self.order_tab, bg=self.colors["bg"])
        main_panel.pack(fill="both", expand=True)
        
        # Left panel: Product selection
        left_panel = tk.Frame(main_panel, bg=self.colors["card"], padx=10, pady=10, relief="raised", bd=1)
        left_panel.pack(side="left", fill="both", expand=True, padx=5)
        
        tk.Label(left_panel, text="🛍️ Available Products", font=("Arial", 12, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        # Product list for ordering
        self.order_product_tree = ttk.Treeview(left_panel, columns=("ID", "Product", "Price", "Stock"), 
                                                show="headings", height=12)
        self.order_product_tree.heading("ID", text="ID")
        self.order_product_tree.heading("Product", text="🍞 Product")
        self.order_product_tree.heading("Price", text="💰 Price")
        self.order_product_tree.heading("Stock", text="📦 Stock")
        self.order_product_tree.column("ID", width=50)
        self.order_product_tree.column("Product", width=150)
        self.order_product_tree.column("Price", width=80)
        self.order_product_tree.column("Stock", width=80)
        self.order_product_tree.pack(fill="both", expand=True, pady=5)
        self.order_product_tree.bind("<Double-1>", self.add_to_cart)
        
        tk.Button(left_panel, text="➕ Add to Cart (Double-click)", font=("Arial", 10), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.add_selected_to_cart, relief="flat", cursor="hand2").pack(pady=5)
        
        # Right panel: Cart
        right_panel = tk.Frame(main_panel, bg=self.colors["card"], padx=10, pady=10, relief="raised", bd=1)
        right_panel.pack(side="right", fill="both", expand=True, padx=5)
        
        tk.Label(right_panel, text="🧺 Shopping Cart", font=("Arial", 12, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        # Cart list
        self.cart_listbox = tk.Listbox(right_panel, font=("Arial", 10), bg="#2d2d44", fg="white", height=12)
        self.cart_listbox.pack(fill="both", expand=True, pady=5)
        
        # Cart controls
        cart_controls = tk.Frame(right_panel, bg=self.colors["card"])
        cart_controls.pack(fill="x", pady=5)
        
        tk.Button(cart_controls, text="🗑️ Remove Selected", font=("Arial", 9), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.remove_from_cart, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(cart_controls, text="🧹 Clear Cart", font=("Arial", 9), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.clear_cart, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Customer and total
        customer_frame = tk.Frame(right_panel, bg=self.colors["card"])
        customer_frame.pack(fill="x", pady=5)
        
        tk.Label(customer_frame, text="👤 Customer:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(side="left", padx=5)
        self.customer_entry = tk.Entry(customer_frame, font=("Arial", 10), bg="#2d2d44", fg="white", insertbackground="white")
        self.customer_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        self.cart_total_label = tk.Label(right_panel, text="Total: $0.00", font=("Arial", 14, "bold"), 
                                         bg=self.colors["card"], fg=self.colors["success"])
        self.cart_total_label.pack(pady=5)
        
        # Order and Print Buttons
        action_frame = tk.Frame(right_panel, bg=self.colors["card"])
        action_frame.pack(pady=5)
        
        tk.Button(action_frame, text="✅ Place Order", font=("Arial", 12, "bold"), 
                  bg=self.colors["success"], fg="white", 
                  command=self.place_order, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(action_frame, text="🖨️ Print Last Bill", font=("Arial", 12, "bold"), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.print_last_bill, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Refresh order products
        self.refresh_order_products()
    
    def refresh_order_products(self):
        for row in self.order_product_tree.get_children():
            self.order_product_tree.delete(row)
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, name, price, stock FROM products WHERE stock > 0 ORDER BY name")
        rows = c.fetchall()
        conn.close()
        
        for row in rows:
            # Add emoji based on name
            emoji = "🍞"
            name_lower = row[1].lower()
            if "cake" in name_lower:
                emoji = "🎂"
            elif "bread" in name_lower:
                emoji = "🍞"
            elif "cookie" in name_lower:
                emoji = "🍪"
            elif "pastry" in name_lower:
                emoji = "🥐"
            elif "donut" in name_lower:
                emoji = "🍩"
            elif "croissant" in name_lower:
                emoji = "🥐"
            
            display_row = (row[0], f"{emoji} {row[1]}", f"${row[2]:.2f}", row[3])
            self.order_product_tree.insert("", "end", values=display_row)
    
    def add_to_cart(self, event):
        self.add_selected_to_cart()
    
    def add_selected_to_cart(self):
        selected = self.order_product_tree.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select a product")
            return
        
        values = self.order_product_tree.item(selected[0])['values']
        pid = values[0]
        name = values[1].split(" ", 1)[1]
        price = float(values[2].replace("$", ""))
        stock = values[3]
        
        qty = simpledialog.askinteger("Quantity", f"How many '{name}'?", minvalue=1, maxvalue=stock)
        if qty is None or qty <= 0:
            return
        
        self.cart.append((pid, name, qty, price))
        self.update_cart_display()
        log(f"Added to cart: {name} x{qty} (${price*qty:.2f})", "CART")
    
    def remove_from_cart(self):
        selected = self.cart_listbox.curselection()
        if not selected:
            messagebox.showwarning("Select", "Please select an item from cart")
            return
        
        idx = selected[0]
        removed = self.cart.pop(idx)
        self.update_cart_display()
        log(f"Removed from cart: {removed[1]} x{removed[2]}", "CART")
    
    def clear_cart(self):
        if self.cart:
            self.cart = []
            self.update_cart_display()
            log("Cart cleared", "CART")
    
    def update_cart_display(self):
        self.cart_listbox.delete(0, "end")
        total = 0.0
        for pid, name, qty, price in self.cart:
            line_total = qty * price
            total += line_total
            self.cart_listbox.insert("end", f"{name} x{qty} = ${line_total:.2f}")
        
        self.cart_total_label.config(text=f"Total: ${total:.2f}")
    
    def place_order(self):
        """Place order with proper error handling"""
        print("\n🔍 DEBUG: Starting place_order()...")
        
        # Check cart
        if not self.cart:
            messagebox.showwarning("Empty Cart", "Please add products to cart first")
            print("❌ DEBUG: Cart empty")
            return
        
        print(f"✅ DEBUG: Cart has {len(self.cart)} items")
        
        # Check customer name
        customer = self.customer_entry.get().strip()
        if not customer:
            messagebox.showwarning("Customer Required", "Please enter customer name")
            print("❌ DEBUG: Customer name missing")
            return
        
        print(f"✅ DEBUG: Customer: {customer}")
        
        # Calculate total
        total = sum(qty * price for _, _, qty, price in self.cart)
        print(f"✅ DEBUG: Total = ${total:.2f}")
        
        # === DATABASE OPERATION ===
        conn = None
        try:
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            
            # Insert order
            date = datetime.date.today().isoformat()
            time_now = datetime.datetime.now().strftime("%H:%M:%S")
            c.execute("INSERT INTO orders (customer, date, time, total, status) VALUES (?, ?, ?, ?, ?)",
                      (customer, date, time_now, total, "Completed"))
            order_id = c.lastrowid
            self.last_order_id = order_id
            print(f"✅ DEBUG: Order ID = {order_id}")
            
            # Insert order items & update stock
            for pid, name, qty, price in self.cart:
                # Insert order item
                c.execute("INSERT INTO order_items (order_id, product_id, quantity, price_at_time) VALUES (?, ?, ?, ?)",
                          (order_id, pid, qty, price))
                print(f"✅ DEBUG: Added item {name} x{qty}")
                
                # Update stock
                c.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid))
                c.execute("SELECT stock FROM products WHERE id=?", (pid,))
                new_stock = c.fetchone()[0]
                print(f"✅ DEBUG: {name} new stock = {new_stock}")
            
            # Update daily sales
            c.execute("SELECT total_sales, order_count FROM daily_sales WHERE date=?", (date,))
            row = c.fetchone()
            if row:
                new_total = row[0] + total
                new_count = row[1] + 1
                c.execute("UPDATE daily_sales SET total_sales=?, order_count=? WHERE date=?", (new_total, new_count, date))
                print(f"✅ DEBUG: Daily sales updated: ${new_total:.2f}, orders: {new_count}")
            else:
                c.execute("INSERT INTO daily_sales (date, total_sales, order_count) VALUES (?, ?, ?)", (date, total, 1))
                print(f"✅ DEBUG: Daily sales created: ${total:.2f}, orders: 1")
            
            conn.commit()
            print("✅ DEBUG: Database commit successful")
            conn.close()
            
            # Generate bill content (NO TAX)
            self.last_bill_content = self.generate_bill_content(order_id, customer, total, time_now, date)
            
            # Log and print bill
            log(f"Order placed: #{order_id} for {customer} (Total: ${total:.2f})", "ORDER")
            self.print_bill_terminal(order_id, customer, total, time_now, date)
            self.show_bill_dialog(order_id, customer, total, date, time_now)
            
            # Clear cart and refresh
            self.cart = []
            self.customer_entry.delete(0, "end")
            self.update_cart_display()
            self.refresh_order_products()
            self.refresh_dashboard_data()
            
            messagebox.showinfo("Order Placed", f"✅ Order #{order_id} for {customer} placed successfully!\nTotal: ${total:.2f}")
            print("✅ DEBUG: Order completed successfully")
            
        except Exception as e:
            print(f"❌ DEBUG: Error in place_order: {str(e)}")
            if conn:
                conn.rollback()
                conn.close()
            messagebox.showerror("Order Error", f"❌ Error placing order:\n{str(e)}")
            log(f"Order error: {str(e)}", "ERROR")
    
    def generate_bill_content(self, order_id, customer, total, time_now, date):
        """Generate bill content without tax"""
        bill_content = f"""
{'='*50}
🏪 {self.app_title} - INVOICE
{'='*50}

Order #: {order_id}
Customer: {customer}
Date: {date}
Time: {time_now}

{'='*50}
ITEM DETAILS
{'='*50}

"""
        for pid, name, qty, price in self.cart:
            line_total = qty * price
            bill_content += f"{name} x{qty} = ${line_total:.2f}\n"
        
        bill_content += f"""
{'='*50}
TOTAL: ${total:.2f}
{'='*50}

Developed by: {self.dev_name}
📞 {self.dev_phone}
{'='*50}
THANK YOU FOR SHOPPING!
"""
        return bill_content
    
    def print_bill_terminal(self, order_id, customer, total, time_now, date):
        """Print bill to terminal without tax and NTN"""
        print("\n" + "=" * 70)
        print(f"🏪 {self.app_title} - INVOICE")
        print("=" * 70)
        print(f"Order #: {order_id}")
        print(f"Customer: {customer}")
        print(f"Date: {date}")
        print(f"Time: {time_now}")
        print("-" * 70)
        for pid, name, qty, price in self.cart:
            print(f"  {name} x{qty} = ${price*qty:.2f}")
        print("-" * 70)
        print(f"TOTAL: ${total:.2f}")
        print("-" * 70)
        print(f"Developed by: {self.dev_name}")
        print(f"📞 {self.dev_phone}")
        print("=" * 70 + "\n")
    
    def print_last_bill(self):
        """Print the last bill directly without dialog"""
        if not self.last_bill_content:
            messagebox.showinfo("No Bill", "Please place an order first")
            return
        
        self.print_bill_content(self.last_bill_content)
        messagebox.showinfo("Print", "Last bill sent to printer!")
    
    def print_bill_content(self, bill_content):
        """Print bill content to printer"""
        try:
            temp_file = tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".txt", encoding="utf-8")
            temp_file.write(bill_content)
            temp_file.close()
            
            if os.name == "nt":  # Windows
                os.startfile(temp_file.name)
            else:  # Linux/Mac
                subprocess.call(["lp", temp_file.name])
            
            log("Bill printed", "PRINT")
        except Exception as e:
            log(f"Print error: {str(e)}", "ERROR")
            messagebox.showerror("Print Error", f"❌ Failed to print: {str(e)}")
    
    def show_bill_dialog(self, order_id, customer, total, date, time_now):
        """Show bill in a popup dialog with print option"""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"🧾 Invoice - Order #{order_id}")
        dialog.geometry("550x650")
        dialog.configure(bg="#1a1a2e")
        
        # Bill content
        bill_text = tk.Text(dialog, font=("Consolas", 10), bg="white", fg="black", padx=10, pady=10)
        bill_text.pack(fill="both", expand=True, padx=10, pady=10)
        
        bill_content = self.generate_bill_content(order_id, customer, total, time_now, date)
        bill_text.insert("end", bill_content)
        bill_text.config(state="disabled")
        
        # Buttons
        btn_frame = tk.Frame(dialog, bg="#1a1a2e")
        btn_frame.pack(pady=10)
        
        def print_bill():
            self.print_bill_content(bill_content)
            messagebox.showinfo("Print", "Bill sent to printer!")
        
        tk.Button(btn_frame, text="🖨️ Print Bill", font=("Arial", 12, "bold"), 
                  bg=self.colors["success"], fg="white", 
                  command=print_bill, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="✅ Close", font=("Arial", 12, "bold"), 
                  bg=self.colors["accent"], fg="white", 
                  command=dialog.destroy, relief="flat", cursor="hand2").pack(side="left", padx=5)
    
    # ====== PURCHASE TAB ======
    def build_purchase_tab(self):
        # Two sections: Purchase Stock and Purchase Returns
        main_panel = tk.Frame(self.purchase_tab, bg=self.colors["bg"])
        main_panel.pack(fill="both", expand=True)
        
        # Left: Purchase Stock
        left_panel = tk.Frame(main_panel, bg=self.colors["card"], padx=10, pady=10, relief="raised", bd=1)
        left_panel.pack(side="left", fill="both", expand=True, padx=5)
        
        tk.Label(left_panel, text="📦 Purchase Stock (Add Stock)", font=("Arial", 12, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        # Product selection for purchase
        purchase_frame = tk.Frame(left_panel, bg=self.colors["card"])
        purchase_frame.pack(fill="both", expand=True, pady=5)
        
        tk.Label(purchase_frame, text="Select Product:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        self.purchase_product_var = tk.StringVar()
        self.purchase_product_dropdown = ttk.Combobox(purchase_frame, textvariable=self.purchase_product_var, 
                                                      state="readonly", width=30)
        self.purchase_product_dropdown.pack(fill="x", pady=2)
        self.purchase_product_dropdown.bind("<<ComboboxSelected>>", self.on_purchase_product_select)
        
        tk.Label(purchase_frame, text="Supplier Name:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        self.purchase_supplier_entry = tk.Entry(purchase_frame, font=("Arial", 10), 
                                                 bg="#2d2d44", fg="white", insertbackground="white")
        self.purchase_supplier_entry.pack(fill="x", pady=2)
        
        tk.Label(purchase_frame, text="Quantity:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        self.purchase_qty_entry = tk.Entry(purchase_frame, font=("Arial", 10), 
                                            bg="#2d2d44", fg="white", insertbackground="white")
        self.purchase_qty_entry.pack(fill="x", pady=2)
        
        tk.Label(purchase_frame, text="Cost Price per unit ($):", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        self.purchase_cost_entry = tk.Entry(purchase_frame, font=("Arial", 10), 
                                             bg="#2d2d44", fg="white", insertbackground="white")
        self.purchase_cost_entry.pack(fill="x", pady=2)
        
        # Purchase list
        self.purchase_listbox = tk.Listbox(purchase_frame, font=("Arial", 9), bg="#2d2d44", fg="white", height=6)
        self.purchase_listbox.pack(fill="both", expand=True, pady=5)
        
        # Buttons
        btn_frame = tk.Frame(purchase_frame, bg=self.colors["card"])
        btn_frame.pack(fill="x", pady=5)
        
        tk.Button(btn_frame, text="➕ Add to Purchase List", font=("Arial", 9), 
                  bg=self.colors["success"], fg="white", 
                  command=self.add_to_purchase_list, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="❌ Remove", font=("Arial", 9), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.remove_from_purchase_list, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        tk.Button(left_panel, text="✅ Complete Purchase", font=("Arial", 11, "bold"), 
                  bg=self.colors["success"], fg="white", 
                  command=self.complete_purchase, relief="flat", cursor="hand2").pack(pady=5)
        
        # Right: Purchase Returns
        right_panel = tk.Frame(main_panel, bg=self.colors["card"], padx=10, pady=10, relief="raised", bd=1)
        right_panel.pack(side="right", fill="both", expand=True, padx=5)
        
        tk.Label(right_panel, text="🔄 Purchase Returns", font=("Arial", 12, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        # Product selection for return
        return_frame = tk.Frame(right_panel, bg=self.colors["card"])
        return_frame.pack(fill="both", expand=True, pady=5)
        
        tk.Label(return_frame, text="Select Product:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        self.return_product_var = tk.StringVar()
        self.return_product_dropdown = ttk.Combobox(return_frame, textvariable=self.return_product_var, 
                                                     state="readonly", width=30)
        self.return_product_dropdown.pack(fill="x", pady=2)
        self.return_product_dropdown.bind("<<ComboboxSelected>>", self.on_return_product_select)
        
        tk.Label(return_frame, text="Supplier Name:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        self.return_supplier_entry = tk.Entry(return_frame, font=("Arial", 10), 
                                               bg="#2d2d44", fg="white", insertbackground="white")
        self.return_supplier_entry.pack(fill="x", pady=2)
        
        tk.Label(return_frame, text="Quantity to Return:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        self.return_qty_entry = tk.Entry(return_frame, font=("Arial", 10), 
                                          bg="#2d2d44", fg="white", insertbackground="white")
        self.return_qty_entry.pack(fill="x", pady=2)
        
        tk.Label(return_frame, text="Reason:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        self.return_reason_entry = tk.Entry(return_frame, font=("Arial", 10), 
                                             bg="#2d2d44", fg="white", insertbackground="white")
        self.return_reason_entry.pack(fill="x", pady=2)
        
        # Return list
        self.return_listbox = tk.Listbox(return_frame, font=("Arial", 9), bg="#2d2d44", fg="white", height=6)
        self.return_listbox.pack(fill="both", expand=True, pady=5)
        
        # Buttons
        return_btn_frame = tk.Frame(return_frame, bg=self.colors["card"])
        return_btn_frame.pack(fill="x", pady=5)
        
        tk.Button(return_btn_frame, text="➕ Add to Return List", font=("Arial", 9), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.add_to_return_list, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(return_btn_frame, text="❌ Remove", font=("Arial", 9), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.remove_from_return_list, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        tk.Button(right_panel, text="✅ Complete Return", font=("Arial", 11, "bold"), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.complete_return, relief="flat", cursor="hand2").pack(pady=5)
        
        # Refresh product dropdowns
        self.refresh_purchase_dropdowns()
    
    def refresh_purchase_dropdowns(self):
        """Refresh product dropdowns for purchase tab"""
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, name FROM products ORDER BY name")
        products = c.fetchall()
        conn.close()
        
        product_list = [f"{p[0]}: {p[1]}" for p in products]
        self.purchase_product_dropdown['values'] = product_list
        self.return_product_dropdown['values'] = product_list
    
    def on_purchase_product_select(self, event):
        """When a product is selected for purchase, auto-fill cost price"""
        selected = self.purchase_product_var.get()
        if not selected:
            return
        try:
            pid = int(selected.split(":")[0])
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT price FROM products WHERE id=?", (pid,))
            row = c.fetchone()
            conn.close()
            if row:
                self.purchase_cost_entry.delete(0, "end")
                self.purchase_cost_entry.insert(0, f"{row[0]:.2f}")
        except:
            pass
    
    def on_return_product_select(self, event):
        """When a product is selected for return, show current stock"""
        selected = self.return_product_var.get()
        if not selected:
            return
        try:
            pid = int(selected.split(":")[0])
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT name, stock FROM products WHERE id=?", (pid,))
            row = c.fetchone()
            conn.close()
            if row:
                messagebox.showinfo("Stock Info", f"Product: {row[0]}\nCurrent Stock: {row[1]}")
        except:
            pass
    
    def add_to_purchase_list(self):
        """Add item to purchase list"""
        selected = self.purchase_product_var.get()
        if not selected:
            messagebox.showwarning("Select", "Please select a product")
            return
        
        try:
            pid = int(selected.split(":")[0])
            name = selected.split(":", 1)[1].strip()
            supplier = self.purchase_supplier_entry.get().strip()
            qty = int(self.purchase_qty_entry.get())
            cost = float(self.purchase_cost_entry.get())
            
            if not supplier:
                messagebox.showwarning("Supplier", "Please enter supplier name")
                return
            if qty <= 0:
                messagebox.showwarning("Quantity", "Quantity must be positive")
                return
            if cost <= 0:
                messagebox.showwarning("Cost", "Cost price must be positive")
                return
            
            # Add to purchase list
            self.purchase_listbox.insert("end", f"{name} x{qty} @ ${cost:.2f} each (Supplier: {supplier})")
            log(f"Added to purchase: {name} x{qty} @ ${cost:.2f} from {supplier}", "PURCHASE")
            
            # Clear entries
            self.purchase_qty_entry.delete(0, "end")
            self.purchase_cost_entry.delete(0, "end")
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numbers for quantity and cost")
    
    def remove_from_purchase_list(self):
        """Remove item from purchase list"""
        selected = self.purchase_listbox.curselection()
        if not selected:
            messagebox.showwarning("Select", "Please select an item to remove")
            return
        self.purchase_listbox.delete(selected[0])
        log("Removed from purchase list", "PURCHASE")
    
    def complete_purchase(self):
        """Complete purchase order and update stock"""
        items = []
        for i in range(self.purchase_listbox.size()):
            item = self.purchase_listbox.get(i)
            # Parse: "name xqty @ $cost each (Supplier: supplier)"
            parts = item.split(" x")
            name = parts[0]
            qty_part = parts[1].split(" @ ")[0]
            qty = int(qty_part)
            cost_part = parts[1].split(" @ $")[1].split(" each")[0]
            cost = float(cost_part)
            supplier = item.split("(Supplier: ")[1].rstrip(")")
            items.append((name, qty, cost, supplier))
        
        if not items:
            messagebox.showwarning("Empty", "Purchase list is empty")
            return
        
        # Get product IDs and update stock
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        total_cost = 0
        for name, qty, cost, supplier in items:
            c.execute("SELECT id, price FROM products WHERE name=?", (name,))
            row = c.fetchone()
            if not row:
                messagebox.showerror("Error", f"Product '{name}' not found in database")
                conn.close()
                return
            pid, current_price = row
            
            # Update stock
            c.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, pid))
            
            # Insert purchase item
            total_cost += qty * cost
        
        # Create purchase order
        date = datetime.date.today().isoformat()
        time_now = datetime.datetime.now().strftime("%H:%M:%S")
        c.execute("INSERT INTO purchase_orders (supplier, date, time, total, status) VALUES (?, ?, ?, ?, ?)",
                  (items[0][3], date, time_now, total_cost, "Completed"))
        purchase_id = c.lastrowid
        
        # Insert purchase items
        for name, qty, cost, supplier in items:
            c.execute("SELECT id FROM products WHERE name=?", (name,))
            pid = c.fetchone()[0]
            c.execute("INSERT INTO purchase_items (purchase_id, product_id, quantity, cost_price) VALUES (?, ?, ?, ?)",
                      (purchase_id, pid, qty, cost))
        
        conn.commit()
        conn.close()
        
        log(f"Purchase completed: #{purchase_id} for ${total_cost:.2f}", "PURCHASE")
        messagebox.showinfo("Purchase Complete", f"✅ Purchase #{purchase_id} completed!\nTotal Cost: ${total_cost:.2f}\nStock updated successfully.")
        
        # Clear list
        self.purchase_listbox.delete(0, "end")
        self.purchase_supplier_entry.delete(0, "end")
        self.refresh_products()
        self.refresh_dashboard_data()
        self.refresh_purchase_dropdowns()
    
    def add_to_return_list(self):
        """Add item to return list"""
        selected = self.return_product_var.get()
        if not selected:
            messagebox.showwarning("Select", "Please select a product")
            return
        
        try:
            pid = int(selected.split(":")[0])
            name = selected.split(":", 1)[1].strip()
            supplier = self.return_supplier_entry.get().strip()
            qty = int(self.return_qty_entry.get())
            reason = self.return_reason_entry.get().strip()
            
            if not supplier:
                messagebox.showwarning("Supplier", "Please enter supplier name")
                return
            if qty <= 0:
                messagebox.showwarning("Quantity", "Quantity must be positive")
                return
            if not reason:
                messagebox.showwarning("Reason", "Please enter reason for return")
                return
            
            # Check stock
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT stock FROM products WHERE id=?", (pid,))
            stock = c.fetchone()[0]
            conn.close()
            
            if qty > stock:
                messagebox.showerror("Error", f"Not enough stock! Available: {stock}")
                return
            
            # Add to return list
            self.return_listbox.insert("end", f"{name} x{qty} (Reason: {reason}, Supplier: {supplier})")
            log(f"Added to return: {name} x{qty} from {supplier} (Reason: {reason})", "RETURN")
            
            # Clear entries
            self.return_qty_entry.delete(0, "end")
            self.return_reason_entry.delete(0, "end")
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid number for quantity")
    
    def remove_from_return_list(self):
        """Remove item from return list"""
        selected = self.return_listbox.curselection()
        if not selected:
            messagebox.showwarning("Select", "Please select an item to remove")
            return
        self.return_listbox.delete(selected[0])
        log("Removed from return list", "RETURN")
    
    def complete_return(self):
        """Complete purchase return and update stock"""
        items = []
        for i in range(self.return_listbox.size()):
            item = self.return_listbox.get(i)
            # Parse: "name xqty (Reason: reason, Supplier: supplier)"
            parts = item.split(" x")
            name = parts[0]
            qty_part = parts[1].split(" (Reason: ")[0]
            qty = int(qty_part)
            reason = item.split("(Reason: ")[1].split(", Supplier: ")[0]
            supplier = item.split(", Supplier: ")[1].rstrip(")")
            items.append((name, qty, reason, supplier))
        
        if not items:
            messagebox.showwarning("Empty", "Return list is empty")
            return
        
        # Get product IDs and update stock
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        total_refund = 0
        for name, qty, reason, supplier in items:
            c.execute("SELECT id, price FROM products WHERE name=?", (name,))
            row = c.fetchone()
            if not row:
                messagebox.showerror("Error", f"Product '{name}' not found in database")
                conn.close()
                return
            pid, price = row
            
            # Update stock (decrease)
            c.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid))
            
            # Calculate refund (using current price)
            total_refund += qty * price
        
        # Create return record
        date = datetime.date.today().isoformat()
        time_now = datetime.datetime.now().strftime("%H:%M:%S")
        c.execute("INSERT INTO purchase_returns (supplier, date, time, total, reason) VALUES (?, ?, ?, ?, ?)",
                  (supplier, date, time_now, total_refund, reason))
        return_id = c.lastrowid
        
        # Insert return items
        for name, qty, reason, supplier in items:
            c.execute("SELECT id FROM products WHERE name=?", (name,))
            pid = c.fetchone()[0]
            c.execute("INSERT INTO return_items (return_id, product_id, quantity, cost_price) VALUES (?, ?, ?, ?)",
                      (return_id, pid, qty, price))
        
        conn.commit()
        conn.close()
        
        log(f"Return completed: #{return_id} for ${total_refund:.2f}", "RETURN")
        messagebox.showinfo("Return Complete", f"✅ Return #{return_id} completed!\nTotal Refund: ${total_refund:.2f}\nStock updated successfully.")
        
        # Clear list
        self.return_listbox.delete(0, "end")
        self.return_supplier_entry.delete(0, "end")
        self.refresh_products()
        self.refresh_dashboard_data()
        self.refresh_purchase_dropdowns()
    
    # ====== SALES RETURN TAB ======
    def build_sales_return_tab(self):
        """Build sales return tab for customer returns"""
        main_frame = tk.Frame(self.sales_return_tab, bg=self.colors["bg"])
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Top section: Select order to return
        top_frame = tk.Frame(main_frame, bg=self.colors["card"], padx=10, pady=10, relief="raised", bd=1)
        top_frame.pack(fill="x", pady=5)
        
        tk.Label(top_frame, text="🔄 Customer Sale Return", font=("Arial", 14, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w")
        
        # Order selection
        order_select_frame = tk.Frame(top_frame, bg=self.colors["card"])
        order_select_frame.pack(fill="x", pady=5)
        
        tk.Label(order_select_frame, text="Select Order to Return:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(side="left", padx=5)
        
        self.return_order_var = tk.StringVar()
        self.return_order_dropdown = ttk.Combobox(order_select_frame, textvariable=self.return_order_var, 
                                                  state="readonly", width=40)
        self.return_order_dropdown.pack(side="left", padx=5)
        self.return_order_dropdown.bind("<<ComboboxSelected>>", self.on_return_order_select)
        
        tk.Button(order_select_frame, text="🔄 Load Order", font=("Arial", 10), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.load_return_order, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Return details
        return_details_frame = tk.Frame(main_frame, bg=self.colors["card"], padx=10, pady=10, relief="raised", bd=1)
        return_details_frame.pack(fill="both", expand=True, pady=5)
        
        # Order info
        info_frame = tk.Frame(return_details_frame, bg=self.colors["card"])
        info_frame.pack(fill="x", pady=5)
        
        self.return_order_info = tk.Label(info_frame, text="Select an order above to load details", 
                                          font=("Arial", 10), bg=self.colors["card"], fg="#a0a0a0")
        self.return_order_info.pack(anchor="w")
        
        # Return items list
        tk.Label(return_details_frame, text="Items to Return (Select and click 'Return Selected')", 
                 font=("Arial", 10, "bold"), bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", pady=(10, 5))
        
        # Treeview for return items
        tree_frame = tk.Frame(return_details_frame, bg=self.colors["bg"])
        tree_frame.pack(fill="both", expand=True, pady=5)
        
        columns = ("ID", "Product", "Qty Purchased", "Price", "Return Qty")
        self.return_items_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=8)
        for col in columns:
            self.return_items_tree.heading(col, text=col)
            self.return_items_tree.column(col, width=120)
        self.return_items_tree.pack(fill="both", expand=True)
        
        # Return controls
        return_controls = tk.Frame(return_details_frame, bg=self.colors["card"])
        return_controls.pack(fill="x", pady=5)
        
        tk.Label(return_controls, text="Return Quantity:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(side="left", padx=5)
        self.return_qty_spinbox = tk.Spinbox(return_controls, from_=1, to=100, width=10, 
                                              font=("Arial", 10), bg="#2d2d44", fg="white")
        self.return_qty_spinbox.pack(side="left", padx=5)
        
        tk.Label(return_controls, text="Reason:", font=("Arial", 10), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(side="left", padx=5)
        self.return_reason_entry_sale = tk.Entry(return_controls, font=("Arial", 10), 
                                                  bg="#2d2d44", fg="white", width=20)
        self.return_reason_entry_sale.pack(side="left", padx=5)
        
        tk.Button(return_controls, text="➕ Mark Return", font=("Arial", 10), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.mark_return_item, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(return_controls, text="✅ Complete Return", font=("Arial", 11, "bold"), 
                  bg=self.colors["success"], fg="white", 
                  command=self.complete_sales_return, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Return list display
        self.return_items_list = tk.Listbox(return_details_frame, font=("Arial", 9), bg="#2d2d44", fg="white", height=5)
        self.return_items_list.pack(fill="x", pady=5)
        
        # Refresh order dropdown
        self.refresh_return_order_dropdown()
    
    def refresh_return_order_dropdown(self):
        """Refresh the order dropdown for sales returns"""
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, customer, date, total FROM orders WHERE status='Completed' ORDER BY id DESC")
        orders = c.fetchall()
        conn.close()
        
        order_list = [f"#{o[0]} - {o[1]} - {o[2]} - ${o[3]:.2f}" for o in orders]
        self.return_order_dropdown['values'] = order_list
        self.return_order_dropdown.set("")
        self.return_order_items = {}
        self.return_selected_items = []
        self.return_items_list.delete(0, "end")
        for row in self.return_items_tree.get_children():
            self.return_items_tree.delete(row)
        self.return_order_info.config(text="Select an order above to load details")
    
    def on_return_order_select(self, event):
        """When an order is selected for return"""
        pass  # Will load on button click
    
    def load_return_order(self):
        """Load selected order for return"""
        selected = self.return_order_var.get()
        if not selected:
            messagebox.showwarning("Select", "Please select an order")
            return
        
        try:
            order_id = int(selected.split("#")[1].split(" ")[0])
            
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            
            # Get order details
            c.execute("SELECT customer, date, time, total FROM orders WHERE id=?", (order_id,))
            order = c.fetchone()
            if not order:
                messagebox.showerror("Error", "Order not found")
                conn.close()
                return
            
            customer, date, time, total = order
            
            # Get order items
            c.execute("""SELECT oi.product_id, p.name, oi.quantity, oi.price_at_time 
                         FROM order_items oi 
                         JOIN products p ON oi.product_id = p.id 
                         WHERE oi.order_id=?""", (order_id,))
            items = c.fetchall()
            conn.close()
            
            # Display order info
            self.return_order_info.config(
                text=f"Order #{order_id} | Customer: {customer} | Date: {date} {time} | Total: ${total:.2f}"
            )
            
            # Store items for return
            self.return_order_items = {}
            self.return_selected_items = []
            self.return_items_list.delete(0, "end")
            
            # Clear treeview
            for row in self.return_items_tree.get_children():
                self.return_items_tree.delete(row)
            
            # Populate treeview
            for pid, name, qty, price in items:
                self.return_items_tree.insert("", "end", values=(pid, name, qty, f"${price:.2f}", 0))
                self.return_order_items[pid] = {"name": name, "qty": qty, "price": price}
            
            log(f"Loaded order #{order_id} for return", "RETURN")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load order: {str(e)}")
            log(f"Error loading order: {str(e)}", "ERROR")
    
    def mark_return_item(self):
        """Mark selected item for return"""
        selected = self.return_items_tree.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select an item to return")
            return
        
        values = self.return_items_tree.item(selected[0])['values']
        pid = values[0]
        name = values[1]
        qty_purchased = values[2]
        price = float(values[3].replace("$", ""))
        
        # Get return quantity
        return_qty = int(self.return_qty_spinbox.get())
        if return_qty <= 0 or return_qty > qty_purchased:
            messagebox.showerror("Error", f"Return quantity must be between 1 and {qty_purchased}")
            return
        
        # Check if already marked
        for item in self.return_selected_items:
            if item[0] == pid:
                messagebox.showwarning("Already Marked", f"Product '{name}' is already marked for return")
                return
        
        reason = self.return_reason_entry_sale.get().strip()
        if not reason:
            messagebox.showwarning("Reason", "Please enter reason for return")
            return
        
        # Add to return list
        self.return_selected_items.append((pid, name, return_qty, price, reason))
        self.return_items_list.insert("end", f"{name} x{return_qty} (${price*return_qty:.2f}) - {reason}")
        
        # Update treeview
        self.return_items_tree.item(selected[0], values=(pid, name, qty_purchased, f"${price:.2f}", return_qty))
        
        log(f"Marked return: {name} x{return_qty}", "RETURN")
        self.return_qty_spinbox.delete(0, "end")
        self.return_qty_spinbox.insert(0, "1")
        self.return_reason_entry_sale.delete(0, "end")
    
    def complete_sales_return(self):
        """Complete the sales return and update stock"""
        if not self.return_selected_items:
            messagebox.showwarning("No Items", "Please mark items for return first")
            return
        
        if not messagebox.askyesno("Confirm Return", "Are you sure you want to complete this return?"):
            return
        
        selected = self.return_order_var.get()
        if not selected:
            messagebox.showerror("Error", "Order not selected")
            return
        
        order_id = int(selected.split("#")[1].split(" ")[0])
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        try:
            # Get customer name
            c.execute("SELECT customer FROM orders WHERE id=?", (order_id,))
            customer = c.fetchone()[0]
            
            # Calculate total refund
            total_refund = sum(qty * price for _, _, qty, price, _ in self.return_selected_items)
            
            # Create sales return record
            date = datetime.date.today().isoformat()
            time_now = datetime.datetime.now().strftime("%H:%M:%S")
            c.execute("""INSERT INTO sales_returns (order_id, customer, date, time, total_refund, reason, status) 
                         VALUES (?, ?, ?, ?, ?, ?, ?)""",
                      (order_id, customer, date, time_now, total_refund, "Customer return", "Completed"))
            return_id = c.lastrowid
            
            # Insert return items and update stock
            for pid, name, qty, price, reason in self.return_selected_items:
                c.execute("""INSERT INTO sales_return_items (return_id, product_id, quantity, refund_amount) 
                             VALUES (?, ?, ?, ?)""", (return_id, pid, qty, price * qty))
                # Restore stock
                c.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, pid))
            
            # Update daily sales (reduce)
            c.execute("SELECT total_sales FROM daily_sales WHERE date=?", (date,))
            row = c.fetchone()
            if row:
                new_total = row[0] - total_refund
                c.execute("UPDATE daily_sales SET total_sales=? WHERE date=?", (new_total, date))
            
            conn.commit()
            conn.close()
            
            log(f"Sales return completed: #{return_id} for order #{order_id} (Refund: ${total_refund:.2f})", "RETURN")
            messagebox.showinfo("Return Complete", f"✅ Return #{return_id} completed!\nRefund Amount: ${total_refund:.2f}\nStock restored.")
            
            # Clear lists
            self.return_selected_items = []
            self.return_items_list.delete(0, "end")
            for row in self.return_items_tree.get_children():
                self.return_items_tree.delete(row)
            self.return_order_info.config(text="Return completed. Select another order or refresh.")
            self.refresh_return_order_dropdown()
            self.refresh_dashboard_data()
            
        except Exception as e:
            if conn:
                conn.rollback()
                conn.close()
            messagebox.showerror("Error", f"Failed to complete return: {str(e)}")
            log(f"Return error: {str(e)}", "ERROR")
    
    # ====== REPORTS TAB ======
    def build_report_tab(self):
        # Reports frame
        report_frame = tk.Frame(self.report_tab, bg=self.colors["card"], padx=20, pady=20)
        report_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        tk.Label(report_frame, text="📈 Sales Reports", font=("Arial", 18, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(pady=10)
        
        # Report buttons
        btn_frame = tk.Frame(report_frame, bg=self.colors["card"])
        btn_frame.pack(pady=10)
        
        tk.Button(btn_frame, text="📊 Today's Report", font=("Arial", 11), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.generate_today_report, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="📅 Weekly Report", font=("Arial", 11), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.generate_weekly_report, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="📆 Monthly Report", font=("Arial", 11), 
                  bg=self.colors["success"], fg="white", 
                  command=self.generate_monthly_report, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="📦 Purchase Report", font=("Arial", 11), 
                  bg="#2d2d44", fg="white", 
                  command=self.generate_purchase_report, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🔄 Return Report", font=("Arial", 11), 
                  bg=self.colors["warning"], fg="white", 
                  command=self.generate_return_report, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🖨️ Print Report", font=("Arial", 11), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.print_current_report, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        # Report display
        self.report_text = tk.Text(report_frame, font=("Consolas", 10), bg="#2d2d44", fg="#00ff00", 
                                   height=20, width=80, relief="sunken", bd=2)
        self.report_text.pack(fill="both", expand=True, pady=10)
        
        # Add scrollbar to report text
        scrollbar = tk.Scrollbar(report_frame, command=self.report_text.yview)
        scrollbar.pack(side="right", fill="y")
        self.report_text.config(yscrollcommand=scrollbar.set)
        
        self.current_report_content = ""
    
    def generate_today_report(self):
        self.report_text.delete(1.0, "end")
        today = datetime.date.today().isoformat()
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        # Today's sales
        c.execute("SELECT total_sales, order_count FROM daily_sales WHERE date=?", (today,))
        row = c.fetchone()
        if row:
            daily_total = row[0]
            order_count = row[1]
        else:
            daily_total = 0.0
            order_count = 0
        
        # Today's orders
        c.execute("SELECT id, customer, time, total FROM orders WHERE date=? ORDER BY time DESC", (today,))
        orders = c.fetchall()
        
        # Top product today
        c.execute('''SELECT p.name, SUM(oi.quantity) as q 
                     FROM order_items oi 
                     JOIN products p ON oi.product_id = p.id 
                     JOIN orders o ON oi.order_id = o.id 
                     WHERE o.date=? 
                     GROUP BY p.id ORDER BY q DESC LIMIT 1''', (today,))
        top = c.fetchone()
        top_product = f"{top[0]} ({top[1]} units)" if top else "No orders today"
        
        conn.close()
        
        report = f"""
{'='*60}
📊 DAILY SALES REPORT - {today}
{'='*60}

💰 Total Sales: ${daily_total:.2f}
📦 Total Orders: {order_count}
🏆 Top Product: {top_product}

{'='*60}
📋 ORDER DETAILS
{'='*60}

"""
        if orders:
            for order in orders:
                report += f"  Order #{order[0]} | {order[1]} | {order[2]} | ${order[3]:.2f}\n"
        else:
            report += "  No orders today\n"
        
        report += f"\n{'='*60}\n"
        report += f"Developed by: {self.dev_name} | 📞 {self.dev_phone}\n"
        
        self.report_text.insert("end", report)
        self.current_report_content = report
        log("Today's report generated", "REPORT")
    
    def generate_weekly_report(self):
        self.report_text.delete(1.0, "end")
        
        # Get last 7 days
        end_date = datetime.date.today()
        start_date = end_date - datetime.timedelta(days=7)
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        c.execute('''SELECT date, total_sales, order_count FROM daily_sales 
                     WHERE date >= ? AND date <= ? ORDER BY date DESC''', 
                  (start_date.isoformat(), end_date.isoformat()))
        days = c.fetchall()
        
        # Total for week
        c.execute('''SELECT SUM(total_sales), SUM(order_count) FROM daily_sales 
                     WHERE date >= ? AND date <= ?''', 
                  (start_date.isoformat(), end_date.isoformat()))
        totals = c.fetchone()
        
        conn.close()
        
        total_sales = totals[0] if totals[0] else 0.0
        total_orders = totals[1] if totals[1] else 0
        
        report = f"""
{'='*60}
📅 WEEKLY SALES REPORT
{start_date} to {end_date}
{'='*60}

💰 Total Weekly Sales: ${total_sales:.2f}
📦 Total Orders: {total_orders}

{'='*60}
📊 DAILY BREAKDOWN
{'='*60}

"""
        if days:
            for day in days:
                report += f"  {day[0]} | Sales: ${day[1]:.2f} | Orders: {day[2]}\n"
        else:
            report += "  No sales data for this week\n"
        
        report += f"\n{'='*60}\n"
        report += f"Developed by: {self.dev_name} | 📞 {self.dev_phone}\n"
        
        self.report_text.insert("end", report)
        self.current_report_content = report
        log("Weekly report generated", "REPORT")
    
    def generate_monthly_report(self):
        self.report_text.delete(1.0, "end")
        
        # Get current month
        today = datetime.date.today()
        start_date = today.replace(day=1)
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        c.execute('''SELECT date, total_sales, order_count FROM daily_sales 
                     WHERE date >= ? AND date <= ? ORDER BY date DESC''', 
                  (start_date.isoformat(), today.isoformat()))
        days = c.fetchall()
        
        # Total for month
        c.execute('''SELECT SUM(total_sales), SUM(order_count) FROM daily_sales 
                     WHERE date >= ? AND date <= ?''', 
                  (start_date.isoformat(), today.isoformat()))
        totals = c.fetchone()
        
        # Top product of month
        c.execute('''SELECT p.name, SUM(oi.quantity) as q 
                     FROM order_items oi 
                     JOIN products p ON oi.product_id = p.id 
                     JOIN orders o ON oi.order_id = o.id 
                     WHERE o.date >= ? AND o.date <= ? 
                     GROUP BY p.id ORDER BY q DESC LIMIT 1''', 
                  (start_date.isoformat(), today.isoformat()))
        top = c.fetchone()
        top_product = f"{top[0]} ({top[1]} units)" if top else "No orders this month"
        
        conn.close()
        
        month_name = today.strftime("%B %Y")
        total_sales = totals[0] if totals[0] else 0.0
        total_orders = totals[1] if totals[1] else 0
        
        report = f"""
{'='*60}
📆 MONTHLY SALES REPORT - {month_name}
{'='*60}

💰 Total Monthly Sales: ${total_sales:.2f}
📦 Total Orders: {total_orders}
🏆 Top Product: {top_product}

{'='*60}
📊 DAILY BREAKDOWN
{'='*60}

"""
        if days:
            for day in days:
                report += f"  {day[0]} | Sales: ${day[1]:.2f} | Orders: {day[2]}\n"
        else:
            report += "  No sales data for this month\n"
        
        report += f"\n{'='*60}\n"
        report += f"Developed by: {self.dev_name} | 📞 {self.dev_phone}\n"
        
        self.report_text.insert("end", report)
        self.current_report_content = report
        log("Monthly report generated", "REPORT")
    
    def generate_purchase_report(self):
        self.report_text.delete(1.0, "end")
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        # Purchase orders
        c.execute("SELECT id, supplier, date, time, total FROM purchase_orders ORDER BY date DESC LIMIT 20")
        purchases = c.fetchall()
        
        # Purchase returns
        c.execute("SELECT id, supplier, date, time, total, reason FROM purchase_returns ORDER BY date DESC LIMIT 20")
        returns = c.fetchall()
        
        conn.close()
        
        report = f"""
{'='*60}
📦 PURCHASE REPORT
{'='*60}

📥 RECENT PURCHASES
{'='*60}

"""
        if purchases:
            for p in purchases:
                report += f"  #{p[0]} | {p[1]} | {p[2]} {p[3]} | ${p[4]:.2f}\n"
        else:
            report += "  No purchase orders\n"
        
        report += f"""
{'='*60}
🔄 RECENT RETURNS (To Supplier)
{'='*60}

"""
        if returns:
            for r in returns:
                report += f"  #{r[0]} | {r[1]} | {r[2]} {r[3]} | ${r[4]:.2f} | {r[5]}\n"
        else:
            report += "  No returns\n"
        
        report += f"\n{'='*60}\n"
        report += f"Developed by: {self.dev_name} | 📞 {self.dev_phone}\n"
        
        self.report_text.insert("end", report)
        self.current_report_content = report
        log("Purchase report generated", "REPORT")
    
    def generate_return_report(self):
        self.report_text.delete(1.0, "end")
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        
        # Sales returns
        c.execute("""SELECT id, order_id, customer, date, time, total_refund, reason 
                     FROM sales_returns ORDER BY date DESC LIMIT 20""")
        returns = c.fetchall()
        
        conn.close()
        
        report = f"""
{'='*60}
🔄 SALES RETURN REPORT
{'='*60}

{'='*60}
CUSTOMER RETURNS
{'='*60}

"""
        if returns:
            for r in returns:
                report += f"  Return #{r[0]} | Order #{r[1]} | {r[2]} | {r[3]} {r[4]} | Refund: ${r[5]:.2f} | {r[6]}\n"
        else:
            report += "  No sales returns\n"
        
        report += f"\n{'='*60}\n"
        report += f"Developed by: {self.dev_name} | 📞 {self.dev_phone}\n"
        
        self.report_text.insert("end", report)
        self.current_report_content = report
        log("Return report generated", "REPORT")
    
    def print_current_report(self):
        """Print the current report displayed"""
        if not self.current_report_content:
            messagebox.showinfo("No Report", "Please generate a report first")
            return
        
        self.print_bill_content(self.current_report_content)
        messagebox.showinfo("Print", "Report sent to printer!")
    
    # ====== BACKUP TAB ======
    def build_backup_tab(self):
        backup_frame = tk.Frame(self.backup_tab, bg=self.colors["card"], padx=20, pady=20)
        backup_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        tk.Label(backup_frame, text="💾 Database Backup", font=("Arial", 18, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(pady=10)
        
        tk.Label(backup_frame, text="Create a backup of your entire database", 
                 font=("Arial", 12), bg=self.colors["card"], fg="#a0a0a0").pack(pady=5)
        
        # Backup list
        tk.Label(backup_frame, text="Available Backups:", font=("Arial", 11, "bold"), 
                 bg=self.colors["card"], fg=self.colors["fg"]).pack(anchor="w", pady=(20, 5))
        
        self.backup_listbox = tk.Listbox(backup_frame, font=("Consolas", 10), bg="#2d2d44", fg="white", height=10)
        self.backup_listbox.pack(fill="both", expand=True, pady=5)
        
        # Buttons
        btn_frame = tk.Frame(backup_frame, bg=self.colors["card"])
        btn_frame.pack(pady=10)
        
        tk.Button(btn_frame, text="📀 Create Backup", font=("Arial", 11), 
                  bg=self.colors["success"], fg="white", 
                  command=self.create_backup, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🗑️ Delete Backup", font=("Arial", 11), 
                  bg=self.colors["accent"], fg="white", 
                  command=self.delete_backup, relief="flat", cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_frame, text="🔄 Refresh List", font=("Arial", 11), 
                  bg="#2d2d44", fg="white", 
                  command=self.refresh_backup_list, relief="flat", cursor="hand2").pack(side="left", padx=5)
        
        self.refresh_backup_list()
    
    def refresh_backup_list(self):
        self.backup_listbox.delete(0, "end")
        try:
            files = [f for f in os.listdir(".") if f.startswith("backup_") and f.endswith(".db")]
            files.sort(reverse=True)
            for f in files:
                size = os.path.getsize(f) / 1024  # KB
                mod_time = datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%Y-%m-%d %H:%M:%S")
                self.backup_listbox.insert("end", f"{f} ({size:.1f} KB) - {mod_time}")
        except:
            pass
    
    def create_backup(self):
        backup_name = f"backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        try:
            shutil.copyfile(DB_NAME, backup_name)
            log(f"Backup created: {backup_name}", "BACKUP")
            messagebox.showinfo("Backup Created", f"✅ Backup '{backup_name}' created successfully!")
            self.refresh_backup_list()
        except Exception as e:
            messagebox.showerror("Backup Error", f"❌ Error creating backup: {str(e)}")
    
    def delete_backup(self):
        selected = self.backup_listbox.curselection()
        if not selected:
            messagebox.showwarning("Select", "Please select a backup to delete")
            return
        
        backup_info = self.backup_listbox.get(selected[0])
        backup_name = backup_info.split(" ")[0]
        
        if messagebox.askyesno("Delete Backup", f"Are you sure you want to delete '{backup_name}'?"):
            try:
                os.remove(backup_name)
                log(f"Backup deleted: {backup_name}", "BACKUP")
                messagebox.showinfo("Deleted", f"✅ Backup '{backup_name}' deleted!")
                self.refresh_backup_list()
            except Exception as e:
                messagebox.showerror("Delete Error", f"❌ Error deleting backup: {str(e)}")

# ====== MAIN ENTRY POINT ======
if __name__ == "__main__":
    print("=" * 60)
    print("🚀 Starting Pace Baker Pro v6.0 (Complete Edition)")
    print("=" * 60)
    log("Application starting...", "SYSTEM")
    
    root = tk.Tk()
    app = PaceBakerPro(root)
    
    try:
        root.mainloop()
    except KeyboardInterrupt:
        log("Application terminated by user", "SYSTEM")
    except Exception as e:
        log(f"Application error: {str(e)}", "ERROR")
    finally:
        log("Application shutdown complete", "SYSTEM")
        print("=" * 60)
        print("👋 Pace Baker Pro closed")
        print("=" * 60)