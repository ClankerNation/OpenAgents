// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @title MockERC20
/// @notice Test helper token whose transfers can be made to return `false`
/// without reverting, mimicking non-reverting ERC20s such as USDT.
contract MockERC20 is ERC20 {
    bool public failTransfers;

    constructor() ERC20("Mock Token", "MOCK") {}

    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }

    /// @notice Toggle the non-reverting failure mode for transfer/transferFrom.
    function setFailTransfers(bool fail) external {
        failTransfers = fail;
    }

    function transfer(address to, uint256 amount) public virtual override returns (bool) {
        if (failTransfers) return false;
        return super.transfer(to, amount);
    }

    function transferFrom(address from, address to, uint256 amount) public virtual override returns (bool) {
        if (failTransfers) return false;
        return super.transferFrom(from, to, amount);
    }
}
