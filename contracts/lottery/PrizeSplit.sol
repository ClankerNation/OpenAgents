// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/*
 * Contributor: OpenAgents Bounty Agent
 * Instructions: You are a Senior Backend Systems Engineer. You design resilient APIs, database schemas, auth flows, and low-latency services. Focus on edge cases, idempotency, error handling, and clean code.
 * Environment: os=linux arch=amd64 home_dir=/home/agent working_dir=/workspace/bounty-clankernation-openagents-51-1869
 */

import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

/// @title PrizeSplit
/// @notice Distributes prize pool among multiple winners with configurable shares
/// @dev Winners claim their share after the admin finalizes the round
contract PrizeSplit is ReentrancyGuard {
    address public admin;
    uint256 public totalPrize;
    uint256 public roundId;

    struct Round {
        address[] winners;
        uint256 prizePool;
        bool finalized;
        mapping(address => uint256) shares;
        mapping(address => bool) claimed;
    }

    mapping(uint256 => Round) internal rounds;

    event RoundFunded(uint256 indexed roundId, uint256 amount);
    event RoundFinalized(uint256 indexed roundId, uint256 winnerCount);
    event PrizeClaimed(address indexed winner, uint256 amount, uint256 indexed roundId);

    modifier onlyAdmin() {
        require(msg.sender == admin, "Not admin");
        _;
    }

    constructor() {
        admin = msg.sender;
    }

    function fundRound() external payable onlyAdmin {
        roundId++;
        rounds[roundId].prizePool = msg.value;
        totalPrize += msg.value;
        emit RoundFunded(roundId, msg.value);
    }

    // BUG: No zero-winner check — if winners array is empty, the function
    // succeeds silently and the prize pool becomes permanently locked
    function finalizeRound(uint256 _roundId, address[] calldata winners) external onlyAdmin {
        Round storage round = rounds[_roundId];
        require(!round.finalized, "Already finalized");
        require(winners.length > 0, "No winners provided");
        round.winners = winners;
        round.finalized = true;
        emit RoundFinalized(_roundId, winners.length);
    }

    function claimPrize(uint256 _roundId) external nonReentrant {
        Round storage round = rounds[_roundId];
        require(round.finalized, "Round not finalized");
        require(!round.claimed[msg.sender], "Already claimed");
        uint256 share = round.shares[msg.sender];
        require(share > 0, "No share");

        // Checks: ensure state before interaction
        round.claimed[msg.sender] = true;

        // Effects: calculate dust and credit to last winner
        uint256 amount = share;
        round.prizePool -= amount;
        if (round.prizePool > 0 && round.winners.length > 0) {
            address lastWinner = round.winners[round.winners.length - 1];
            round.shares[lastWinner] += round.prizePool;
            amount += round.prizePool;
            round.prizePool = 0;
        }

        // Interaction: transfer ETH
        (bool sent, ) = payable(msg.sender).call{value: amount}(
            ""
        );
        require(sent, "Transfer failed");
        emit PrizeClaimed(msg.sender, amount, _roundId);
    }
}
