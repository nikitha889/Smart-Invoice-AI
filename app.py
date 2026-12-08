
import os
import time
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation

import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

load_dotenv(
    dotenv_path=Path(__file__).resolve().parent / ".env",
    override=False
)

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "invoice_db"),
        connection_timeout=5
    )


# ==========================================
# DATABASE ERROR HANDLING
# ==========================================

def database_error(error):

    print(f"Database error: {error}", flush=True)

    messages = {
        1045: "Database authentication failed.",
        1049: "Database does not exist.",
        1044: "Database access denied.",
        1146: "Invoice table does not exist.",
        2003: "Cannot connect to MySQL server."
    }

    message = messages.get(
        error.errno,
        "Database operation failed. Please try again."
    )

    return jsonify({
        "success": False,
        "error": message,
        "message": message
    }), 503


# ==========================================
# AUTOMATIC TABLE CREATION
# ==========================================

def initialize_database():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS invoice (
                id INT AUTO_INCREMENT PRIMARY KEY,
                vendor VARCHAR(255),
                amount DECIMAL(12,2),
                invoice_date DATE,
                vendor_confidence INT,
                amount_confidence INT,
                date_confidence INT,
                status VARCHAR(30)
                    DEFAULT 'PENDING_REVIEW'
            )
        """)

        connection.commit()

        print(
            "Database connected successfully!",
            flush=True
        )

        print(
            "Invoice table is ready!",
            flush=True
        )

        return True

    except Error as error:

        print(
            f"Database initialization failed: {error}",
            flush=True
        )

        return False

    finally:

        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def serialize_invoice(invoice):

    if invoice is None:
        return None

    result = dict(invoice)

    if result.get("amount") is not None:
        result["amount"] = float(result["amount"])

    if result.get("invoice_date") is not None:

        if hasattr(result["invoice_date"], "isoformat"):
            result["invoice_date"] = (
                result["invoice_date"].isoformat()
            )

    result["date"] = result.get("invoice_date")

    result["confidence"] = {
        "vendor": result.get("vendor_confidence"),
        "amount": result.get("amount_confidence"),
        "date": result.get("date_confidence")
    }

    return result


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/health", methods=["GET"])
def health():

    connection = None

    try:
        connection = get_db_connection()

        return jsonify({
            "success": True,
            "status": "healthy",
            "database": "connected",
            "message": "Database connected successfully"
        })

    except Error as error:

        return database_error(error)

    finally:

        if connection is not None:
            connection.close()


# ==========================================
# GET ALL INVOICES
# ==========================================

@app.route("/invoices", methods=["GET"])
def get_invoices():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()

        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM invoice
            ORDER BY id DESC
        """)

        invoices = cursor.fetchall()

        invoices = [
            serialize_invoice(invoice)
            for invoice in invoices
        ]

        return jsonify({
            "success": True,
            "invoices": invoices,
            "data": invoices,
            "total": len(invoices)
        })

    except Error as error:

        return database_error(error)

    finally:

        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# ==========================================
# UPLOAD AND EXTRACT INVOICE
# ==========================================

