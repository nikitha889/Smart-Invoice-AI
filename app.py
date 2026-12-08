
from flask import Flask, render_template, request, jsonify
import mysql.connector
from dotenv import load_dotenv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
import os
import time


# =====================================
# LOAD ENVIRONMENT VARIABLES
# =====================================

load_dotenv(
    dotenv_path=Path(__file__).resolve().parent / ".env",
    override=True
)


# =====================================
# FLASK CONFIGURATION
# =====================================

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


# =====================================
# DATABASE CONFIGURATION
# =====================================

DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_USER = os.getenv("invoice_user")
DB_PASSWORD = os.getenv("Invoice@2026")
DB_NAME = "invoice_db"


# =====================================
# DATABASE CONNECTION
# =====================================

def get_db():

    return mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        connection_timeout=5
    )


# =====================================
# DATABASE CONNECTION TEST
# =====================================

def test_database():

    try:

        db = get_db()

        if db.is_connected():

            print("Database connected successfully!")
            print("Database:", DB_NAME)
            print("Database user:", DB_USER)

        db.close()

    except mysql.connector.Error as error:

        print("Database connection failed!")
        print("Error:", error)


# =====================================
# DATABASE QUERY
# =====================================

def database_query(sql, params=(), fetch=False):

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute(sql, params)

        if fetch:
            return cursor.fetchall()

        db.commit()

        return cursor.lastrowid

    finally:

        cursor.close()
        db.close()


# =====================================
# CONVERT DATABASE DATA TO JSON
# =====================================

def serialize_invoice(invoice):

    invoice["amount"] = float(invoice["amount"])

    invoice["invoice_date"] = (
        invoice["invoice_date"].isoformat()
    )

    return invoice


# =====================================
# HOME PAGE
# =====================================

@app.route("/")
def home():

    return render_template("index.html")


# =====================================
# DATABASE HEALTH CHECK
# =====================================

@app.route("/health", methods=["GET"])
def health():

    db = get_db()

    try:

        return jsonify({
            "application": "Smart Invoice AI",
            "backend": "Running",
            "database": "Connected",
            "database_name": DB_NAME
        })

    finally:

        db.close()


# =====================================
# UPLOAD AND AI EXTRACTION
# =====================================

@app.route("/upload", methods=["POST"])
def upload():

    file = request.files.get("file")
    mode = request.form.get("mode", "normal")

    if not file or not file.filename:

        return jsonify({
            "message": "Please select an invoice."
        }), 400

    allowed_extensions = (
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp"
    )

    if not file.filename.lower().endswith(
        allowed_extensions
    ):

        return jsonify({
            "message": "Only PDF and image files are allowed."
        }), 400

    if not file.read(1):

        return jsonify({
            "message": "The uploaded file is empty."
        }), 400

    file.seek(0)

    # Simulate AI processing delay

    if mode == "slow":

        time.sleep(8)

    else:

        time.sleep(3)

    # Simulate AI failure

    if mode == "fail":

        return jsonify({
            "message": "AI extraction failed. Please retry."
        }), 503

    # Mock AI extraction values
    # Replace this section with real OCR/AI
    # integration if required in the future.

    vendor = "Northline Supplies"
    amount = Decimal("12300.00")
    invoice_date = "2026-12-04"

    vendor_confidence = 98
    amount_confidence = 74
    date_confidence = 96

    status = "PENDING_REVIEW"

    # Save extracted invoice into MySQL

    sql = """
        INSERT INTO invoice (
            vendor,
            amount,
            invoice_date,
            vendor_confidence,
            amount_confidence,
            date_confidence,
            status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """

    values = (
        vendor,
        amount,
        invoice_date,
        vendor_confidence,
        amount_confidence,
        date_confidence,
        status
    )

    invoice_id = database_query(sql, values)

    return jsonify({
        "id": invoice_id,
        "vendor": vendor,
        "amount": float(amount),
        "invoice_date": invoice_date,
        "vendor_confidence": vendor_confidence,
        "amount_confidence": amount_confidence,
        "date_confidence": date_confidence,
        "status": status
    })


# =====================================
# APPROVE INVOICE
# =====================================

@app.route("/approve/<int:invoice_id>", methods=["PUT"])
def approve(invoice_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "message": "Invalid invoice data."
        }), 400

    # Validate manually corrected invoice data

    try:

        vendor = data.get("vendor", "")

        if not isinstance(vendor, str):
            raise ValueError()

        vendor = vendor.strip()

        amount = Decimal(
            str(data.get("amount", ""))
        )

        invoice_date = date.fromisoformat(
            data.get("invoice_date", "")
        )

        if not vendor or len(vendor) > 255:
            raise ValueError()

        if not amount.is_finite() or amount <= 0:
            raise ValueError()

        if amount > Decimal("9999999999.99"):
            raise ValueError()

        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError()

    except (ValueError, TypeError, InvalidOperation):

        return jsonify({
            "message": "Please enter valid invoice details."
        }), 400

    # Check whether invoice exists

    records = database_query(
        "SELECT * FROM invoice WHERE id = %s",
        (invoice_id,),
        fetch=True
    )

    if not records:

        return jsonify({
            "message": "Invoice not found."
        }), 404

    # Prevent editing already approved invoices

    if records[0]["status"] == "APPROVED":

        return jsonify(
            serialize_invoice(records[0])
        )

    # Save corrected invoice values

    sql = """
        UPDATE invoice
        SET
            vendor = %s,
            amount = %s,
            invoice_date = %s,
            status = 'APPROVED'
        WHERE id = %s
        AND status = 'PENDING_REVIEW'
    """

    database_query(
        sql,
        (
            vendor,
            amount,
            invoice_date,
            invoice_id
        )
    )

    # Retrieve updated invoice

    records = database_query(
        "SELECT * FROM invoice WHERE id = %s",
        (invoice_id,),
        fetch=True
    )

    return jsonify(
        serialize_invoice(records[0])
    )


# =====================================
# GET ALL INVOICE RECORDS
# =====================================

@app.route("/invoices", methods=["GET"])
def invoices():

    records = database_query(
        "SELECT * FROM invoice ORDER BY id DESC",
        fetch=True
    )

    return jsonify([
        serialize_invoice(record)
        for record in records
    ])


# =====================================
# DATABASE ERROR HANDLING
# =====================================

@app.errorhandler(mysql.connector.Error)
def database_error(error):

    app.logger.error(
        "Database error: %s", error
    )

    if error.errno == 1045:

        message = (
            "MySQL login failed. "
            "Check the database username and password."
        )

    elif error.errno == 1049:

        message = (
            "Database invoice_db does not exist. "
            "Please execute setup.sql."
        )

    elif error.errno == 1044:

        message = (
            "Database access denied. "
            "Check MySQL user permissions."
        )

    elif error.errno == 1146:

        message = (
            "Invoice table does not exist. "
            "Please execute setup.sql."
        )

    elif error.errno == 2003:

        message = (
            "Cannot connect to MySQL server. "
            "Please start MySQL."
        )

    else:

        message = (
            "Database operation failed. "
            "Check the backend terminal."
        )

    return jsonify({
        "message": message,
        "error_code": error.errno
    }), 503


# =====================================
# FILE SIZE ERROR HANDLING
# =====================================

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "message": "File exceeds the 10 MB upload limit."
    }), 413


# =====================================
# RUN APPLICATION
# =====================================

if __name__ == "__main__":

    print("=====================================")
    print("Starting Smart Invoice AI")
    print("=====================================")

    test_database()

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False,
        threaded=True
    )
