
 // SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

contract DelegationChain {

    // Keep the nine fields used by the paper's delegation token.
    struct Token {
        string dataId;
        string issuer;
        string receiver;
        string policy;
        uint256 expiry;
        string parentHash;
        string rootHash;
        uint256 timestamp;
        string signature;
    }

    // The account deploying the contract manages revocation.
    address public owner;

    // Preserve the original mapping-based storage interface:
    // delegationChains(receiver, index).
    mapping(string => Token[]) public delegationChains;

    // Revocation status is maintained separately from the nine-field token.
    mapping(bytes32 => bool) private revokedTokens;

    // Preserve the original event signature.
    event TokenStored(
        string indexed receiver,
        string dataId
    );

    // Additional event for identifying the stored array index.
    event TokenStoredDetailed(
        string indexed receiver,
        uint256 indexed index,
        bytes32 tokenRef
    );

    event TokenRevoked(
        string indexed receiver,
        uint256 indexed index,
        bytes32 tokenRef,
        address revokedBy
    );

    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    // Store a delegation token.
    function storeToken(
        string calldata _dataId,
        string calldata _issuer,
        string calldata _receiver,
        string calldata _policy,
        uint256 _expiry,
        string calldata _parentHash,
        string calldata _rootHash,
        uint256 _timestamp,
        string calldata _signature
    ) external {
        delegationChains[_receiver].push(
            Token({
                dataId: _dataId,
                issuer: _issuer,
                receiver: _receiver,
                policy: _policy,
                expiry: _expiry,
                parentHash: _parentHash,
                rootHash: _rootHash,
                timestamp: _timestamp,
                signature: _signature
            })
        );

        uint256 index =
            delegationChains[_receiver].length - 1;

        bytes32 ref = _tokenRef(_receiver, index);

        emit TokenStored(_receiver, _dataId);
        emit TokenStoredDetailed(_receiver, index, ref);
    }

    // Retrieve all nine token fields.
    function getToken(
        string calldata receiver,
        uint256 index
    )
        external
        view
        returns (
            string memory dataId,
            string memory issuer,
            string memory tokenReceiver,
            string memory policy,
            uint256 expiry,
            string memory parentHash,
            string memory rootHash,
            uint256 timestamp,
            string memory signature
        )
    {
        require(
            index < delegationChains[receiver].length,
            "Token does not exist"
        );

        Token storage t = delegationChains[receiver][index];

        return (
            t.dataId,
            t.issuer,
            t.receiver,
            t.policy,
            t.expiry,
            t.parentHash,
            t.rootHash,
            t.timestamp,
            t.signature
        );
    }

    // Return the number of tokens associated with a receiver.
    function tokenCount(
        string calldata receiver
    ) external view returns (uint256) {
        return delegationChains[receiver].length;
    }

    // Revoke a token. Only the deploying account can call this function.
    function revokeToken(
        string calldata receiver,
        uint256 index
    ) external onlyOwner {
        require(
            index < delegationChains[receiver].length,
            "Token does not exist"
        );

        bytes32 ref = _tokenRef(receiver, index);

        require(!revokedTokens[ref], "Already revoked");

        revokedTokens[ref] = true;

        emit TokenRevoked(
            receiver,
            index,
            ref,
            msg.sender
        );
    }

    // Query the revocation status.
    function isRevoked(
        string calldata receiver,
        uint256 index
    ) external view returns (bool) {
        require(
            index < delegationChains[receiver].length,
            "Token does not exist"
        );

        return revokedTokens[_tokenRef(receiver, index)];
    }

    // Check whether a token is unrevoked and has not expired.
    function isActive(
        string calldata receiver,
        uint256 index
    ) external view returns (bool) {
        require(
            index < delegationChains[receiver].length,
            "Token does not exist"
        );

        Token storage t = delegationChains[receiver][index];

        return (
            !revokedTokens[_tokenRef(receiver, index)]
            && block.timestamp < t.expiry
        );
    }

    // Obtain the reference used to track revocation.
    function getTokenRef(
        string calldata receiver,
        uint256 index
    ) external view returns (bytes32) {
        require(
            index < delegationChains[receiver].length,
            "Token does not exist"
        );

        return _tokenRef(receiver, index);
    }

    function _tokenRef(
        string memory receiver,
        uint256 index
    ) internal pure returns (bytes32) {
        return keccak256(abi.encode(receiver, index));
    }
}

