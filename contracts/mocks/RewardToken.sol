// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @title RewardToken
/// @notice Minimal mintable ERC20 mock used by tests as the rewards asset.
contract RewardToken is ERC20 {
    constructor() ERC20("Reward Token", "RWD") {}

    /// @notice Anyone can mint for test setup convenience.
    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }
}
