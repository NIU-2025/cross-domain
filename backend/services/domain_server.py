import os
import sys
import traceback
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS

# 引入项目各层模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import database
from chain_client import BlockchainClient
from crypto.abe_core import CPABECryptoSystem

app = Flask(__name__)
CORS(app)

# 1. 初始化 CP-ABE 密码学系统
abe_crypto = CPABECryptoSystem()
abe_crypto.setup()

# 2. CSP 云存储服务的 HTTP 接口地址
CSP_UPLOAD_URL = "http://127.0.0.1:8000/api/csp/upload"
CSP_DOWNLOAD_URL = "http://127.0.0.1:8000/api/csp/download"


def get_blockchain_client_for_domain(domain_name: str) -> BlockchainClient:
    """辅助函数：根据不同的管理域，自动加载该域 DS 的钱包私钥，返回区块链客户端"""
    if domain_name not in config.DOMAIN_CONFIG:
        raise ValueError(f"未知的管理域: {domain_name}")
    private_key = config.DOMAIN_CONFIG[domain_name]["private_key"]
    return BlockchainClient(private_key)


# ==================== 1. Domain A: 数据加密上传与创世根授权 ====================
@app.route("/api/domain/share", methods=["POST"])
def share_data():
    """
    Data Owner (DO) 发起数据共享:
    CP-ABE 加密 -> 上传 CSP -> 智能合约 mintRootToken
    """
    try:
        data = request.json or {}
        domain_name = data.get("domain_name", "Domain_A")
        filename = data.get("filename", "机密档案.txt")
        plaintext = data.get("plaintext")
        policy = data.get("policy", "DomainC_Doctor")
        receiver_address = data.get("receiver_address")  # 接收方 (如 DS_B 的地址)
        duration_seconds = int(data.get("duration_seconds", 86400))  # 默认有效 1 天

        if not plaintext or not receiver_address:
            return jsonify({"success": False, "message": "明文数据和接收方钱包地址不能为空"}), 400

        # 1.1 使用 CP-ABE 加密明文数据
        encrypted_package = abe_crypto.encrypt(plaintext, policy)

        # 1.2 将密文数据上传到 CSP 云存储服务
        csp_resp = requests.post(
            CSP_UPLOAD_URL,
            json={"filename": filename, "encrypted_package": encrypted_package},
            timeout=5
        ).json()

        if not csp_resp.get("success"):
            return jsonify({"success": False, "message": f"CSP 存储失败: {csp_resp.get('message')}"}), 500

        data_id = csp_resp["data_id"]

        # 1.3 调用区块链合约 mintRootToken 生成根 Token
        chain_client = get_blockchain_client_for_domain(domain_name)
        root_hash = chain_client.mint_root_token(data_id, receiver_address, policy, duration_seconds)

        return jsonify({
            "success": True,
            "data_id": data_id,
            "root_hash": root_hash,
            "message": "🎉 数据加密上传及链上根 Token 铸造成功！"
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500


# ==================== 2. Domain B: 跨域级联委托授权 ====================
@app.route("/api/domain/delegate", methods=["POST"])
def delegate_data():
    """
    Domain B (DS_B) 接受父 Token，向 Domain C 进行二次跨域委托:
    智能合约 delegateToken
    """
    try:
        data = request.json or {}
        domain_name = data.get("domain_name", "Domain_B")
        parent_hash = data.get("parent_hash") or data.get("parent_block_hash")
        receiver_address = data.get("receiver_address")  # 接收方 (如 DU_C 的地址)
        derived_policy = data.get("derived_policy", "DomainC_Doctor")
        duration_seconds = int(data.get("duration_seconds", 43200))  # 缩短为 12 小时

        if not parent_hash or not receiver_address:
            return jsonify({"success": False, "message": "父 Token Hash 和接收方地址不能为空"}), 400

        # 调用区块链合约 delegateToken
        chain_client = get_blockchain_client_for_domain(domain_name)
        child_hash = chain_client.delegate_token(parent_hash, receiver_address, derived_policy, duration_seconds)

        return jsonify({
            "success": True,
            "child_hash": child_hash,
            "message": "🔗 跨域委托授权成功！"
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500


# ==================== 3. Domain C: 链上合规校验与 CP-ABE 解密 ====================
@app.route("/api/domain/access", methods=["POST"])
def access_data():
    """
    Data User (DU) 发起访问:
    链上 verifyChain 校验 -> 从 CSP 下载密文 -> 匹配数据库属性 -> CP-ABE 本地解密
    """
    try:
        data = request.json or {}
        wallet_address = data.get("wallet_address")
        # 💡 强力兼容：获取 token_hash, block_hash, child_hash 等所有前端可能性
        token_hash = data.get("token_hash") or data.get("block_hash") or data.get("child_hash") or data.get("root_hash")
        data_id = data.get("data_id")

        print(f"📥 [数据访问请求] 钱包: {wallet_address} | Hash: {token_hash} | DataID: {data_id}")

        if not wallet_address or not token_hash or not data_id:
            return jsonify({
                "success": False,
                "message": f"钱包地址、Token Hash 和 Data ID 不能为空 (收到: wallet={bool(wallet_address)}, hash={bool(token_hash)}, data_id={bool(data_id)})"
            }), 400

        # 3.1 查询数据库获取用户身份及 CP-ABE 属性集
        user_info = database.get_user_by_wallet(wallet_address)
        if not user_info:
            return jsonify({"success": False, "message": f"未找到钱包地址 {wallet_address} 对应的注册用户"}), 404

        # 3.2 【控制面】调用智能合约校验委托链状态 (未过期、未撤销、Hash链完整)
        chain_client = get_blockchain_client_for_domain("Domain_C")
        is_valid = chain_client.verify_chain(token_hash)

        if not is_valid:
            return jsonify({
                "success": False,
                "message": "❌ 控制面拦截：该委托链校验失败！Token 可能已被主动撤销或已过期。"
            }), 403

        # 3.3 【数据面】从 CSP 云服务下载密文文件
        csp_resp = requests.get(f"{CSP_DOWNLOAD_URL}/{data_id}", timeout=5).json()
        if not csp_resp.get("success"):
            return jsonify({"success": False, "message": f"密文下载失败: {csp_resp.get('message')}"}), 404

        encrypted_package = csp_resp["data"]["encrypted_package"]

        # 3.4 生成用户属性私钥，并尝试解密
        user_sk = abe_crypto.key_gen(user_info["user_uid"], user_info["attributes_list"])
        plaintext = abe_crypto.decrypt(encrypted_package, user_sk)

        return jsonify({
            "success": True,
            "plaintext": plaintext,
            "filename": csp_resp["data"]["filename"],
            "message": "🔓 链上校验通过，CP-ABE 属性解密成功！"
        })

    except PermissionError as pe:
        return jsonify({"success": False, "message": str(pe)}), 403
    except Exception as e:
        traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500


# ==================== 4. 撤销管理 (Active Revocation) ====================
@app.route("/api/domain/revoke", methods=["POST"])
def revoke_token():
    """多域匹配撤销：依次使用 Domain_B 和 Domain_A 的私钥身份向链上提交撤销交易"""
    try:
        data = request.json or {}
        token_hash = data.get("token_hash") or data.get("block_hash") or data.get("revoke_hash")

        if not token_hash:
            return jsonify({"success": False, "message": "Token Hash 不能为空"}), 400

        revoked_success = False
        last_error = ""

        # 尝试 Domain_B (子 Token 签发者) 与 Domain_A (根 Token 签发者)
        for domain_name in ["Domain_B", "Domain_A"]:
            try:
                client = get_blockchain_client_for_domain(domain_name)
                client.revoke_token(token_hash)
                revoked_success = True
                print(f"🚫 [链上撤销成功] 由 {domain_name} 身份成功提交并执行撤销交易！")
                break
            except Exception as e:
                last_error = str(e)
                continue

        if revoked_success:
            return jsonify({
                "success": True,
                "message": f"🚫 Token (0x{token_hash[-8:]}) 已在链上被成功撤销！"
            })
        else:
            return jsonify({
                "success": False,
                "message": f"❌ 撤销失败：当前所有域私钥均不是该 Token 的签发者，或该 Token 已经失效。详细: {last_error}"
            }), 400

    except Exception as e:
        traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500


# ==================== 5. 追溯审计 (Backward Traceability) ====================
@app.route("/api/domain/trace", methods=["POST"])
def trace_token():
    """沿 parentHash 追溯授权链路"""
    try:
        data = request.json or {}
        token_hash = data.get("token_hash") or data.get("block_hash") or data.get("trace_hash")

        if not token_hash:
            return jsonify({"success": False, "message": "Token Hash 不能为空"}), 400

        chain_client = get_blockchain_client_for_domain("Domain_A")
        path = chain_client.trace_chain(token_hash)

        return jsonify({
            "success": True,
            "trace_path": path,
            "message": "🕵️ 链路追溯完成"
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500


if __name__ == "__main__":
    print("🚀 [多域交互服务中心] 正在启动，挂载端口: 5000 ...")
    app.run(host="0.0.0.0", port=5000, debug=False)