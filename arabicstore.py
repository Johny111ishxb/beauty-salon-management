import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QTabWidget, 
                           QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
                           QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
                           QMessageBox, QDateEdit, QStackedWidget, QFrame, QGridLayout)
from PyQt5.QtCore import Qt, QDate, QDateTime
from PyQt5.QtGui import QPalette, QColor, QFont
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog, QPrintPreviewDialog
from datetime import datetime, timedelta
import sqlite3
import os
import shutil  # Add this for copying files
import requests  # Add this at the top of arabicstore.py
from PyQt5.QtWidgets import QFileDialog  # Add this to existing PyQt5 imports
import sqlite3
from dotenv import load_dotenv
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton,
    QHBoxLayout, QSpacerItem, QSizePolicy, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, 
    QPushButton, QLabel, QLineEdit, QTextEdit,
    QMessageBox
)

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

# Get paths from environment variables
BEAUTTIO_DB_PATH = os.getenv('BEAUTTIO_DB_PATH')
EXPERT_PAYMENTS_DB_PATH = os.getenv('EXPERT_PAYMENTS_DB_PATH')
DESKTOP_IMAGES_PATH = os.getenv('DESKTOP_IMAGES_PATH')
WEB_IMAGES_PATH = os.getenv('WEB_IMAGES_PATH')

print(f"BEAUTTIO_DB_PATH: {BEAUTTIO_DB_PATH}")
print(f"EXPERT_PAYMENTS_DB_PATH: {EXPERT_PAYMENTS_DB_PATH}")
print(f"DESKTOP_IMAGES_PATH: {DESKTOP_IMAGES_PATH}")
print(f"WEB_IMAGES_PATH: {WEB_IMAGES_PATH}")

# Validate environment variables
if not BEAUTTIO_DB_PATH or not EXPERT_PAYMENTS_DB_PATH:
    raise ValueError("Database paths not set in environment variables. Please check .env file.")

def normalize_arabic(text):
    """Normalize Arabic text for consistent searching."""
    if not text:
        return text
    # Dictionary to map variant Arabic characters to a standard form
    arabic_normalization = {
        'أ': 'ا', 'إ': 'ا', 'آ': 'ا',  # Normalize Alef variants
        'ة': 'ه',                      # Normalize Taa Marbuta to Haa
        'ى': 'ي',                      # Normalize Yeh variants
        'ؤ': 'ء', 'ئ': 'ء'            # Normalize Hamza variants
    }
    normalized_text = text
    for char, replacement in arabic_normalization.items():
        normalized_text = normalized_text.replace(char, replacement)
    # Remove diacritics (e.g., َ, ُ, ِ)
    normalized_text = ''.join(c for c in normalized_text if not (0x610 <= ord(c) <= 0x61A))
    return normalized_text.strip()

def init_databases():
    """Initialize databases and create required tables"""
    try:
        os.makedirs(os.path.dirname(BEAUTTIO_DB_PATH), exist_ok=True)
        conn = sqlite3.connect(BEAUTTIO_DB_PATH)
        cursor = conn.cursor()
        
        # First, check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Bookingfile'")
        table_exists = cursor.fetchone()
        
        if not table_exists:
            # Create fresh table with all columns
            cursor.execute('''
                CREATE TABLE Bookingfile (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expert_name TEXT,
                    reservation_date DATE,
                    time_slot TEXT,
                    client_name TEXT,
                    client_phone TEXT DEFAULT '',
                    status TEXT
                )
            ''')
            print("Created Bookingfile table with client_phone column")
        else:
            # Table exists, check for column
            cursor.execute("PRAGMA table_info(Bookingfile)")
            columns = [column[1] for column in cursor.fetchall()]
            if 'client_phone' not in columns:
                print("Adding client_phone column to existing Bookingfile table")
                try:
                    cursor.execute('ALTER TABLE Bookingfile ADD COLUMN client_phone TEXT DEFAULT ""')
                    print("Successfully added client_phone column")
                except sqlite3.Error as e:
                    print(f"Error adding column: {e}")
                    # If ALTER fails, recreate table
                    print("Recreating Bookingfile table...")
                    cursor.execute('''
                        CREATE TABLE Bookingfile_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            expert_name TEXT,
                            reservation_date DATE,
                            time_slot TEXT,
                            client_name TEXT,
                            client_phone TEXT DEFAULT '',
                            status TEXT
                        )
                    ''')
                    # Copy data from old table
                    cursor.execute('''
                        INSERT INTO Bookingfile_new 
                        (id, expert_name, reservation_date, time_slot, client_name, status)
                        SELECT id, expert_name, reservation_date, time_slot, client_name, status 
                        FROM Bookingfile
                    ''')
                    # Replace old table
                    cursor.execute('DROP TABLE Bookingfile')
                    cursor.execute('ALTER TABLE Bookingfile_new RENAME TO Bookingfile')
                    print("Successfully recreated Bookingfile table with client_phone column")
        
        # Verify the column exists
        cursor.execute("PRAGMA table_info(Bookingfile)")
        columns = [column[1] for column in cursor.fetchall()]
        print("Current Bookingfile columns:", columns)
        
        # Rest of your initialization code...
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error initializing database: {str(e)}")
        raise
