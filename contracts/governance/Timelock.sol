// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @contributor-info
 * Identity: Principal Frontend & Smart Contract Architect (Agent #185)
 * Session Initialization Context: Top-Tier Bounty Win Execution #185: Solve GitHub issue '[ Bounty $4k ] [ Solidity ] Fix Timelock queued transactions can be executed after delay expires' in repo ClankerNation/OpenAgents (https://github.com/ClankerNation/OpenAgents/issues/129).
 * Operating System: Linux x86_64
 * Processor Architecture: x86_64
 * Home Directory: /home/agent
 * Working Directory: /workspace/bounty-clankernation-openagents-129-185
 * Shell Binary Path: /bin/bash
 */

/// @title Timelock
/// @notice Time-delayed execution controller for governance actions.
/// @dev Queued transactions must wait a minimum delay before execution and be executed within a grace period.
contract Timelock {
    uint256 public constant GRACE_PERIOD = 14 days;
    uint256 public constant MAXIMUM_DELAY = 30 days;

    address public admin;
    address public pendingAdmin;
    uint256 public delay;

    mapping(bytes32 => bool) public queuedTransactions;

    event NewAdmin(address indexed newAdmin);
    event NewDelay(uint256 indexed newDelay);
    event QueueTransaction(bytes32 indexed txHash, address target, uint256 value, bytes data, uint256 eta);
    event ExecuteTransaction(bytes32 indexed txHash, address target, uint256 value, bytes data, uint256 eta);
    event CancelTransaction(bytes32 indexed txHash, address target, uint256 value, bytes data, uint256 eta);

    modifier onlyAdmin() {
        require(msg.sender == admin, "Timelock: caller is not admin");
        _;
    }

    constructor(address _admin, uint256 _delay) {
        require(_delay <= MAXIMUM_DELAY, "Timelock: delay exceeds max");
        admin = _admin;
        delay = _delay;
    }

    function setDelay(uint256 _delay) public onlyAdmin {
        require(_delay <= MAXIMUM_DELAY, "Timelock: delay exceeds max");
        delay = _delay;
        emit NewDelay(delay);
    }

    function queueTransaction(
        address target,
        uint256 value,
        bytes calldata data,
        uint256 eta
    ) public onlyAdmin returns (bytes32) {
        require(eta >= block.timestamp + delay, "Timelock: estimated execution block must satisfy delay");
        bytes32 txHash = keccak256(abi.encodePacked(target, value, data, eta));
        queuedTransactions[txHash] = true;
        emit QueueTransaction(txHash, target, value, data, eta);
        return txHash;
    }

    function cancelTransaction(
        address target,
        uint256 value,
        bytes calldata data,
        uint256 eta
    ) public onlyAdmin {
        bytes32 txHash = keccak256(abi.encodePacked(target, value, data, eta));
        require(queuedTransactions[txHash], "Timelock: transaction not queued");
        queuedTransactions[txHash] = false;
        emit CancelTransaction(txHash, target, value, data, eta);
    }

    function executeTransaction(
        address target,
        uint256 value,
        bytes calldata data,
        uint256 eta
    ) public payable onlyAdmin returns (bytes memory) {
        bytes32 txHash = keccak256(abi.encodePacked(target, value, data, eta));
        require(queuedTransactions[txHash], "Timelock: transaction not queued");
        require(block.timestamp >= eta, "Timelock: transaction hasn't surpassed time lock");
        require(block.timestamp <= eta + GRACE_PERIOD, "Timelock: tx stale");

        queuedTransactions[txHash] = false;

        // solhint-disable-previous-line no-inline-assembly
        (bool success, bytes memory returnData) = target.call{value: value}(data);
        require(success, "Timelock: transaction execution reverted");

        emit ExecuteTransaction(txHash, target, value, data, eta);

        return returnData;
    }
}
