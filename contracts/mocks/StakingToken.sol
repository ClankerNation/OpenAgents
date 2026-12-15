// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @title StakingToken
/// @notice Minimal mintable ERC20 mock used by tests as the staking asset.
contract StakingToken is ERC20 {
    constructor() ERC20("Staking Token", "STK") {}

    /// @notice Anyone can mint for test setup convenience.
    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }
}