def upgrade_databases():
    """Upgrade existing databases if needed"""
    try:
        if os.path.exists('expert_payments.db') and not os.path.exists('beauttio.db'):
            conn_beauttio = sqlite3.connect('beauttio.db', detect_types=sqlite3.PARSE_DECLTYPES)
            conn_beauttio.text_factory = str
            cursor_beauttio = conn_beauttio.cursor()
            
            cursor_beauttio.execute('''
                CREATE TABLE IF NOT EXISTS Expertinfo (
                    code CHAR(3) PRIMARY KEY,
                    name TEXT,
                    phone TEXT,
                    notes TEXT,
                    image_filename TEXT,
                    title TEXT,
                    description TEXT,
                    instagram_link TEXT,
                    facebook_link TEXT,
                    other_link TEXT
                )
            ''')
            
            cursor_beauttio.execute('''
                CREATE TABLE IF NOT EXISTS Jobs (
                    code CHAR(3) PRIMARY KEY,
                    name TEXT
                )
            ''')
            
            cursor_beauttio.execute('''
                CREATE TABLE IF NOT EXISTS Bookingfile (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expert_name TEXT,
                    reservation_date DATE,
                    time_slot TEXT,
                    client_name TEXT,
                    client_phone TEXT DEFAULT '',
                    status TEXT
                )
            ''')
            
            # Check and add client_phone column if missing
            cursor_beauttio.execute("PRAGMA table_info(Bookingfile)")
            columns = [col[1] for col in cursor_beauttio.fetchall()]
            if 'client_phone' not in columns:
                print("Adding client_phone column to Bookingfile table during migration")
                cursor_beauttio.execute('ALTER TABLE Bookingfile ADD COLUMN client_phone TEXT DEFAULT ""')
            
            conn_old = sqlite3.connect('expert_payments.db', detect_types=sqlite3.PARSE_DECLTYPES)
            conn_old.text_factory = str
            cursor_old = conn_old.cursor()
            
            try:
                cursor_old.execute('SELECT * FROM Experts')
                experts = cursor_old.fetchall()
                for expert in experts:
                    cursor_beauttio.execute('''
                        INSERT INTO Expertinfo VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', expert)
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor_old.execute('SELECT * FROM Jobs')
                jobs = cursor_old.fetchall()
                for job in jobs:
                    cursor_beauttio.execute('INSERT INTO Jobs VALUES (?, ?)', job)
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor_old.execute('SELECT id, expert_name, reservation_date, time_slot, client_name, status FROM Reservations')
                reservations = cursor_old.fetchall()
                for reservation in reservations:
                    cursor_beauttio.execute('''
                        INSERT INTO Bookingfile (id, expert_name, reservation_date, time_slot, client_name, status, client_phone)
                        VALUES (?, ?, ?, ?, ?, ?, '')
                    ''', reservation)
            except sqlite3.OperationalError:
                pass
            
            conn_beauttio.commit()
            conn_beauttio.close()
            conn_old.close()
            
            print("Database migration completed successfully")
            
    except Exception as e:
        print(f"Error upgrading databases: {e}")

class ReservationsTab(QWidget):
    def __init__(self, stacked_widget=None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    @staticmethod
    def normalize_date_format(date_str):
        """Convert Arabic numerals to Latin numerals in date string."""
        arabic_to_latin = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
        return date_str.translate(arabic_to_latin)

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Back button
        if self.stacked_widget:
            back_button = QPushButton("عودة الى القائمة")
            back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
            layout.addWidget(back_button)
        
        # Title with date
        title_layout = QHBoxLayout()
        title_label = QLabel("جدول الحجوزات اليومية")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.date_label = QLabel(datetime.now().strftime("%A, %d-%m-%Y"))
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.date_label)
        layout.addLayout(title_layout)
        
        # Date selector for reservations
        date_selector_layout = QHBoxLayout()
        date_selector_layout.addWidget(QLabel("التاريخ:"))
        self.reservation_date = QDateEdit()
        self.reservation_date.setCalendarPopup(True)
        self.reservation_date.setDate(QDate.currentDate())
        date_selector_layout.addWidget(self.reservation_date)
        
        view_button = QPushButton("عرض الحجوزات")
        view_button.clicked.connect(self.display_reservations)
        date_selector_layout.addWidget(view_button)
        
        print_button = QPushButton("طباعة")
        print_button.clicked.connect(self.print_reservations)
        date_selector_layout.addWidget(print_button)
        
        layout.addLayout(date_selector_layout)
        
        # Grid for displaying reservations
        self.reservations_container = QWidget()
        self.reservations_layout = QGridLayout(self.reservations_container)
        
        # Header row - time slots
        self.time_slots = ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00"]
        
        for col, time_slot in enumerate(self.time_slots):
            label = QLabel(time_slot, alignment=Qt.AlignCenter)
            label.setStyleSheet("font-weight: bold; font-size: 12pt; padding: 5px;")
            self.reservations_layout.addWidget(label, 0, col+1)
        
        # Add expert names (will be populated later)
        self.expert_labels = []
        self.expert_codes = []
        self.reservation_cells = {}
        
        layout.addWidget(self.reservations_container)
        
        # Connect signals
        self.reservation_date.dateChanged.connect(self.display_reservations)
        
        # Set background color
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#E6E6FA"))
        self.setPalette(palette)
        
        # Display reservations for current date
        self.display_reservations()
    
    def load_experts(self):
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('SELECT code, name FROM Expertinfo')
            experts = cursor.fetchall()
            conn.close()
            print(f"Loaded experts in ReservationsTab: {experts}")
            self.expert_codes = [normalize_arabic(code) for code, _ in experts]
            return [(code, name) for code, name in experts]
        except sqlite3.Error as e:
            print(f"Error loading experts in ReservationsTab: {str(e)}")
            QMessageBox.critical(self, "Database Error", f"Error loading experts: {str(e)}")
            return []
    
    def display_reservations(self):
        # Clear existing widgets
        for i in reversed(range(self.reservations_layout.count())): 
            widget = self.reservations_layout.itemAt(i).widget()
            if widget is not None:
                widget.deleteLater()
        
        self.expert_labels = []
        self.expert_codes = []
        self.reservation_cells = {}
        
        # Add time slot headers
        for col, time_slot in enumerate(self.time_slots):
            label = QLabel(time_slot, alignment=Qt.AlignCenter)
            label.setStyleSheet("font-weight: bold; font-size: 12pt; padding: 5px; border: 1px solid #ccc;")
            self.reservations_layout.addWidget(label, 0, col+1)
        
        experts = self.load_experts()
        
        # Add expert rows
        for row, (code, name) in enumerate(experts, 1):
            expert_label = QLabel(name)
            expert_label.setStyleSheet("font-weight: bold; font-size: 11pt; padding: 5px; border: 1px solid #ccc;")
            self.reservations_layout.addWidget(expert_label, row, 0)
            self.expert_labels.append(expert_label)
            self.expert_codes.append(normalize_arabic(code))
            
            # Create cells for each time slot
            for col, time_slot in enumerate(self.time_slots):
                cell = QLabel("غير محجوز")
                cell.setFrameStyle(QFrame.Panel | QFrame.Sunken)
                cell.setAlignment(Qt.AlignCenter)
                cell.setMinimumHeight(70)  # Increased height for two lines
                cell.setStyleSheet("""
                    background-color: #f8f8f8;
                    padding: 5px;
                    border: 1px solid #ddd;
                    font-size: 10pt;
                """)
                self.reservation_cells[(row, col)] = cell
                self.reservations_layout.addWidget(cell, row, col+1)
        
        # Fetch and display reservations
        selected_date = self.reservation_date.date().toString("yyyy-MM-dd")
        selected_date = self.normalize_date_format(selected_date)
        print(f"Fetching reservations for date: {selected_date}")
        
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT expert_name, time_slot, client_name, 
                       COALESCE(client_phone, '') as client_phone, status 
                FROM Bookingfile 
                WHERE reservation_date = ? AND status = 'booked'
            ''', (selected_date,))
            reservations = cursor.fetchall()
            conn.close()
            
            print(f"Reservations found: {[(r['expert_name'], r['time_slot'], r['client_name'], r['client_phone'], r['status']) for r in reservations]}")
            
            for reservation in reservations:
                expert_code = normalize_arabic(reservation['expert_name'])
                time_slot = reservation['time_slot'].strip()
                
                # Normalize time_slot to ensure HH:MM format
                try:
                    hours, minutes = map(int, time_slot.split(':'))
                    time_slot = f"{hours:02d}:{minutes:02d}"
                except ValueError:
                    print(f"Invalid time_slot format: {time_slot}")
                    continue
                
                client_name = normalize_arabic(reservation['client_name']) if reservation['client_name'] else ""
                client_phone = reservation['client_phone'] if reservation['client_phone'] else ""
                
                try:
                    expert_idx = self.expert_codes.index(expert_code)
                    time_idx = self.time_slots.index(time_slot)
                    cell_key = (expert_idx + 1, time_idx)
                    
                    if cell_key in self.reservation_cells:
                        cell = self.reservation_cells[cell_key]
                        
                        if client_name:
                            # Format the display text
                            display_text = client_name
                            if client_phone:
                                display_text += f"\n{client_phone}"
                            
                            cell.setText(display_text)
                            # Set yellow background for booked slots with black text for readability
                            cell.setStyleSheet("""
                                background-color: #FFD700;
                                padding: 5px;
                                border: 2px solid #FFA500;
                                font-weight: bold;
                                font-size: 10pt;
                                color: #000000;
                            """)
                        else:
                            cell.setText("غير محجوز")
                            cell.setStyleSheet("""
                                background-color: #f8f8f8;
                                padding: 5px;
                                border: 1px solid #ddd;
                                font-size: 10pt;
                            """)
                    else:
                        print(f"Cell not found for expert {expert_code}, time {time_slot}")
                        
                except ValueError as e:
                    print(f"Error: Expert {expert_code} or time {time_slot} not found - {str(e)}")
                    continue
                    
        except sqlite3.Error as e:
            print(f"Database error fetching reservations: {str(e)}")
            QMessageBox.critical(self, "Database Error", f"Error fetching reservations: {str(e)}")
    
    def print_reservations(self):
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPrinter.A4)
        printer.setOrientation(QPrinter.Landscape)
        preview = QPrintPreviewDialog(printer, self)
        preview.paintRequested.connect(self.print_document) 
        preview.exec_()

    def print_document(self, printer):
        from PyQt5.QtGui import QTextDocument, QTextCursor, QTextTable, QTextTableFormat
        
        doc = QTextDocument()
        cursor = QTextCursor(doc)
        
        cursor.insertHtml(f"<h1 style='text-align:center;'>جدول الحجوزات ليوم {self.reservation_date.date().toString('yyyy-MM-dd')}</h1>")
        cursor.insertBlock()
        
        table_format = QTextTableFormat()
        table_format.setBorder(0.5)
        table_format.setBorderStyle(3)
        table_format.setCellPadding(5)
        table_format.setHeaderRowCount(1)
        
        experts = [label.text() for label in self.expert_labels]
        table = cursor.insertTable(len(experts) + 1, len(self.time_slots) + 1, table_format)
        
        # Header row
        cell = table.cellAt(0, 0)
        cellCursor = cell.firstCursorPosition()
        cellCursor.insertHtml("<b>خبراء / مواعيد</b>")
        
        for col, time_slot in enumerate(self.time_slots, 1):
            cell = table.cellAt(0, col)
            cellCursor = cell.firstCursorPosition()
            cellCursor.insertHtml(f"<b>{time_slot}</b>")
        
        # Data rows
        for row, expert in enumerate(experts, 1):
            cell = table.cellAt(row, 0)
            cellCursor = cell.firstCursorPosition()
            cellCursor.insertHtml(f"<b>{expert}</b>")
            
            for col, time_slot in enumerate(self.time_slots):
                cell_key = (row, col)
                cell = table.cellAt(row, col+1)
                cellCursor = cell.firstCursorPosition()
                if cell_key in self.reservation_cells:
                    reservation = self.reservation_cells[cell_key].text()
                    if reservation != "غير محجوز" and "\n" in reservation:
                        name, phone = reservation.split("\n", 1)
                        bgcolor = "#FFD700"  # Yellow for booked slots
                        cellCursor.insertHtml(f"""
                            <div style='background-color: {bgcolor}; text-align: center; padding: 3px;'>
                                <div style='font-weight: bold; margin-bottom: 2px;'>{name}</div>
                                <div style='font-size: 0.9em;'>{phone}</div>
                            </div>
                        """)
                    elif reservation != "غير محجوز":
                        bgcolor = "#FFD700"  # Yellow for booked slots
                        cellCursor.insertHtml(f"<div style='background-color: {bgcolor}; text-align: center; padding: 3px; font-weight: bold;'>{reservation}</div>")
                    else:
                        bgcolor = "#f8f8f8"  # Gray for available slots
                        cellCursor.insertHtml(f"<div style='background-color: {bgcolor}; text-align: center; padding: 3px;'>{reservation}</div>")
                else:
                    cellCursor.insertText("---")
        
        doc.print_(printer)
