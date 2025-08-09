import sqlite3
import threading, os, json
from pathlib import Path

class DB:
    def __init__(self, path='data.db'):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._create_tables()

    def _create_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS standard_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE,
                    added_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS premium_keys (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE,
                    added_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    product TEXT,
                    price INTEGER,
                    status TEXT DEFAULT 'pending',
                    file TEXT,
                    key TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS info (k TEXT PRIMARY KEY, v TEXT)""")
            self.conn.commit()

    def init_defaults(self, admin_id='0'):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("INSERT OR IGNORE INTO info(k,v) VALUES(?,?)", ('info_text', self._default_info_text()))
            cur.execute("INSERT OR IGNORE INTO info(k,v) VALUES(?,?)", ('instr_standard', self._default_instr_standard()))
            cur.execute("INSERT OR IGNORE INTO info(k,v) VALUES(?,?)", ('instr_premium', self._default_instr_premium()))
            cur.execute("INSERT OR IGNORE INTO info(k,v) VALUES(?,?)", ('admin_id', str(admin_id)))
            self.conn.commit()
            # seed standard files from assets/
            assets = Path('assets')
            if assets.exists():
                for p in assets.iterdir():
                    if p.is_file() and str(p).endswith('.conf'):
                        cur.execute("INSERT OR IGNORE INTO standard_files(path) VALUES(?)", (str(p),))
            # seed premium keys from assets/premium_keys.txt
            pk = assets / 'premium_keys.txt'
            if pk.exists():
                for line in pk.read_text(encoding='utf-8').splitlines():
                    line=line.strip()
                    if line:
                        cur.execute("INSERT OR IGNORE INTO premium_keys(key) VALUES(?)", (line,))
            self.conn.commit()

    def _default_info_text(self):
        return ("🔒 О нашем VPN\n\n"
                "В современных реалиях РКН активно блокирует большинство VPN-сервисов. Мы предлагаем проверенные рабочие варианты.\n\n"
                "Доступные тарифы:\n"
                "— INFUTURE Standard — 1099₽ (WireGuard)\n"
                "— INFUTURE Premium — 2350₽ (VLESS, рекомендовано)")


    def _default_instr_standard(self):
        return ("🔧 Инструкция (Standard - WireGuard):\n"
                "1. Скачайте приложение WireGuard на устройство.\n"
                "2. В приложении нажмите '+', выберите 'Импорт из файла' и загрузите полученный .conf.\n"
                "3. Включите профиль — готово.")

    def _default_instr_premium(self):
        return ("🔧 Инструкция (Premium - VLESS):\n"
                "Вариант 1 — Karing (рекомендуем): скачайте приложение Karing и импортируйте ключ через 'Импорт из буфера обмена'.\n"
                "Вариант 2 — V2rayTun: можно использовать как запасной вариант.")


    # Info/instructions getters
    def get_info_text(self):
        cur = self.conn.cursor()
        cur.execute("SELECT v FROM info WHERE k='info_text'")
        return cur.fetchone()[0]

    def get_instruction_text(self, which):
        cur = self.conn.cursor()
        if which=='standard':
            cur.execute("SELECT v FROM info WHERE k='instr_standard'")
        else:
            cur.execute("SELECT v FROM info WHERE k='instr_premium'")
        row = cur.fetchone()
        return row[0] if row else ''

    def create_order(self, user_id, product, price):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("INSERT INTO orders(user_id,product,price) VALUES(?,?,?)", (user_id,product,price))
            self.conn.commit()
            return cur.lastrowid

    def get_order(self, order_id):
        cur = self.conn.cursor()
        cur.execute("SELECT id,user_id,product,price,status,file,key FROM orders WHERE id=?", (order_id,))
        r = cur.fetchone()
        if not r:
            return None
        return {'id':r[0],'user_id':r[1],'product':r[2],'price':r[3],'status':r[4],'file':r[5],'key':r[6]}

    def mark_order_paid(self, order_id, payment_method=''):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("UPDATE orders SET status='paid' WHERE id=?", (order_id,))
            self.conn.commit()

    def mark_order_done(self, order_id, file=None, key=None):
        with self._lock:
            cur = self.conn.cursor()
            if file:
                cur.execute("UPDATE orders SET status='done', file=? WHERE id=?", (file, order_id))
            if key:
                cur.execute("UPDATE orders SET status='done', key=? WHERE id=?", (key, order_id))
            self.conn.commit()

    def pop_standard_file(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT id,path FROM standard_files ORDER BY id LIMIT 1")
            r = cur.fetchone()
            if not r:
                return None
            cur.execute("DELETE FROM standard_files WHERE id=?", (r[0],))
            self.conn.commit()
            return {'id':r[0],'path':r[1]}

    def pop_premium_key(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT id,key FROM premium_keys ORDER BY id LIMIT 1")
            r = cur.fetchone()
            if not r:
                return None
            cur.execute("DELETE FROM premium_keys WHERE id=?", (r[0],))
            self.conn.commit()
            return {'id':r[0],'key':r[1]}

    def add_standard_file(self, path):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("INSERT OR IGNORE INTO standard_files(path) VALUES(?)", (path,))
            self.conn.commit()

    def add_premium_key(self, key):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("INSERT OR IGNORE INTO premium_keys(key) VALUES(?)", (key,))
            self.conn.commit()

    def list_standard_files(self):
        cur = self.conn.cursor()
        cur.execute("SELECT id,path FROM standard_files")
        return cur.fetchall()

    def list_premium_keys(self):
        cur = self.conn.cursor()
        cur.execute("SELECT id,key FROM premium_keys")
        return cur.fetchall()

    def get_orders_by_user(self, user_id):
        cur = self.conn.cursor()
        cur.execute("SELECT id,product,status FROM orders WHERE user_id=? ORDER BY id DESC", (user_id,))
        rows = cur.fetchall()
        return [{'id':r[0],'product':r[1],'status':r[2]} for r in rows]

    def count_orders(self):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM orders")
        return cur.fetchone()[0]

    def get_admin_id(self):
        cur = self.conn.cursor()
        cur.execute("SELECT v FROM info WHERE k='admin_id' LIMIT 1")
        row = cur.fetchone()
        return row[0] if row else '0'
