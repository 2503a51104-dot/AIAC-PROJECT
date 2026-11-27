import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():

    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT", 3306)),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME")
        )

        return connection

    except mysql.connector.Error as error:
        print("Database Connection Error:", error)
        return None


if __name__ == "__main__":

    db = get_db_connection()

    if db and db.is_connected():
        print("MySQL Connected Successfully!")

        cursor = db.cursor()
        cursor.execute("SHOW TABLES")

        print("\nAvailable Tables:")

        for table in cursor.fetchall():
            print("-", table[0])

        cursor.close()
        db.close()

    else:
        print("MySQL Connection Failed!")