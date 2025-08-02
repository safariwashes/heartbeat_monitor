import psycopg2
import os
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv
from twilio.rest import Client
import pytz

# Load environment variables
load_dotenv()

# PostgreSQL credentials
DB_PARAMS = {
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASS"),
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT")
}

# Twilio credentials
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_FROM = os.getenv("TWILIO_PHONE_NUMBER")
TWILIO_TO = os.getenv("ALERT_PHONE_NUMBER")  # Add this to your .env

client = Client(TWILIO_SID, TWILIO_TOKEN)

# Timezone
tz = pytz.timezone("US/Central")

# Worker sources to monitor
SOURCES = ["safari-worker1", "send_log", "washify_hdr", "worker2"]
CHECK_INTERVAL = 60  # seconds
THRESHOLD_SECONDS = 120


def send_alert(source, last_seen):
    msg = f"⚠️ ALERT: No heartbeat from '{source}' in the last 120 sec. Last seen: {last_seen}"
    try:
        message = client.messages.create(
            body=msg,
            from_=TWILIO_FROM,
            to=TWILIO_TO
        )
        print(f"✅ SMS sent for {source}: {message.sid}")
    except Exception as e:
        print(f"❌ Failed to send SMS for {source}: {e}")


def check_heartbeats():
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cursor = conn.cursor()
        today = datetime.now(tz).date()
        now = datetime.now(tz)

        for source in SOURCES:
            query = """
                SELECT created_on, created_at
                FROM heartbeat
                WHERE source = %s AND created_on = %s
                ORDER BY created_at DESC
                LIMIT 1
            """
            cursor.execute(query, (source, today))
            row = cursor.fetchone()

            if row:
                created_on, created_at = row
                full_ts = datetime.combine(created_on, created_at).replace(tzinfo=tz)
                diff = (now - full_ts).total_seconds()

                if diff > THRESHOLD_SECONDS:
                    send_alert(source, full_ts.strftime("%H:%M:%S"))
                else:
                    print(f"✅ {source} OK. Last seen {int(diff)} sec ago.")
            else:
                send_alert(source, "No entry today")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"❌ Error checking heartbeats: {e}")


if __name__ == "__main__":
    while True:
        check_heartbeats()
        time.sleep(CHECK_INTERVAL)
