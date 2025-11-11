from RPA.Browser.Selenium import Selenium
from robocorp.tasks import task
from datetime import datetime
import sqlite3
from openpyxl import Workbook
import yagmail

browser = Selenium()
@task
def fetch_prices():
    structured = get_price()

    print("\n===== FINAL STRUCTURED DATA =====")
    print(structured)
    database() 
    insert_prices(structured)
    file_path = export_to_excel(structured)
    send_email(file_path, structured)
 

def get_price():
    browser.open_available_browser("https://www.fenegosida.org/")
    browser.maximize_browser_window()
    fine_gold_tola = browser.get_text('xpath:(//div[@id="header-rate"])[2]/div[1]//b')
    silver_tola = browser.get_text('xpath:(//div[@id="header-rate"])[2]/div[3]//b')
    browser.click_element('xpath://div[@id="vtab"]//li[text()="gms"]')
    fine_gold_gram = browser.get_text('xpath:(//div[@id="header-rate"])[1]/div[1]//b')
    silver_gram = browser.get_text('xpath:(//div[@id="header-rate"])[1]/div[3]//b')
    today = datetime.now().strftime("%Y-%m-%d")
    browser.close_browser()
    return {
        "date": today,
        "fine_gold_per_gram": float(fine_gold_gram),
        "fine_gold_per_tola": float(fine_gold_tola),
        "silver_per_gram": float(silver_gram),
        "silver_per_tola": float(silver_tola)
    }

def database():
    conn = sqlite3.connect("metal_prices.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS metal_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT UNIQUE,

            fine_gold_per_gram REAL,
            fine_gold_per_tola REAL,

            silver_per_gram REAL,
            silver_per_tola REAL,

            fine_gold_change_pct REAL,
            silver_change_pct REAL,

            fine_gold_gram_change_pct REAL,
            silver_gram_change_pct REAL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def insert_prices(data):
    conn = sqlite3.connect("metal_prices.db")
    cursor = conn.cursor()

    # Get previous day data (both gram + tola)
    cursor.execute("""
        SELECT fine_gold_per_gram, fine_gold_per_tola,
               silver_per_gram, silver_per_tola
        FROM metal_prices
        ORDER BY date DESC LIMIT 1
    """)
    prev = cursor.fetchone()
    if prev:
        (prev_fine_gram, prev_fine_tola,
         prev_silver_gram, prev_silver_tola) = prev
    else:
        # First day → no comparison
        prev_fine_gram = prev_fine_tola = 0
        prev_silver_gram = prev_silver_tola = 0
    #change per %
    fine_gold_change = calc_change_pct(data["fine_gold_per_tola"], prev_fine_tola)
    silver_change = calc_change_pct(data["silver_per_tola"], prev_silver_tola)
    fine_gold_gram_change = calc_change_pct(data["fine_gold_per_gram"], prev_fine_gram)
    silver_gram_change = calc_change_pct(data["silver_per_gram"], prev_silver_gram)
    try:
        cursor.execute("""
            INSERT INTO metal_prices (
                date,
                fine_gold_per_gram, fine_gold_per_tola,
                silver_per_gram, silver_per_tola,

                fine_gold_change_pct, silver_change_pct,
                fine_gold_gram_change_pct, silver_gram_change_pct
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["date"],
            data["fine_gold_per_gram"], data["fine_gold_per_tola"],
            data["silver_per_gram"], data["silver_per_tola"],

            fine_gold_change, silver_change,
            fine_gold_gram_change, silver_gram_change
        ))
        print(" Prices inserted successfully.")
    except sqlite3.IntegrityError:
        print(" Record for this date already exists. Skipping.")
    conn.commit()
    conn.close()

def export_to_excel(data=None):
    conn = sqlite3.connect("metal_prices.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT date,
               fine_gold_per_gram, fine_gold_per_tola,
               silver_per_gram, silver_per_tola,
               fine_gold_change_pct, silver_change_pct,
               fine_gold_gram_change_pct, silver_gram_change_pct
        FROM metal_prices
        ORDER BY date ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    filename = f"gold_silver_prices_full_history.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Daily Prices"
    # Header
    ws.append([
        "Date",
        "Fine Gold (per gram)", "Fine Gold (per tola)",
        "Silver (per gram)", "Silver (per tola)",
        "Fine Gold Change % (Tola)",
        "Silver Change % (Tola)",
        "Fine Gold Change % (Gram)",
        "Silver Change % (Gram)"
    ])
    # Write all database rows
    for row in rows:
        ws.append(row)
    wb.save(filename)
    print(f" Excel exported: {filename}")
    return filename

def send_email(file_path, data):
    receiver = ["satyamthapa211@gmail.com"]  

    yag = yagmail.SMTP("netramayaghale@gmail.com", "tkav upcy scgy upsl")
    subject = f"Daily Gold & Silver Prices – {data['date']}"
    body = (
        "Please find attached the latest gold and silver prices from Fenegosida,\n"
        "along with daily percentage changes.")
    yag.send(
        to=receiver,
        subject=subject,
        contents=body,
        attachments=file_path
    )
    print("Email send")

def calc_change_pct(new, old):
    if old == 0:
        return 0
    return float((new - old) / old) * 100
