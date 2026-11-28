# MySQL 数据库连接与数据操作逻辑
import pymysql
from pymysql.cursors import DictCursor
import config


def get_db_connection():
    """建立并返回 MySQL 数据库连接"""
    connection = pymysql.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASS,
        database=config.MYSQL_DB,
        charset="utf8mb4",
        cursorclass=DictCursor,  # 查询结果直接返回字典形式，方便操作
    )
    return connection


def get_user_by_wallet(wallet_address: str):
    """根据 MetaMask 钱包地址查询用户信息及 CP-ABE 属性集"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = "SELECT * FROM users WHERE LOWER(wallet_address) = LOWER(%s)"
            cursor.execute(sql, (wallet_address,))
            user = cursor.fetchone()
            if user and user.get("abe_attributes"):
                # 将数据库存储的逗号分隔字符串转化为列表格式，如 ['DomainC_Doctor', 'Researcher']
                user["attributes_list"] = [
                    attr.strip() for attr in user["abe_attributes"].split(",")
                ]
            return user
    finally:
        conn.close()


def get_domain_info(domain_name: str):
    """查询特定域的配置信息"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = "SELECT * FROM domains WHERE domain_name = %s"
            cursor.execute(sql, (domain_name,))
            return cursor.fetchone()
    finally:
        conn.close()


# ==================== 测试数据库连接 ====================
if __name__ == "__main__":
    try:
        conn = get_db_connection()
        print("✅ MySQL 数据库连接成功！")
        conn.close()
    except Exception as e:
        print(f"❌ 数据库连接失败，请检查 MySQL 服务及密码: {e}")