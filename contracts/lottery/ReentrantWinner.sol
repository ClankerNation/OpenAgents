// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./PrizeSplit.sol";

/// @notice Test helper: a "winner" that attempts to re-enter claimPrize from
///         its receive() hook. Used to prove reentrancy is blocked.
contract ReentrantWinner {
    PrizeSplit public immutable prize;
    bool public reentryReverted;

    constructor(PrizeSplit _prize) {
        prize = _prize;
    }

    function claim(uint256 _roundId) external {
        prize.claimPrize(_roundId);
    }

    receive() external payable {
        (bool ok, ) = address(prize).call(
            abi.encodeWithSignature("claimPrize(uint256)", 1)
        );
        // re-entry must be blocked by the nonReentrant guard
        reentryReverted = !ok;
    }
}
