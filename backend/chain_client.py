import json
import traceback
from web3 import Web3
from web3.logs import DISCARD
import config


class BlockchainClient:
    """
    区块链交互客户端 (封装 Web3.py)
    提供与 DelegationChain 智能合约交互的核心接口
    """

    def __init__(self, private_key: str):
        # 1. 连接 Ganache
        self.w3 = Web3(Web3.HTTPProvider(config.GANACHE_URL))
        if not self.w3.is_connected():
            raise ConnectionError(f"❌ 无法连接到 Ganache 网络: {config.GANACHE_URL}")

        # 规范私钥格式
        if not private_key.startswith("0x"):
            private_key = "0x" + private_key

        # 2. 绑定当前操作实体的钱包私钥和地址
        self.account = self.w3.eth.account.from_key(private_key)
        self.address = self.account.address

        # 3. 校验合约地址上是否存在智能合约代码
        checksum_contract_addr = Web3.to_checksum_address(config.CONTRACT_ADDRESS)
        contract_code = self.w3.eth.get_code(checksum_contract_addr)
        if contract_code == b"" or contract_code == bytes.fromhex(""):
            raise ValueError(
                f"❌ 地址 {config.CONTRACT_ADDRESS} 上没有检测到智能合约代码！请检查 config.py 的 CONTRACT_ADDRESS。"
            )

        # 4. 加载合约 ABI 并实例化合约
        with open(config.ABI_FILE_PATH, "r", encoding="utf-8") as f:
            abi_data = json.load(f)
            if isinstance(abi_data, dict) and "abi" in abi_data:
                contract_abi = abi_data["abi"]
            else:
                contract_abi = abi_data

        self.contract = self.w3.eth.contract(
            address=checksum_contract_addr,
            abi=contract_abi
        )

    def _send_transaction(self, func_call):
        """通用私有方法：构造、签名并发送链上交易"""
        try:
            chain_id = self.w3.eth.chain_id
            nonce = self.w3.eth.get_transaction_count(self.address)

            tx = func_call.build_transaction({
                "from": self.address,
                "nonce": nonce,
                "gas": 3000000,
                "gasPrice": self.w3.to_wei("20", "gwei"),
                "chainId": chain_id
            })

            signed_tx = self.w3.eth.account.sign_transaction(tx, private_key=self.account.key)
            tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

            if receipt.status == 0:
                raise Exception(
                    f"❌ 链上交易在 EVM 中执行失败 (Revert)！请检查发送方 {self.address} 是否有权限。"
                )

            return receipt
        except Exception as e:
            print(f"❌ 链上交易发送异常: {e}")
            traceback.print_exc()
            raise e

    # ---------------- 1. Chain Setup: 铸造根 Token ----------------
    def mint_root_token(self, data_id: str, receiver_address: str, policy: str, duration_seconds: int) -> str:
        """源数据域 DO/DS 在链上发起初始共享，生成创世 Root Token"""
        receiver = Web3.to_checksum_address(receiver_address)
        receipt = self._send_transaction(
            self.contract.functions.mintRootToken(data_id, receiver, policy, duration_seconds)
        )

        try:
            logs = self.contract.events.RootTokenMinted().process_receipt(receipt, errors=DISCARD)
            if logs and len(logs) > 0:
                root_hash = logs[0]["args"]["tokenHash"].hex()
                print(f"🎉 [Root Token 铸造成功] Token Hash: 0x{root_hash}")
                return f"0x{root_hash}"
        except Exception as parse_err:
            print(f"⚠️ 事件解析跳过，尝试底线提取: {parse_err}")

        if receipt.logs and len(receipt.logs) > 0:
            token_hash_bytes = receipt.logs[0]["topics"][1]
            root_hash = token_hash_bytes.hex()
            print(f"🎉 [Root Token 铸造成功 (Topic 提取)] Token Hash: 0x{root_hash}")
            return f"0x{root_hash}"

        raise Exception("❌ 链上交易成功提交，但未捕获到事件日志。")

    # ---------------- 2. TokenGen: 跨域级联委托 ----------------
    def delegate_token(self, parent_hash: str, receiver_address: str, derived_policy: str, duration_seconds: int) -> str:
        """跨域传递授权，生成挂载 Parent Hash 的子 Token"""
        parent_bytes = bytes.fromhex(parent_hash.replace("0x", ""))
        receiver = Web3.to_checksum_address(receiver_address)
        receipt = self._send_transaction(
            self.contract.functions.delegateToken(parent_bytes, receiver, derived_policy, duration_seconds)
        )

        try:
            logs = self.contract.events.TokenDelegated().process_receipt(receipt, errors=DISCARD)
            if logs and len(logs) > 0:
                child_hash = logs[0]["args"]["tokenHash"].hex()
                print(f"🔗 [跨域委托成功] Child Token Hash: 0x{child_hash}")
                return f"0x{child_hash}"
        except Exception as parse_err:
            print(f"⚠️ 事件解析跳过，尝试底线提取: {parse_err}")

        if receipt.logs and len(receipt.logs) > 0:
            token_hash_bytes = receipt.logs[0]["topics"][1]
            child_hash = token_hash_bytes.hex()
            print(f"🔗 [跨域委托成功 (Topic 提取)] Child Token Hash: 0x{child_hash}")
            return f"0x{child_hash}"

        raise Exception("❌ 委托交易提交成功，但未能捕获到事件日志。")

    # ---------------- 3. Decrypt Phase 1: 控制面链上验证 ----------------
    def verify_chain(self, token_hash: str) -> bool:
        """递归验证委托链上所有节点是否未过期、未撤销、合法存在"""
        token_bytes = bytes.fromhex(token_hash.replace("0x", ""))
        is_valid = self.contract.functions.verifyChain(token_bytes).call()
        status_msg = "✅ 链上委托链合规有效" if is_valid else "❌ 链上校验失败（已撤销或已过期）"
        print(f"🔍 [控制面校验] {status_msg}")
        return is_valid

    # ---------------- 4. Active Revocation: 链上主动撤销 ----------------
    def revoke_token(self, token_hash: str):
        """签发者主动撤销指定 Token"""
        token_bytes = bytes.fromhex(token_hash.replace("0x", ""))
        self._send_transaction(self.contract.functions.revokeToken(token_bytes))
        print(f"🚫 [链上主动撤销成功] Token 0x{token_hash[-8:]} 已被标记为无效！")

    # ---------------- 5. Traceable Auditing: 后向追溯 ----------------
    def trace_chain(self, token_hash: str) -> list:
        """沿 parentHash 回溯完整的授权路径"""
        token_bytes = bytes.fromhex(token_hash.replace("0x", ""))
        raw_path = self.contract.functions.traceChain(token_bytes).call()
        hex_path = [f"0x{b.hex()}" for b in raw_path]
        print(f"🕵️ [链上溯源结果] (终端 -> 根节点): {hex_path}")
        return hex_path