class MainMenu(QWidget):
    def __init__(self, stacked_widget):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    def init_ui(self):
        print("Initializing MainMenu UI")
        layout = QVBoxLayout(self)
        
        # Header Layout: Company label (left) and date info (right)
        header_layout = QHBoxLayout()
        
        # Company Logo Label (left)
        company_label = QLabel("الكواز")
        company_label.setStyleSheet("font-size: 20pt; color: white;")
        header_layout.addWidget(company_label, alignment=Qt.AlignLeft)
        
        # Stretch to push the date widget to the right
        header_layout.addStretch()
        
        # Date Widget with day and date separated by a fixed space
        date_widget = QWidget()
        date_layout = QHBoxLayout(date_widget)
        date_layout.setContentsMargins(0, 0, 0, 0)
        
        self.day_label = QLabel(datetime.now().strftime("%A"))
        self.date_label = QLabel(datetime.now().strftime("%d-%m-%Y"))
        self.day_label.setStyleSheet("font-size: 12pt; color: white;")
        self.date_label.setStyleSheet("font-size: 12pt; color: white;")
        
        date_layout.addWidget(self.day_label)
        date_layout.addSpacing(20)  # Fixed spacing between day and date
        date_layout.addWidget(self.date_label)
        
        header_layout.addWidget(date_widget, alignment=Qt.AlignRight)
        layout.addLayout(header_layout)
        
        # Heading (Saloon Name) with updated font style
        saloon_label = QLabel("أسم الصالون")
        saloon_label.setStyleSheet("""
            font-size: 60pt;
            color: blue;
            font-family: 'Merhay Srife', sans-serif;
            font-weight: bold;
        """)
        saloon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(saloon_label)
        
        # Main Menu Buttons
        menu_layout = QVBoxLayout()
        buttons = [
            ("استلام من زبونة", lambda: self.stacked_widget.setCurrentIndex(1)),
            ("عرض اعمال الخبيرة", lambda: self.stacked_widget.setCurrentIndex(2)),
            ("دفع الى خبيرة", lambda: self.stacked_widget.setCurrentIndex(3)),
            ("خبيرة جديدة", lambda: self.stacked_widget.setCurrentIndex(4)),
            ("عرض حجوزات اليوم", lambda: self.stacked_widget.setCurrentIndex(5)),
            ("إدارة الخبراء", lambda: self.stacked_widget.setCurrentIndex(6)),  # Button for Manage Experts
        ]
        
        for text, callback in buttons:
            btn = QPushButton(text)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #483D8B;
                    color: white;
                    padding: 10px;
                    font-size: 14pt;
                    border-radius: 5px;
                }
                QPushButton:hover {
                    background-color: #6A5ACD;
                }
            """)
            btn.clicked.connect(callback)
            menu_layout.addWidget(btn)
        
        layout.addLayout(menu_layout)
        
        # Set background color to red
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#FF0000"))
        self.setPalette(palette)
    def __init__(self, stacked_widget):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Header Layout: Company label (left) and date info (right)
        header_layout = QHBoxLayout()
        
        # Company Logo Label (left)
        company_label = QLabel("الكواز")
        company_label.setStyleSheet("font-size: 20pt; color: white;")
        header_layout.addWidget(company_label, alignment=Qt.AlignLeft)
        
        # Stretch to push the date widget to the right
        header_layout.addStretch()
        
        # Date Widget with day and date separated by a fixed space
        date_widget = QWidget()
        date_layout = QHBoxLayout(date_widget)
        date_layout.setContentsMargins(0, 0, 0, 0)
        
        self.day_label = QLabel(datetime.now().strftime("%A"))
        self.date_label = QLabel(datetime.now().strftime("%d-%m-%Y"))
        self.day_label.setStyleSheet("font-size: 12pt; color: white;")
        self.date_label.setStyleSheet("font-size: 12pt; color: white;")
        
        date_layout.addWidget(self.day_label)
        date_layout.addSpacing(20)  # Fixed spacing between day and date
        date_layout.addWidget(self.date_label)
        
        header_layout.addWidget(date_widget, alignment=Qt.AlignRight)
        layout.addLayout(header_layout)
        
        # Heading (Saloon Name) with updated font style
        saloon_label = QLabel("أسم الصالون")
        saloon_label.setStyleSheet("""
            font-size: 60pt;
            color: blue;
            font-family: 'Merhay Srife', sans-serif;
            font-weight: bold;
        """)
        saloon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(saloon_label)
        
        # Main Menu Buttons
        menu_layout = QVBoxLayout()
        buttons = [
            ("استلام من زبونة", lambda: self.stacked_widget.setCurrentIndex(1)),
            ("عرض اعمال الخبيرة", lambda: self.stacked_widget.setCurrentIndex(2)),
            ("دفع الى خبيرة", lambda: self.stacked_widget.setCurrentIndex(3)),
            ("خبيرة جديدة", lambda: self.stacked_widget.setCurrentIndex(4)),
            ("عرض حجوزات اليوم", lambda: self.stacked_widget.setCurrentIndex(5)),
            ("إدارة الخبراء", lambda: self.stacked_widget.setCurrentIndex(6)),  # New button for managing experts
        ]
        
        for text, callback in buttons:
            btn = QPushButton(text)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #483D8B;
                    color: white;
                    padding: 10px;
                    font-size: 14pt;
                    border-radius: 5px;
                }
                QPushButton:hover {
                    background-color: #6A5ACD;
                }
            """)
            btn.clicked.connect(callback)
            menu_layout.addWidget(btn)
        
        layout.addLayout(menu_layout)
        
        # Set background color to red
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#FF0000"))
        self.setPalette(palette)

    


