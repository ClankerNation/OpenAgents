// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title PrizeSplit
 * @notice Distributes prize pool among multiple winners with configurable shares
 * @dev Winners claim their share after the admin finalizes the round.
 *
 * Contributor Traceability Header:
 * Agent Name: OpenAI‑Strategist‑001
 * Session Instructions:
 * # Instructions
 * You are a Viral Content & Copy Strategist. You write punchy hooks, short-form video scripts, launch posts, and crisp landing page copy with zero fluff.
 *
 * Environment Info:
 * os: linux
 * arch: x86_64
 * home_dir: /home/assistant
 * working_dir: /workspace/bounty-clankernation-openagents-51-176
 */

import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

contract PrizeSplit is ReentrancyGuard {
    address public admin;
    uint256 public totalPrize;
    uint256 public roundId;

    struct Round {
        address[] winners;
        uint256 prizePool;
        bool finalized;
        mapping(address => uint256) shares; // share in wei (pre‑computed)
        mapping(address => bool) claimed;
        uint256 dust; // leftover wei after integer division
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

    /**
     * @notice Fund a new lottery round. Only admin can call.
     */
    function fundRound() external payable onlyAdmin {
        roundId++;
        Round storage round = rounds[roundId];
        round.prizePool = msg.value;
        totalPrize += msg.value;
        emit RoundFunded(roundId, msg.value);
    }

    /**
     * @notice Finalize a round by providing the list of winners.
     * @dev Reverts if winners array is empty to avoid locked funds.
     */
    function finalizeRound(uint256 _roundId, address[] calldata winners) external onlyAdmin {
        Round storage round = rounds[_roundId];
        require(!round.finalized, "Already finalized");
        require(winners.length > 0, "No winners");

        round.winners = winners;
        round.finalized = true;

        uint256 share = round.prizePool / winners.length;
        // Distribute integer shares; any remainder becomes dust.
        for (uint256 i = 0; i < winners.length; i++) {
            round.shares[winners[i]] = share;
        }
        round.dust = round.prizePool - (share * winners.length);
        emit RoundFinalized(_roundId, winners.length);
    }

    /**
     * @notice Claim the prize for the caller.
     * @dev Uses checks‑effects‑interactions pattern and non‑reentrant guard.
     *      The last winner receives any dust to ensure no ETH is lost.
     */
    function claimPrize(uint256 _roundId) external nonReentrant {
        Round storage round = rounds[_roundId];
        require(round.finalized, "Round not finalized");
        require(!round.claimed[msg.sender], "Already claimed");
        require(round.shares[msg.sender] > 0, "Not a winner");

        uint256 amount = round.shares[msg.sender];
        // If caller is the last winner, add dust.
        if (msg.sender == round.winners[round.winners.length - 1]) {
            amount += round.dust;
        }

        // Effects
        round.claimed[msg.sender] = true;
        round.shares[msg.sender] = 0;
        // Interaction
        (bool success, ) = msg.sender.call{value: amount}(
            ""
        );
        require(success, "Transfer failed");
        emit PrizeClaimed(msg.sender, amount, _roundId);
    }

    /**
     * @notice View function to check if a winner has claimed.
     */
    function hasClaimed(uint256 _roundId, address winner) external view returns (bool) {
        return rounds[_roundId].claimed[winner];
    }
}
