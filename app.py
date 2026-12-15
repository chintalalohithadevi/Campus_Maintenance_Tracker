from flask import Flask, request, jsonify
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import os

app = Flask(__name__)

# Load environment variables
load_dotenv()
print("DB USER:", os.getenv("DB_USER"))
print("DB NAME:", os.getenv("DB_NAME"))
print("PASSWORD LOADED:", bool(os.getenv("DB_PASSWORD")))

# Allowed maintenance statuses
ALLOWED_STATUSES = ["open", "in_progress", "resolved"]


# ----------------------------------
# 1. MySQL Database Connection
# ----------------------------------

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "campus_maintenance")
    )


# ----------------------------------
# 2. JSON Validation
# ----------------------------------

def get_json_data():

    if not request.is_json:
        return None

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


# ----------------------------------
# 3. Text Field Validation
# ----------------------------------

def validate_text(value, field, max_length):

    if not isinstance(value, str):
        return f"{field} must be a text value."

    if not value.strip():
        return f"{field} cannot be blank."

    if len(value) > max_length:
        return f"{field} must not exceed {max_length} characters."

    return None


# ----------------------------------
# API 1: POST /requests
# Create Maintenance Request
# ----------------------------------

@app.route('/requests', methods=['POST'])
def create_request():

    data = get_json_data()

    if data is None:
        return jsonify({"error": "Invalid JSON."}), 400

    location = data.get("location")
    description = data.get("description")

    # Validate location
    error = validate_text(location, "Location", 100)

    if error:
        return jsonify({"error": error}), 400

    # Validate description
    error = validate_text(description, "Description", 255)

    if error:
        return jsonify({"error": error}), 400

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            INSERT INTO maintenance_requests
            (location, description, status)
            VALUES (%s, %s, %s)
        """

        cursor.execute(
            query,
            (location.strip(), description.strip(), "open")
        )

        conn.commit()

        request_id = cursor.lastrowid

        # Get inserted record
        cursor.execute(
            "SELECT * FROM maintenance_requests WHERE request_id = %s",
            (request_id,)
        )

        new_request = cursor.fetchone()

        return jsonify(new_request), 201

    except Error:
        return jsonify({"error": "Database error."}), 500

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# ----------------------------------
# API 2: GET /requests
# Get All Maintenance Requests
# ----------------------------------

@app.route('/requests', methods=['GET'])
def get_requests():

    status = request.args.get("status")

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        if status is not None:

            if status not in ALLOWED_STATUSES:
                return jsonify({
                    "error": "Invalid status. Allowed statuses are open, in_progress, resolved."
                }), 400

            query = """
                SELECT * FROM maintenance_requests
                WHERE status = %s
                ORDER BY request_id
            """

            cursor.execute(query, (status,))

        else:

            query = """
                SELECT * FROM maintenance_requests
                ORDER BY request_id
            """

            cursor.execute(query)

        requests = cursor.fetchall()

        return jsonify(requests), 200

    except Error as e:
        print("MySQL Error:", e)
        return jsonify({"error": "Database error."}), 500

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# ----------------------------------
# API 3: PATCH /requests/<id>/status
# Update Maintenance Status
# ----------------------------------

@app.route('/requests/<int:request_id>/status', methods=['PATCH'])
def update_status(request_id):

    data = get_json_data()

    if data is None:
        return jsonify({"error": "Invalid JSON."}), 400

    status = data.get("status")

    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        return jsonify({
            "error": "Invalid status. Allowed statuses are open, in_progress, resolved."
        }), 400

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Check request ID
        cursor.execute(
            """
            SELECT * FROM maintenance_requests
            WHERE request_id = %s
            """,
            (request_id,)
        )

        existing_request = cursor.fetchone()

        if existing_request is None:
            return jsonify({
                "error": "Maintenance request not found."
            }), 404

        # Update status only
        cursor.execute(
            """
            UPDATE maintenance_requests
            SET status = %s
            WHERE request_id = %s
            """,
            (status, request_id)
        )

        conn.commit()

        # Return updated record
        cursor.execute(
            """
            SELECT * FROM maintenance_requests
            WHERE request_id = %s
            """,
            (request_id,)
        )

        updated_request = cursor.fetchone()

        return jsonify(updated_request), 200

    except Error as e:
        print("MySQL Error:", e)
        return jsonify({"error": "Database error."}), 500

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()



# ----------------------------------
# Run Flask Application
# ----------------------------------

if __name__ == '__main__':
    app.run(debug=True)