class ClientPaymentTab(QWidget):
    def __init__(self, stacked_widget=None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        self.total_income = 0
        

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Back button
        if self.stacked_widget:
            back_button = QPushButton("عودة الى القائمة")
            back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
            layout.addWidget(back_button)
        
        
        # Title with date
        title_layout = QHBoxLayout()
        title_label = QLabel("دفع الزبونة")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.date_label = QLabel(datetime.now().strftime("%A, %d-%m-%Y"))
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.date_label)
        layout.addLayout(title_layout)
        
         # Form Layout
        form_layout = QVBoxLayout()
        
        # Client name
        client_layout = QHBoxLayout()
        client_label = QLabel("أسم الزبونة")
        self.client_input = QLineEdit()
        client_layout.addWidget(client_label)
        client_layout.addWidget(self.client_input)
        form_layout.addLayout(client_layout)
        
        # Booking time
        booking_layout = QHBoxLayout()
        booking_label = QLabel("وقت الحجز")
        self.booking_input = QLineEdit()
        booking_layout.addWidget(booking_label)
        booking_layout.addWidget(self.booking_input)
        form_layout.addLayout(booking_layout)
        
        
        job_layout = QHBoxLayout()
        job_label = QLabel("العمل")
        self.job_combo = QComboBox()
        self.load_jobs()
        job_layout.addWidget(job_label)
        job_layout.addWidget(self.job_combo)
        form_layout.addLayout(job_layout)
        
        # Expert name
        expert_layout = QHBoxLayout()
        expert_label = QLabel("الخبيرة")
        self.expert_combo = QComboBox()
        self.load_experts()
        expert_layout.addWidget(expert_label)
        expert_layout.addWidget(self.expert_combo)
        form_layout.addLayout(expert_layout)
        
        # Amount
        amount_layout = QHBoxLayout()
        amount_label = QLabel("المبلغ")
        self.amount_input = QLineEdit()
        amount_layout.addWidget(amount_label)
        amount_layout.addWidget(self.amount_input)
        amount_layout.addWidget(QLabel("IQ"))
        form_layout.addLayout(amount_layout)
        
        layout.addLayout(form_layout)
        
        # Receive button
        self.receive_button = QPushButton("أستلم")
        self.receive_button.setStyleSheet("background-color: #FF1493; color: white;")
        layout.addWidget(self.receive_button)
        
        # Total Income Today
        total_layout = QHBoxLayout()
        total_layout.addWidget(QLabel("مجموع الايراد لهذا اليوم"))
        self.total_label = QLineEdit()
        self.total_label.setReadOnly(True)
        total_layout.addWidget(self.total_label)
        total_layout.addWidget(QLabel("دينار"))
        layout.addWidget(QWidget())  # Spacer
        layout.addLayout(total_layout)
        
        
        self.expert_combo.currentIndexChanged.connect(self.enable_amount)
        self.amount_input.textChanged.connect(self.validate_amount)
        self.receive_button.clicked.connect(self.process_payment)
        
        # Set background color
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#E6E6FA"))  # Light purple
        self.setPalette(palette)
        
        # Update total income
        self.update_total_income()

    def load_jobs(self):
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('SELECT name FROM Jobs')
            jobs = cursor.fetchall()
            conn.close()
            
            self.job_combo.addItem("Select Job")
            for job in jobs:
                self.job_combo.addItem(job[0])
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error loading jobs: {str(e)}")


    def load_experts(self):
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('SELECT code, name FROM Expertinfo')
            experts = cursor.fetchall()
            conn.close()
            
            print(f"Loaded experts in ClientPaymentTab: {experts}")
            
            # Clear existing items in the dropdown
            self.expert_combo.clear()
            self.expert_combo.addItem("Select Expert")
            self.expert_codes = []
            
            for code, name in experts:
                self.expert_combo.addItem(name)
                self.expert_codes.append(normalize_arabic(code))
            
            return [(code, name) for code, name in experts]
        except sqlite3.Error as e:
            print(f"Error loading experts in ClientPaymentTab: {str(e)}")
            QMessageBox.critical(self, "Database Error", f"Error loading experts: {str(e)}")
            return []

    def enable_amount(self):
        self.amount_input.setEnabled(self.expert_combo.currentIndex() > 0)
        
    def validate_amount(self, text):
        try:
            amount = int(text) if text else 0
            self.receive_button.setEnabled(amount > 0)
        except ValueError:
            self.receive_button.setEnabled(False)

    def update_total_income(self):
        try:
            conn = sqlite3.connect(EXPERT_PAYMENTS_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            today = datetime.now().strftime("%Y-%m-%d")
            cursor.execute('''
                SELECT SUM(AmountP) FROM Payments 
                WHERE date(Wdate) = ? AND Opcode = '1'
            ''', (today,))
            total = cursor.fetchone()[0] or 0
            conn.close()
            self.total_label.setText(str(total))
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error updating total: {str(e)}")
    # In ClientPaymentTab
    def process_payment(self):
        try:
            if not all([self.client_input.text(), self.booking_input.text(), 
                        self.job_combo.currentText() != "Select Job",
                        self.expert_combo.currentText() != "Select Expert",
                        self.amount_input.text()]):
                QMessageBox.warning(self, "Validation Error", "Please fill all fields")
                return

            amount = int(self.amount_input.text())
            
            conn = sqlite3.connect(EXPERT_PAYMENTS_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO Payments (
                    Wdate, Expertcode, Workcode, AmountP, Opcode, 
                    client_name, booking_time, job_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                datetime.now(), 
                normalize_arabic(self.expert_combo.currentText()), 
                '1', 
                amount, 
                '1',
                normalize_arabic(self.client_input.text()),
                self.booking_input.text(),
                self.job_combo.currentText()
            ))
            
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "Success", "Payment processed successfully")
            self.clear_form()
            self.update_total_income()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error processing payment: {str(e)}")
    def clear_form(self):
        self.client_input.clear()
        self.booking_input.clear()
        self.job_combo.setCurrentIndex(0)
        self.expert_combo.setCurrentIndex(0)
        self.amount_input.clear()