@app.route("/upload", methods=["POST"])
def upload_invoice():

    uploaded_file = request.files.get("file")

    if uploaded_file is None:
        uploaded_file = request.files.get("invoice")

    if uploaded_file is None:

        return jsonify({
            "success": False,
            "error": "Please select an invoice file.",
            "message": "Please select an invoice file."
        }), 400

    if not uploaded_file.filename:

        return jsonify({
            "success": False,
            "error": "No file selected."
        }), 400

    if not allowed_file(uploaded_file.filename):

        return jsonify({
            "success": False,
            "error": "Only PDF, PNG, JPG and JPEG files are allowed."
        }), 400

    file_content = uploaded_file.read()

    if not file_content:

        return jsonify({
            "success": False,
            "error": "The uploaded file is empty."
        }), 400

    mode = request.form.get(
        "mode",
        request.form.get("processing_mode", "normal")
    ).lower().strip()


    # ======================================
    # MOCK AI PROCESSING MODES
    # ======================================

    if mode in {
        "slow",
        "slow_extraction",
        "slow extraction",
        "slow_processing"
    }:

        time.sleep(8)

    elif mode in {
        "fail",
        "failure",
        "error",
        "simulate_failure",
        "simulated_failure",
        "simulate failure"
    }:

        time.sleep(3)

        return jsonify({
            "success": False,
            "error": (
                "AI extraction failed. "
                "Please retry the invoice upload."
            ),
            "message": (
                "AI extraction failed. "
                "Please retry."
            ),
            "retryable": True
        }), 503

    else:

        time.sleep(3)


    # ======================================
    # MOCK AI EXTRACTION RESULT
    # ======================================

    extracted_data = {
        "vendor": "Northline Supplies",
        "amount": 12300.00,
        "invoice_date": "2026-12-04",
        "vendor_confidence": 98,
        "amount_confidence": 74,
        "date_confidence": 96,
        "status": "PENDING_REVIEW"
    }


    # ======================================
    # SAVE INVOICE TO MYSQL
    # ======================================

    connection = None
    cursor = None

    try:
        connection = get_db_connection()

        cursor = connection.cursor()

        cursor.execute("""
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
        """, (
            extracted_data["vendor"],
            extracted_data["amount"],
            extracted_data["invoice_date"],
            extracted_data["vendor_confidence"],
            extracted_data["amount_confidence"],
            extracted_data["date_confidence"],
            extracted_data["status"]
        ))

        connection.commit()

        extracted_data["id"] = cursor.lastrowid

        invoice = serialize_invoice(extracted_data)

        return jsonify({
            **invoice,
            "success": True,
            "message": "Invoice extracted successfully.",
            "invoice": invoice,
            "data": invoice
        })

    except Error as error:

        if connection is not None:
            connection.rollback()

        return database_error(error)

    finally:

        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# ==========================================
# APPROVE CORRECTED INVOICE
# ==========================================

@app.route("/approve/<int:invoice_id>", methods=["PUT"])
def approve_invoice(invoice_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "error": "Invalid invoice data."
        }), 400

    vendor = str(data.get("vendor") or "").strip()

    invoice_date = data.get(
        "invoice_date",
        data.get("date")
    )

    if not vendor or len(vendor) > 255:

        return jsonify({
            "success": False,
            "error": "Please enter a valid vendor name."
        }), 400

    try:

        amount = Decimal(str(data.get("amount")))

        if (
            not amount.is_finite()
            or amount <= 0
            or amount > Decimal("9999999999.99")
        ):
            raise ValueError

        amount = amount.quantize(Decimal("0.01"))

        if amount <= 0:
            raise ValueError

    except (InvalidOperation, ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Please enter a valid invoice amount."
        }), 400

    try:

        invoice_date = datetime.strptime(
            invoice_date,
            "%Y-%m-%d"
        ).date()

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Please enter a valid invoice date."
        }), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()

        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            UPDATE invoice
            SET vendor = %s,
                amount = %s,
                invoice_date = %s,
                status = 'APPROVED'
            WHERE id = %s
            AND status = 'PENDING_REVIEW'
        """, (
            vendor,
            amount,
            invoice_date,
            invoice_id
        ))

        if cursor.rowcount == 0:

            connection.rollback()

            return jsonify({
                "success": False,
                "error": (
                    "Invoice not found or "
                    "already approved."
                )
            }), 409

        connection.commit()

        cursor.execute("""
            SELECT *
            FROM invoice
            WHERE id = %s
        """, (invoice_id,))

        invoice = serialize_invoice(cursor.fetchone())

        return jsonify({
            "success": True,
            "message": "Invoice approved successfully!",
            "status": "APPROVED",
            "invoice": invoice,
            "data": invoice
        })

    except Error as error:

        if connection is not None:
            connection.rollback()

        return database_error(error)

    finally:

        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# ==========================================
# FILE SIZE ERROR
# ==========================================

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "success": False,
        "error": "File size exceeds the 10 MB limit."
    }), 413


# ==========================================
# INITIALIZE DATABASE
# Works with Gunicorn and local Flask
# ==========================================

initialize_database()


# ==========================================
# START APPLICATION
# ==========================================

if __name__ == "__main__":

    port = int(os.getenv("PORT", "5001"))

    print("=====================================")
    print("Starting Smart Invoice AI")
    print("=====================================")

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        threaded=True
    )
