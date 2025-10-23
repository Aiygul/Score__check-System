# db.py
import mysql.connector.pooling
from flask import current_app, g

POOL = mysql.connector.pooling.MySQLConnectionPool(
    pool_name="score_pool",
    pool_size=10,
    **{
        "user": "root",
        "password": "020709",
        "host": "127.0.0.1",
        "port": 3305,
        "database": "score_db",
        "charset": "utf8mb4",
        "collation": "utf8mb4_general_ci"
    }
)

def get_conn():
    """从池子里拿一条连接"""
    return POOL.get_connection()