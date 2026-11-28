import os
import json
import uuid
import sys
from flask import Flask, request, jsonify
from flask_cors import CORS

# 引入全局配置
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

app = Flask(__name__)
CORS(app)  # 允许跨域请求


@app.route("/api/csp/upload", methods=["POST"])
def upload_ciphertext():
    """
    Data Owner (DO) 上传密文数据包到 CSP
    :return: 存储生成的唯一 data_id (形如 file_uuid)
    """
    data = request.json
    encrypted_package = data.get("encrypted_package")
    filename = data.get("filename", "unknown.dat")

    if not encrypted_package:
        return jsonify({"success": False, "message": "密文数据包不能为空"}), 400

    # 生成全局唯一的 Data ID (模拟 IPFS CID 或云存储主键)
    data_id = f"data_{uuid.uuid4().hex[:12]}"
    file_path = os.path.join(config.STORAGE_DIR, f"{data_id}.json")

    # 存储密文文件
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "data_id": data_id,
                "filename": filename,
                "encrypted_package": encrypted_package,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(
        f"☁️ [CSP 云存储] 接收并存储新密文文件: {filename}, 分配 Data ID: {data_id}"
    )
    return jsonify(
        {
            "success": True,
            "data_id": data_id,
            "message": "密文已成功存储至 CSP 云服务器",
        }
    )


@app.route("/api/csp/download/<data_id>", methods=["GET"])
def download_ciphertext(data_id):
    """
    Data User (DU) 从 CSP 下载指定 data_id 的密文数据包
    """
    file_path = os.path.join(config.STORAGE_DIR, f"{data_id}.json")

    if not os.path.exists(file_path):
        return jsonify({"success": False, "message": "CSP 中未找到指定的数据文件"}), 404

    with open(file_path, "r", encoding="utf-8") as f:
        file_content = json.load(f)

    print(f"☁️ [CSP 云存储] 响应下载请求，发送 Data ID: {data_id} 密文数据包")
    return jsonify({"success": True, "data": file_content})


if __name__ == "__main__":
    print("🚀 [CSP 云服务器] 正在启动，挂载端口: 8000 ...")
    app.run(host="0.0.0.0", port=8000, debug=False)