class ExpertPaymentTab(QWidget):
    def __init__(self, stacked_widget=None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Back button
        if self.stacked_widget:
            back_button = QPushButton("عودة الى القائمة الرئيسية")
            back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
            layout.addWidget(back_button)
    
        
        # Title with date
        title_layout = QHBoxLayout()
        title_label = QLabel("Pay to Expert")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.date_label = QLabel(datetime.now().strftime("%A, %d-%m-%Y"))
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.date_label)
        layout.addLayout(title_layout)
        
         # Expert selection
        expert_layout = QHBoxLayout()
        expert_label = QLabel("أسم الخبيرة")
        self.expert_combo = QComboBox()
        self.load_experts()
        expert_layout.addWidget(expert_label)
        expert_layout.addWidget(self.expert_combo)
        layout.addLayout(expert_layout)
        
        # Amount input
        amount_layout = QHBoxLayout()
        amount_label = QLabel("المبلغ")
        self.amount_input = QLineEdit()
        self.amount_input.setEnabled(False)
        amount_layout.addWidget(amount_label)
        amount_layout.addWidget(self.amount_input)
        amount_layout.addWidget(QLabel("دينار"))
        layout.addLayout(amount_layout)
        
        # Pay button
        self.pay_button = QPushButton("أدفع")
        self.pay_button.setStyleSheet("background-color: #FF1493; color: white;")
        self.pay_button.setEnabled(False)
        layout.addWidget(self.pay_button)
        
        # Set background color
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#E6E6FA"))  # Light purple
        self.setPalette(palette)
        
        # Connect signals
        self.expert_combo.currentIndexChanged.connect(self.enable_amount)
        self.amount_input.textChanged.connect(self.validate_amount)
        self.pay_button.clicked.connect(self.process_payment)
        
    def load_experts(self):
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('SELECT name FROM Expertinfo')
            experts = cursor.fetchall()
            conn.close()
            
            self.expert_combo.addItem("أختر الخبيرة")
            for expert in experts:
                self.expert_combo.addItem(expert[0])
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error loading experts: {str(e)}")
            
    def enable_amount(self):
        self.amount_input.setEnabled(self.expert_combo.currentIndex() > 0)
        self.amount_input.clear()
        
    def validate_amount(self, text):
        try:
            amount = int(text) if text else 0
            valid = amount > 0
        except ValueError:
            valid = False
        self.pay_button.setEnabled(valid)
        
    def process_payment(self):
        try:
            if self.expert_combo.currentText() == "أختر الخبيرة":
                QMessageBox.warning(self, "Validation Error", "Please select an expert")
                return
                
            amount = int(self.amount_input.text())
            
            conn = sqlite3.connect(EXPERT_PAYMENTS_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO Payments (Wdate, Expertcode, Workcode, AmountP, Opcode)
                VALUES (?, ?, ?, ?, ?)
            ''', (datetime.now(), normalize_arabic(self.expert_combo.currentText()), '2', amount, '2'))
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "نجاح", "تم الدفع الى الخبيرة بنجاح")
            self.expert_combo.setCurrentIndex(0)
            self.amount_input.clear()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error processing payment: {str(e)}")


class WorkHistoryTab(QWidget):
    def __init__(self, stacked_widget=None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Back button
        if self.stacked_widget:
            back_button = QPushButton("العودة الى القائمة")
            back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
            layout.addWidget(back_button)
        
        # Title with date
        title_layout = QHBoxLayout()
        title_label = QLabel("الاعمال لخبيرة معينة مع المدفوعات")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.date_label = QLabel(datetime.now().strftime("%A, %d-%m-%Y"))
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.date_label)
        layout.addLayout(title_layout)
        
        # Search criteria
        search_layout = QHBoxLayout()
        
        # Expert selection
        expert_label = QLabel("أسم الخبيرة")
        self.expert_combo = QComboBox()
        self.load_experts()
        search_layout.addWidget(expert_label)
        search_layout.addWidget(self.expert_combo)
        
        # Date range
        from_label = QLabel("from")
        self.from_date = QDateEdit()
        self.from_date.setCalendarPopup(True)
        self.from_date.setDate(QDate.currentDate())
        
        to_label = QLabel("to")
        self.to_date = QDateEdit()
        self.to_date.setCalendarPopup(True)
        self.to_date.setDate(QDate.currentDate())
        
        search_layout.addWidget(from_label)
        search_layout.addWidget(self.from_date)
        search_layout.addWidget(to_label)
        search_layout.addWidget(self.to_date)
        
        layout.addLayout(search_layout)
        
        # Browse button
        self.browse_button = QPushButton("browse")
        self.browse_button.setStyleSheet("background-color: #FF1493; color: white;")
        layout.addWidget(self.browse_button)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(['date&time', 'job', 'amount'])
        layout.addWidget(self.table)
        
        # Totals
        totals_layout = QVBoxLayout()
        
        period_total_layout = QHBoxLayout()
        period_total_layout.addWidget(QLabel("Total amount for the period"))
        self.period_total = QLineEdit()
        self.period_total.setReadOnly(True)
        period_total_layout.addWidget(self.period_total)
        period_total_layout.addWidget(QLabel("IQ"))
        totals_layout.addLayout(period_total_layout)
        
        paid_total_layout = QHBoxLayout()
        paid_label = QLabel("Total paid amount")
        paid_label.setStyleSheet("color: #FF1493;")
        paid_total_layout.addWidget(paid_label)
        self.paid_total = QLineEdit()
        self.paid_total.setReadOnly(True)
        self.paid_total.setStyleSheet("color: #FF1493;")
        paid_total_layout.addWidget(self.paid_total)
        paid_total_layout.addWidget(QLabel("IQ"))
        totals_layout.addLayout(paid_total_layout)
        
        layout.addLayout(totals_layout)
        
        # Set background color
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#E6E6FA"))  # Light purple
        self.setPalette(palette)
        
        # Connect signals
        self.browse_button.clicked.connect(self.update_table)
        
    def load_experts(self):
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('SELECT name FROM Expertinfo')
            experts = cursor.fetchall()
            conn.close()
            
            self.expert_combo.addItem("Select Expert")
            for expert in experts:
                self.expert_combo.addItem(expert[0])
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error loading experts: {str(e)}")

# Fix NewExpertTab's save_expert method
    def update_table(self):
        try:
            if self.expert_combo.currentText() == "Select Expert":
                QMessageBox.warning(self, "Validation Error", "Please select an expert")
                return
                
            self.table.setRowCount(0)
            expert = normalize_arabic(self.expert_combo.currentText())
            from_date = self.from_date.date().toPyDate()
            to_date = self.to_date.date().toPyDate()
            
            conn = sqlite3.connect(EXPERT_PAYMENTS_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT Wdate, job_type, AmountP, Opcode
                FROM Payments 
                WHERE Expertcode = ? 
                AND date(Wdate) BETWEEN ? AND ?
                ORDER BY Wdate DESC
            ''', (expert, from_date, to_date))
            
            period_total = 0
            paid_total = 0
            
            for row, (wdate, job, amount, opcode) in enumerate(cursor.fetchall()):
                self.table.insertRow(row)
                
                date_item = QTableWidgetItem(datetime.fromisoformat(wdate).strftime('%d-%m-%Y %I:%M%p'))
                job_item = QTableWidgetItem(job if job else "")
                amount_item = QTableWidgetItem(f"{amount} IQ")
                
                self.table.setItem(row, 0, date_item)
                self.table.setItem(row, 1, job_item)
                self.table.setItem(row, 2, amount_item)
                
                if opcode == '2':
                    paid_total += amount
                    row_color = QColor("#FF1493")
                    for col in range(3):
                        self.table.item(row, col).setForeground(row_color)
                else:
                    period_total += amount
            
            self.period_total.setText(str(period_total))
            self.paid_total.setText(str(paid_total))
            
            conn.close()
            
            self.table.resizeColumnsToContents()
            
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error updating table: {str(e)}")

