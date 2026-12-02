
import mysql.connector
from mysql.connector import Error

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "root123",
    "database": "inventory_db",
    "connection_timeout": 5,
}


def get_connection():
    try:
        connection = mysql.connector.connect(**DB_CONFIG)

        if connection.is_connected():
            return connection

        connection.close()
        return None

    except Error as e:
        print("Database connection failed.")
        print("Error code:", e.errno)
        print("Error details:", e)
        return None


if __name__ == "__main__":
    connection = get_connection()

    if connection:
        connection.close()
        print("Connection closed.")
    else:
        print("Could not connect to the database.")
