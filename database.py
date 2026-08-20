import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'crowdsafe.db')


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT    NOT NULL,
            zone        TEXT    NOT NULL,
            risk_score  INTEGER NOT NULL,
            message_en  TEXT    NOT NULL,
            message_hi  TEXT    NOT NULL,
            recommendation TEXT NOT NULL,
            level       TEXT    NOT NULL
        )
    ''')
    conn.commit()
    conn.close()


def insert_alert(zone, risk_score, message_en, message_hi, recommendation, level):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    timestamp = datetime.now().isoformat(timespec='seconds')
    c.execute(
        'INSERT INTO alerts (timestamp, zone, risk_score, message_en, message_hi, recommendation, level) '
        'VALUES (?, ?, ?, ?, ?, ?, ?)',
        (timestamp, zone, risk_score, message_en, message_hi, recommendation, level)
    )
    conn.commit()
    alert_id = c.lastrowid
    conn.close()
    return alert_id, timestamp


def get_recent_alerts(limit=60):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM alerts ORDER BY id DESC LIMIT ?', (limit,))
    rows = c.fetchall()
    conn.close()
    return [
        {
            'id': r[0], 'timestamp': r[1], 'zone': r[2],
            'risk_score': r[3], 'message_en': r[4],
            'message_hi': r[5], 'recommendation': r[6], 'level': r[7]
        }
        for r in rows
    ]
