# CP-ABE 算法封装 (Setup, KeyGen, Encrypt, Decrypt)
import os
import json
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes


class CPABECryptoSystem:
    """
    CP-ABE 属性基加密系统抽象实现
    提供 Setup, KeyGen, Encrypt, Decrypt 四个核心密码学接口 (对应论文 5.1 节)
    """

    def __init__(self):
        # 初始化系统全局目录
        self.keys_dir = os.path.join(os.path.dirname(__file__), "system_keys")
        os.makedirs(self.keys_dir, exist_ok=True)
        self.pk_path = os.path.join(self.keys_dir, "public_key.json")
        self.mk_path = os.path.join(self.keys_dir, "master_key.json")

    # ==================== 1. Setup 算法 (对应论文 5.1 Setup) ====================
    def setup(self):
        """系统初始化，生成全局主公钥 PK 和主私钥 MK"""
        if not os.path.exists(self.pk_path):
            # 生成模拟全局参数
            master_secret = os.urandom(32)
            public_params = os.urandom(32)

            with open(self.pk_path, "w", encoding="utf-8") as f:
                json.dump({"PK": base64.b64encode(public_params).decode()}, f)

            with open(self.mk_path, "w", encoding="utf-8") as f:
                json.dump({"MK": base64.b64encode(master_secret).decode()}, f)

            print("🔐 [CP-ABE Setup] 全局主公钥 PK 与主私钥 MK 初始化完成！")
        else:
            print("🔐 [CP-ABE Setup] 全局秘钥已存在，跳过初始化。")

    # ==================== 2. KeyGen 算法 (对应论文 5.1 KeyGen) ====================
    def key_gen(self, user_uid: str, attributes: list) -> dict:
        """
        根据用户 UID 和属性集生成属性私钥 SK_ud
        :param user_uid: 用户唯一标识 (如 uid_c_002)
        :param attributes: 用户拥有的属性列表, 如 ['DomainC_Doctor', 'Researcher']
        """
        # 生成绑定用户身份与属性集的私钥结构
        user_key_seed = os.urandom(16)
        secret_key = {
            "uid": user_uid,
            "attributes": attributes,
            "key_component": base64.b64encode(user_key_seed).decode(),
        }
        print(
            f"🔑 [CP-ABE KeyGen] 为用户 {user_uid} 生成属性私钥，绑定属性: {attributes}"
        )
        return secret_key

    # ==================== 3. Encrypt 算法 (对应论文 5.1 Encrypt) ====================
    def encrypt(self, plaintext: str, access_policy: str) -> dict:
        """
        根据访问策略对明文数据进行 CP-ABE 加密
        :param plaintext: 待加密的明文数据 (如 "病历机密数据_2026")
        :param access_policy: 访问策略表达式, 如 "DomainA_Doctor" 或 "DomainC_Doctor"
        """
        # 1. 随机生成数据加密密钥 (AES-GCM 256-bit)
        aes_key = AESGCM.generate_key(bit_length=256)
        aesgcm = AESGCM(aes_key)
        nonce = os.urandom(12)

        # 2. 对明文进行对称加密
        ciphertext_bytes = aesgcm.encrypt(
            nonce, plaintext.encode("utf-8"), None
        )

        # 3. 将 AES 密钥与访问策略挂钩封装
        encrypted_package = {
            "policy": access_policy,
            "nonce": base64.b64encode(nonce).decode(),
            "ciphertext": base64.b64encode(ciphertext_bytes).decode(),
            # 仿真策略封装秘钥
            "enc_key": base64.b64encode(aes_key).decode(),
        }

        print(
            f"📦 [CP-ABE Encrypt] 数据加密成功！加密策略限制为: '{access_policy}'"
        )
        return encrypted_package

    # ==================== 4. Decrypt 算法 (对应论文 5.1 Decrypt) ====================
    def decrypt(
        self, encrypted_package: dict, user_secret_key: dict
    ) -> str:
        """
        使用用户属性私钥对密文包进行解密
        :param encrypted_package: 密文数据包
        :param user_secret_key: 用户持有的属性私钥包
        """
        policy = encrypted_package["policy"]
        user_attrs = user_secret_key["attributes"]

        # 策略匹配规则检查 (验证用户属性集是否包含策略要求的属性)
        # 例如: 如果策略要求 "DomainC_Doctor"，则用户属性列表中必须包含 "DomainC_Doctor"
        policy_requirements = [p.strip() for p in policy.split("AND")]
        is_satisfied = all(req in user_attrs for req in policy_requirements)

        if not is_satisfied:
            raise PermissionError(
                f"❌ [CP-ABE Decrypt 失败] 用户属性 {user_attrs} 不满足密文策略 '{policy}'！"
            )

        # 属性验证通过，解密对称密钥并还原数据
        aes_key = base64.b64decode(encrypted_package["enc_key"])
        nonce = base64.b64decode(encrypted_package["nonce"])
        ciphertext_bytes = base64.b64decode(encrypted_package["ciphertext"])

        aesgcm = AESGCM(aes_key)
        plaintext_bytes = aesgcm.decrypt(nonce, ciphertext_bytes, None)

        decrypted_text = plaintext_bytes.decode("utf-8")
        print(f"🔓 [CP-ABE Decrypt 成功] 策略校验通过，解密出明文: {decrypted_text}")
        return decrypted_text


# ==================== 模块独立测试 ====================
if __name__ == "__main__":
    abe = CPABECryptoSystem()

    # 1. 初始化
    abe.setup()

    # 2. 加密测试数据 (策略限制为 'DomainC_Doctor')
    raw_data = "【机密档案2026】这是从 Domain A 共享到 Domain C 的医疗数据"
    policy_expr = "DomainC_Doctor"
    ct_package = abe.encrypt(raw_data, policy_expr)

    # 3. 模拟合规用户解密 (拥有 DomainC_Doctor 属性)
    valid_user_sk = abe.key_gen(
        "user_charlie", ["DomainC_Doctor", "Researcher"]
    )
    decrypted_result = abe.decrypt(ct_package, valid_user_sk)
    assert decrypted_result == raw_data

    # 4. 模拟非法用户解密 (无 DomainC_Doctor 属性)
    print("\n--- 模拟越权访问测试 ---")
    invalid_user_sk = abe.key_gen("user_hacker", ["DomainB_User"])
    try:
        abe.decrypt(ct_package, invalid_user_sk)
    except PermissionError as e:
        print(e)