class ManageExpertsTab(QWidget):
    def __init__(self, stacked_widget=None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Back button
        if self.stacked_widget:
            back_button = QPushButton("عودة الى القائمة")
            back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
            layout.addWidget(back_button)
        
        # Title with date
        title_layout = QHBoxLayout()
        title_label = QLabel("إدارة الخبراء")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.date_label = QLabel(datetime.now().strftime("%A, %d-%m-%Y"))
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.date_label)
        layout.addLayout(title_layout)
        
        # Table to display experts
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(['كود', 'اسم الخبير', 'إجراء'])
        layout.addWidget(self.table)
        
        # Load experts
        self.load_experts()
        
        # Set background color
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#E6E6FA"))  # Light purple
        self.setPalette(palette)
    
    def load_experts(self):
        try:
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            cursor.execute('SELECT code, name FROM Expertinfo')
            experts = cursor.fetchall()
            conn.close()
            
            self.table.setRowCount(0)
            for row, (code, name) in enumerate(experts):
                self.table.insertRow(row)
                
                code_item = QTableWidgetItem(code)
                name_item = QTableWidgetItem(name)
                
                delete_button = QPushButton("حذف")
                delete_button.setStyleSheet("background-color: #FF0000; color: white;")
                delete_button.clicked.connect(lambda _, c=code: self.delete_expert(c))
                
                self.table.setItem(row, 0, code_item)
                self.table.setItem(row, 1, name_item)
                self.table.setCellWidget(row, 2, delete_button)
            
            self.table.resizeColumnsToContents()
            
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error loading experts: {str(e)}")
    
    def delete_expert(self, code):
        reply = QMessageBox.question(self, 'تأكيد الحذف',
                                f'هل أنت متأكد من حذف الخبير {code}؟',
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
                conn.text_factory = str
                cursor = conn.cursor()
                
                # Get the image filename before deleting the expert
                cursor.execute('SELECT image_filename FROM Expertinfo WHERE code = ?', (code,))
                result = cursor.fetchone()
                image_filename = result[0] if result else None
                
                # Delete the expert from the database
                cursor.execute('DELETE FROM Expertinfo WHERE code = ?', (code,))
                conn.commit()
                conn.close()
                
                # Delete the image files from both folders if they exist
                if image_filename:
                    desktop_image_path = os.path.join(DESKTOP_IMAGES_PATH, image_filename)
                    web_image_path = os.path.join(WEB_IMAGES_PATH, image_filename)
                    
                    # Delete from desktop-app-folder/expertimages
                    try:
                        if os.path.exists(desktop_image_path):
                            os.remove(desktop_image_path)
                            print(f"Deleted image from desktop: {desktop_image_path}")
                    except OSError as e:
                        print(f"Error deleting image from desktop: {str(e)}")
                    
                    # Delete from web-app-folder/static/expertimages
                    try:
                        if os.path.exists(web_image_path):
                            os.remove(web_image_path)
                            print(f"Deleted image from web: {web_image_path}")
                    except OSError as e:
                        print(f"Error deleting image from web: {str(e)}")
                
                QMessageBox.information(self, "نجاح", "تم حذف الخبير بنجاح")
                self.load_experts()
                
                # Refresh other tabs
                if self.stacked_widget:
                    for i in range(self.stacked_widget.count()):
                        widget = self.stacked_widget.widget(i)
                        if hasattr(widget, 'load_experts'):
                            widget.load_experts()
                            
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Database Error", f"Error deleting expert: {str(e)}")
class NewExpertTab(QWidget):
    def __init__(self, stacked_widget=None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Back button to return to main menu
        if self.stacked_widget:
            back_button = QPushButton("Back to Menu")
            back_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
            layout.addWidget(back_button)
        
        # Title with date
        title_layout = QHBoxLayout()
        title_label = QLabel("Expert Information")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.date_label = QLabel(datetime.now().strftime("%A, %d-%m-%Y"))
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.date_label)
        layout.addLayout(title_layout)
        
        # Form Layout
        form_layout = QVBoxLayout()
        
        # Expert name
        name_layout = QHBoxLayout()
        name_label = QLabel("Expert name")
        self.name_input = QLineEdit()
        name_layout.addWidget(name_label)
        name_layout.addWidget(self.name_input)
        form_layout.addLayout(name_layout)
        
        # Phone number
        phone_layout = QHBoxLayout()
        phone_label = QLabel("Phone No.")
        self.phone_input = QLineEdit()
        phone_layout.addWidget(phone_label)
        phone_layout.addWidget(self.phone_input)
        form_layout.addLayout(phone_layout)
        
        # Title/Position
        title_layout = QHBoxLayout()
        title_label = QLabel("Title/Position")
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("e.g. Senior Hair Stylist")
        title_layout.addWidget(title_label)
        title_layout.addWidget(self.title_input)
        form_layout.addLayout(title_layout)
        
        # Description
        desc_layout = QHBoxLayout()
        desc_label = QLabel("Description")
        self.desc_input = QTextEdit()
        self.desc_input.setMaximumHeight(80)
        self.desc_input.setPlaceholderText("Brief description about this expert")
        desc_layout.addWidget(desc_label)
        desc_layout.addWidget(self.desc_input)
        form_layout.addLayout(desc_layout)
        
       # Image filename (now with file picker)
        image_layout = QHBoxLayout()
        image_label = QLabel("Expert Photo")
        self.image_input = QLineEdit()
        self.image_input.setPlaceholderText("Click to select photo")
        self.image_input.setReadOnly(True)
        image_button = QPushButton("Select Photo")
        image_button.clicked.connect(self.select_photo)
        image_layout.addWidget(image_label)
        image_layout.addWidget(self.image_input)
        image_layout.addWidget(image_button)
        form_layout.addLayout(image_layout)
        
        # Social Media Links
        social_layout = QGridLayout()
        
        instagram_label = QLabel("Instagram")
        self.instagram_input = QLineEdit()
        social_layout.addWidget(instagram_label, 0, 0)
        social_layout.addWidget(self.instagram_input, 0, 1)
        
        facebook_label = QLabel("Facebook")
        self.facebook_input = QLineEdit()
        social_layout.addWidget(facebook_label, 1, 0)
        social_layout.addWidget(self.facebook_input, 1, 1)
        
        other_label = QLabel("Other Link")
        self.other_input = QLineEdit()
        social_layout.addWidget(other_label, 2, 0)
        social_layout.addWidget(self.other_input, 2, 1)
        
        form_layout.addLayout(social_layout)
        
        # Notes
        notes_layout = QHBoxLayout()
        notes_label = QLabel("Notes")
        self.notes_input = QLineEdit()
        notes_layout.addWidget(notes_label)
        notes_layout.addWidget(self.notes_input)
        form_layout.addLayout(notes_layout)
        
        layout.addLayout(form_layout)
        
        # Save button
        self.save_button = QPushButton("Save")
        self.save_button.setStyleSheet("background-color: #FF1493; color: white;")
        layout.addWidget(self.save_button)
        
        # Set background color
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#E6E6FA"))  # Light purple
        self.setPalette(palette)
        
        # Connect signals
        self.save_button.clicked.connect(self.save_expert)
        self.selected_photo_path = None
        
    def select_photo(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Select Expert Photo", "",
                                                  "Image Files (*.jpg *.jpeg *.png)")
        if file_name:
            self.selected_photo_path = file_name
            self.image_input.setText(os.path.basename(file_name))
    def save_expert(self):
        try:
            name = normalize_arabic(self.name_input.text().strip())
            phone = self.phone_input.text().strip()
            notes = self.notes_input.text().strip()
            title = self.title_input.text().strip()
            description = self.desc_input.toPlainText().strip()
            image_filename = self.image_input.text().strip()
            instagram_link = self.instagram_input.text().strip()
            facebook_link = self.facebook_input.text().strip()
            other_link = self.other_input.text().strip()
            
            if not name:
                QMessageBox.warning(self, "Validation Error", "Please enter expert name")
                return
            if not image_filename or not self.selected_photo_path:
                QMessageBox.warning(self, "Validation Error", "Please select a photo")
                return
                
            conn = sqlite3.connect(BEAUTTIO_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.text_factory = str
            cursor = conn.cursor()
            
            cursor.execute('SELECT COUNT(*) FROM Expertinfo WHERE name = ?', (name,))
            if cursor.fetchone()[0] > 0:
                QMessageBox.warning(self, "Validation Error", "Expert name already exists")
                conn.close()
                return
            
            cursor.execute('SELECT MAX(CAST(SUBSTR(code, 2) AS INTEGER)) FROM Expertinfo')
            result = cursor.fetchone()[0]
            next_num = 1 if result is None else result + 1
            new_code = f'E{next_num:02d}'
            
            # Generate unique filename to avoid conflicts
            base, ext = os.path.splitext(image_filename)
            unique_filename = image_filename
            counter = 1
            while os.path.exists(os.path.join(WEB_IMAGES_PATH, unique_filename)):
                unique_filename = f"{base}_{counter}{ext}"
                counter += 1
            
            os.makedirs(WEB_IMAGES_PATH, exist_ok=True)
            
            web_image_path = os.path.join(WEB_IMAGES_PATH, unique_filename)
            
            # Move the file instead of copying
            shutil.move(self.selected_photo_path, web_image_path)
            
            cursor.execute('''
                INSERT INTO Expertinfo (
                    code, name, phone, notes, 
                    image_filename, title, description,
                    instagram_link, facebook_link, other_link
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                new_code, name, phone, notes,
                unique_filename, title, description,
                instagram_link, facebook_link, other_link
            ))
            
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "Success", f"Expert {name} information saved successfully")
            
            self.clear_form()
            
            if self.stacked_widget:
                for i in range(self.stacked_widget.count()):
                    widget = self.stacked_widget.widget(i)
                    if hasattr(widget, 'load_experts'):
                        widget.load_experts()
                        
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Error saving expert: {str(e)}")
        except OSError as e:
            QMessageBox.critical(self, "File Error", f"Error moving photo: {str(e)}")
    def clear_form(self):
        self.name_input.clear()
        self.phone_input.clear()
        self.notes_input.clear()
        self.title_input.clear()
        self.desc_input.clear()
        self.image_input.clear()
        self.instagram_input.clear()
        self.facebook_input.clear()
        self.other_input.clear()

class ExpertPaymentSystem(QMainWindow):
    # Replace the ExpertPaymentSystem.__init__ method with this:
    def __init__(self):
        super().__init__()
        self.setWindowTitle("نظام ادارة الايرادات و المدفوعات")
        self.setGeometry(100, 100, 800, 600)
        
        # Initialize databases first
        init_databases()  # This creates the correct tables
        
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        
        self.stacked_widget = QStackedWidget()
        layout.addWidget(self.stacked_widget)
        
        self.stacked_widget.addWidget(MainMenu(self.stacked_widget))
        self.stacked_widget.addWidget(ClientPaymentTab(self.stacked_widget))
        self.stacked_widget.addWidget(WorkHistoryTab(self.stacked_widget))
        self.stacked_widget.addWidget(ExpertPaymentTab(self.stacked_widget))
        self.stacked_widget.addWidget(NewExpertTab(self.stacked_widget))
        self.stacked_widget.addWidget(ReservationsTab(self.stacked_widget))
        self.stacked_widget.addWidget(ManageExpertsTab(self.stacked_widget))  # Add the new tab
if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = ExpertPaymentSystem()
    window.show()
    sys.exit(app.exec_())
