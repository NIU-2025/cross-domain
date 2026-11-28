
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

contract DelegationChain {

    // ==================== Token 数据结构 ====================

    struct Token {
        string dataId;
        address issuer;
        address receiver;
        string policy;
        uint256 expiry;
        bytes32 parentHash;
        bytes32 rootHash;
        uint256 timestamp;
        bool isValid;
    }

    // TokenHash => Token
    // 保持原 ABI 中 Tokens(bytes32) 的接口
    mapping(bytes32 => Token) public Tokens;

    // Token 生成计数器，保证 Hash 唯一性
    uint256 private tokenNonce;

    // ==================== 事件定义 ====================

    event RootTokenMinted(
        bytes32 indexed tokenHash,
        string dataId,
        address indexed issuer
    );

    event TokenDelegated(
        bytes32 indexed tokenHash,
        bytes32 indexed parentHash,
        address indexed receiver
    );

    event TokenRevoked(
        bytes32 indexed tokenHash,
        address indexed revoker
    );

    // ==================== 1. 铸造根 Token ====================

    function mintRootToken(
        string calldata _dataId,
        address _receiver,
        string calldata _policy,
        uint256 _durationInSeconds
    ) external returns (bytes32) {

        require(
            _receiver != address(0),
            "Invalid receiver"
        );

        require(
            _durationInSeconds > 0,
            "Invalid duration"
        );

        uint256 expiry =
            block.timestamp + _durationInSeconds;

        uint256 currentNonce = tokenNonce;
        tokenNonce++;

        bytes32 tokenHash = keccak256(
            abi.encode(
                block.chainid,
                address(this),
                _dataId,
                msg.sender,
                _receiver,
                _policy,
                expiry,
                block.timestamp,
                currentNonce
            )
        );

        Tokens[tokenHash] = Token({
            dataId: _dataId,
            issuer: msg.sender,
            receiver: _receiver,
            policy: _policy,
            expiry: expiry,
            parentHash: bytes32(0),
            rootHash: tokenHash,
            timestamp: block.timestamp,
            isValid: true
        });

        emit RootTokenMinted(
            tokenHash,
            _dataId,
            msg.sender
        );

        return tokenHash;
    }

    // ==================== 2. 跨域二次委托 ====================

    function delegateToken(
        bytes32 _parentHash,
        address _receiver,
        string calldata _derivedPolicy,
        uint256 _durationInSeconds
    ) external returns (bytes32) {

        require(
            Tokens[_parentHash].issuer != address(0),
            "Parent token not found"
        );

        require(
            verifyChain(_parentHash),
            "Parent chain is invalid"
        );

        Token storage parent = Tokens[_parentHash];

        // 只有父 Token 的接收方可以继续委托
        require(
            msg.sender == parent.receiver,
            "Only parent receiver can delegate"
        );

        require(
            _receiver != address(0),
            "Invalid receiver"
        );

        require(
            _durationInSeconds > 0,
            "Invalid duration"
        );

        uint256 requestedExpiry =
            block.timestamp + _durationInSeconds;

        // 子 Token 不能超过父 Token 的有效期
        uint256 expiry = requestedExpiry;

        if (expiry > parent.expiry) {
            expiry = parent.expiry;
        }

        uint256 currentNonce = tokenNonce;
        tokenNonce++;

        bytes32 tokenHash = keccak256(
            abi.encode(
                block.chainid,
                address(this),
                _parentHash,
                msg.sender,
                _receiver,
                _derivedPolicy,
                expiry,
                block.timestamp,
                currentNonce
            )
        );

        Tokens[tokenHash] = Token({
            dataId: parent.dataId,
            issuer: msg.sender,
            receiver: _receiver,
            policy: _derivedPolicy,
            expiry: expiry,
            parentHash: _parentHash,
            rootHash: parent.rootHash,
            timestamp: block.timestamp,
            isValid: true
        });

        emit TokenDelegated(
            tokenHash,
            _parentHash,
            _receiver
        );

        return tokenHash;
    }

    // ==================== 3. 撤销 Token ====================

    function revokeToken(
        bytes32 _TokenHash
    ) external {

        require(
            Tokens[_TokenHash].issuer != address(0),
            "Token does not exist"
        );

        Token storage token = Tokens[_TokenHash];

        // 只有 Token 的签发者可以撤销该 Token
        require(
            msg.sender == token.issuer,
            "Only issuer can revoke"
        );

        require(
            token.isValid,
            "Token already revoked"
        );

        token.isValid = false;

        emit TokenRevoked(
            _TokenHash,
            msg.sender
        );
    }

    // ==================== 4. 验证完整授权链 ====================

    function verifyChain(
        bytes32 _TokenHash
    ) public view returns (bool) {

        Token storage firstToken = Tokens[_TokenHash];

        if (firstToken.issuer == address(0)) {
            return false;
        }

        bytes32 expectedRootHash = firstToken.rootHash;

        bytes32 currentHash = _TokenHash;

        // 最多验证 64 层委托关系
        uint256 depth = 0;

        while (true) {

            if (depth >= 64) {
                return false;
            }

            Token storage current = Tokens[currentHash];

            // Token 必须存在、未撤销且未过期
            if (
                current.issuer == address(0) ||
                !current.isValid ||
                block.timestamp >= current.expiry
            ) {
                return false;
            }

            // 所有节点必须属于同一个根 Token
            if (current.rootHash != expectedRootHash) {
                return false;
            }

            // 到达根 Token
            if (current.parentHash == bytes32(0)) {

                return (
                    currentHash == expectedRootHash &&
                    current.rootHash == currentHash
                );
            }

            Token storage parent = Tokens[current.parentHash];

            if (parent.issuer == address(0)) {
                return false;
            }

            // 子 Token 的签发者必须是父 Token 的接收方
            if (current.issuer != parent.receiver) {
                return false;
            }

            // 子 Token 和父 Token 必须对应同一份数据
            if (
                keccak256(bytes(current.dataId)) !=
                keccak256(bytes(parent.dataId))
            ) {
                return false;
            }

            currentHash = current.parentHash;

            depth++;
        }

        return false;
    }

    // ==================== 5. 后向授权链追溯 ====================

    function traceChain(
        bytes32 _TokenHash
    ) external view returns (bytes32[] memory) {

        if (Tokens[_TokenHash].issuer == address(0)) {
            return new bytes32[](0);
        }

        uint256 count = 0;

        bytes32 currentHash = _TokenHash;

        // 统计完整授权链的节点数量
        while (
            currentHash != bytes32(0) &&
            count < 64
        ) {

            if (Tokens[currentHash].issuer == address(0)) {
                break;
            }

            count++;

            currentHash = Tokens[currentHash].parentHash;
        }

        bytes32[] memory path = new bytes32[](count);

        currentHash = _TokenHash;

        // 从当前子 Token 开始，逐级回溯到根 Token
        for (uint256 i = 0; i < count; i++) {

            path[i] = currentHash;

            currentHash = Tokens[currentHash].parentHash;
        }

        return path;
    }
}
