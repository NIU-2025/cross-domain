import os

# ==================== 1. 本地 MySQL 数据库配置 ====================
MYSQL_HOST = "localhost"
MYSQL_PORT = 3306
MYSQL_USER = "root"
MYSQL_PASS = "123456"
MYSQL_DB = "cross_domain_db"

# ==================== 2. 区块链 (Ganache) 配置 ====================
GANACHE_URL = "http://127.0.0.1:7545"

# ⚠️ 请替换为你在 Remix 中部署成功的 DelegationChain 合约地址
CONTRACT_ADDRESS = "0x342a9A2812f7faA50275B2f84d02Cf0A315a3AA0"

# ABI 文件的相对路径
ABI_FILE_PATH = os.path.join(
    os.path.dirname(__file__), "../contracts/DelegationChain_ABI.json"
)

# ==================== 3. 域私钥与网络端口映射 ====================
# 这里存放 Ganache 中各个账号的私钥（用于模拟不同域服务器 DS 发起链上交易）
# ⚠️ 请将下面的私钥替换为你 Ganache 中真实的 Private Key
DOMAIN_CONFIG = {
    "Domain_A": {
        "port": 5001,
        "ds_address": "0x475F2eB59F6f5D0499ECb835EBf7614fF6607f73",  # Account 1 地址
        "private_key": "0xeb97157df2445ca350902a72f46e85fe6f93edfa42de7933aced04fc0465a1cf",  # Account 1 私钥
    },
    "Domain_B": {
        "port": 5002,
        "ds_address": "0x212EBee98bfeD630c3E5e1a9040154c239ED3e95",  # Account 2 地址
        "private_key": "0x0417234b12f33682a2b41f510ca5bfc458d6822b7d4d4a38089ee2dc43102ea1",  # Account 2 私钥
    },
    "Domain_C": {
        "port": 5003,
        "ds_address": "0x16f42132247b305aC55bF08b57Ba548dc972ff6F",  # Account 3 地址
        "private_key": "0x1f21e41944cc3775ffb24bc288f7a044e8c960c5a515d6468a4448e2289532be",  # Account 3 私钥
    },
}

# 存储加密文件的本地存储路径
STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage/encrypted_files")
os.makedirs(STORAGE_DIR, exist_ok=True)
