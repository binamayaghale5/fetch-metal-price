from RPA.Browser.Selenium import Selenium
from robocorp.tasks import task

browser = Selenium()
@task
def fetch_prices():
    open_website()
    # open_rate_section()

    gram = get_gram_prices()
    tola = get_tola_prices()
    structured = format_data(gram, tola)
    print("\n===== FINAL STRUCTURED DATA =====")
    print(structured)
    setup_database()
    insert_prices(structured) 
    file_path = export_to_excel(structured)
    send_email(file_path, structured)
    # close_browser() 

def open_website():
    browser.open_available_browser("https://www.fenegosida.org/")
    # browser.wait_until_page_contains("FENEGOSIDA", timeout=20)
    # browser.wait_until_element_is_visible('xpath://a[contains(text(),"Rate")]', timeout=20)
    # browser.click_element('xpath://a[contains(text(),"Rate")]')
    # browser.wait_until_page_contains("FINE GOLD", timeout=20)

# def close_browser():
#     browser.close_browser()


# def open_rate_section():


def get_gram_prices():
    browser.click_element('xpath://div[@id="vtab"]//li[text()="gms"]')

    fine_gold_gram = browser.get_text('xpath:(//div[@id="header-rate"])[1]/div[1]//b')
    tejabi_gold_gram = browser.get_text('xpath:(//div[@id="header-rate"])[1]/div[2]//b')
    silver_gram = browser.get_text('xpath:(//div[@id="header-rate"])[1]/div[3]//b')
    return {
        "fine_gold_gram": fine_gold_gram,
        "tejabi_gold_gram": tejabi_gold_gram,
        "silver_gram": silver_gram
    }

def get_tola_prices():
    browser.click_element('xpath://div[@id="vtab"]//li[text()="tola"]')
    fine_gold_tola = browser.get_text('xpath:(//div[@id="header-rate"])[2]/div[1]//b')
    tejabi_gold_tola = browser.get_text('xpath:(//div[@id="header-rate"])[2]/div[2]//b')
    silver_tola = browser.get_text('xpath:(//div[@id="header-rate"])[2]/div[3]//b')
    return {
        "fine_gold_tola": fine_gold_tola,
        "tejabi_gold_tola": tejabi_gold_tola,
        "silver_tola": silver_tola
    }
def clean_price(value):
    return int(value.replace(",", "").strip())

from datetime import datetime
def format_data(gram_prices, tola_prices):
    today = datetime.now().strftime("%Y-%m-%d")

    return {
        "date": today,
        # Fine Gold
        "fine_gold_per_gram": clean_price(gram_prices["fine_gold_gram"]),
        "fine_gold_per_tola": clean_price(tola_prices["fine_gold_tola"]),
        # Tejabi Gold
        "tejabi_gold_per_gram": clean_price(gram_prices["tejabi_gold_gram"]),
        "tejabi_gold_per_tola": clean_price(tola_prices["tejabi_gold_tola"]),
        # Silver
        "silver_per_gram": clean_price(gram_prices["silver_gram"]),
        "silver_per_tola": clean_price(tola_prices["silver_tola"]),
    }

import sqlite3
def get_connection():
    return sqlite3.connect("metal_prices.db")

def setup_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS metal_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT UNIQUE,

            fine_gold_per_gram REAL,
            fine_gold_per_tola REAL,

            tejabi_gold_per_gram REAL,
            tejabi_gold_per_tola REAL,

            silver_per_gram REAL,
            silver_per_tola REAL,

            fine_gold_change_pct REAL,
            tejabi_gold_change_pct REAL,
            silver_change_pct REAL,

            fine_gold_gram_change_pct REAL,
            tejabi_gold_gram_change_pct REAL,
            silver_gram_change_pct REAL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def calc_change_pct(new, old):
    if old == 0:
        return 0
    return round(((new - old) / old) * 100, 2)
def insert_prices(data):
    conn = get_connection()
    cursor = conn.cursor()

    # Get previous day's data (both gram + tola)
    cursor.execute("""
        SELECT fine_gold_per_gram, fine_gold_per_tola,
               tejabi_gold_per_gram, tejabi_gold_per_tola,
               silver_per_gram, silver_per_tola
        FROM metal_prices
        ORDER BY date DESC LIMIT 1
    """)
    prev = cursor.fetchone()

    if prev:
        (prev_fine_gram, prev_fine_tola,
         prev_tejabi_gram, prev_tejabi_tola,
         prev_silver_gram, prev_silver_tola) = prev
    else:
        # First day → no comparison
        prev_fine_gram = prev_fine_tola = 0
        prev_tejabi_gram = prev_tejabi_tola = 0
        prev_silver_gram = prev_silver_tola = 0

    # TOLA change %
    fine_gold_change = calc_change_pct(data["fine_gold_per_tola"], prev_fine_tola)
    tejabi_change = calc_change_pct(data["tejabi_gold_per_tola"], prev_tejabi_tola)
    silver_change = calc_change_pct(data["silver_per_tola"], prev_silver_tola)

    # GRAM change %
    fine_gold_gram_change = calc_change_pct(data["fine_gold_per_gram"], prev_fine_gram)
    tejabi_gold_gram_change = calc_change_pct(data["tejabi_gold_per_gram"], prev_tejabi_gram)
    silver_gram_change = calc_change_pct(data["silver_per_gram"], prev_silver_gram)

    try:
        cursor.execute("""
            INSERT INTO metal_prices (
                date,
                fine_gold_per_gram, fine_gold_per_tola,
                tejabi_gold_per_gram, tejabi_gold_per_tola,
                silver_per_gram, silver_per_tola,

                fine_gold_change_pct, tejabi_gold_change_pct, silver_change_pct,
                fine_gold_gram_change_pct, tejabi_gold_gram_change_pct, silver_gram_change_pct
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["date"],
            data["fine_gold_per_gram"], data["fine_gold_per_tola"],
            data["tejabi_gold_per_gram"], data["tejabi_gold_per_tola"],
            data["silver_per_gram"], data["silver_per_tola"],

            fine_gold_change, tejabi_change, silver_change,
            fine_gold_gram_change, tejabi_gold_gram_change, silver_gram_change
        ))

        print(" Prices inserted successfully.")

    except sqlite3.IntegrityError:
        print(" Record for this date already exists. Skipping.")

    conn.commit()
    conn.close()


from openpyxl import Workbook
def export_to_excel(data=None):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT date,
               fine_gold_per_gram, fine_gold_per_tola,
               tejabi_gold_per_gram, tejabi_gold_per_tola,
               silver_per_gram, silver_per_tola,
               fine_gold_change_pct, tejabi_gold_change_pct, silver_change_pct,
               fine_gold_gram_change_pct, tejabi_gold_gram_change_pct, silver_gram_change_pct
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
        "Tejabi Gold (per gram)", "Tejabi Gold (per tola)",
        "Silver (per gram)", "Silver (per tola)",
        "Fine Gold Change % (Tola)",
        "Tejabi Gold Change % (Tola)",
        "Silver Change % (Tola)",
        "Fine Gold Change % (Gram)",
        "Tejabi Gold Change % (Gram)",
        "Silver Change % (Gram)"
    ])

    # Write all database rows
    for row in rows:
        ws.append(row)

    wb.save(filename)
    print(f" Excel exported: {filename}")
    return filename

import yagmail
def send_email(file_path, data):
    receiver = ["binamayaghale5@gmail.com"]  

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